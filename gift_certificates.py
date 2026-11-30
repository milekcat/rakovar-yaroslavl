"""Receipt-backed gift purchases and an order tender separate from club rewards."""
from decimal import Decimal
from hashlib import sha256
import re
import secrets

from flask import Response, abort, jsonify, render_template, request, session

from commerce_safety import request_receipt, save_receipt


NOMINALS = (1000, 1500, 2000, 3000, 5000, 10000, 15000, 20000, 25000, 30000, 50000)
PAYMENT_METHODS = ('cash', 'terminal', 'transfer')
OPEN_ORDERS = ('received', 'confirmed', 'preparing', 'ready', 'out_for_delivery')
PRIVATE = {'Cache-Control': 'private, no-store', 'Referrer-Policy': 'no-referrer'}


def scope(store):
    return 'preview' if store.a.DEMO_MODE else 'live'


def money(minor):
    prefix = '−' if minor < 0 else ''
    whole, fractional = divmod(abs(minor),100)
    return prefix + f'{whole:,}'.replace(',', ' ') + (f',{fractional:02d}' if fractional else '') + ' ₽'


def wallet(c, store, owner):
    total=c.execute("""SELECT COALESCE(SUM(remaining_minor),0) FROM shop_gift_cards
        WHERE owner_id=? AND sales_mode=? AND (expires_at IS NULL OR expires_at>?)""",
        (owner, scope(store), store.now())).fetchone()[0]
    return int(total)


def write_entry(c, store, card, owner, reference, delta, reason, order_id=None):
    c.execute("""INSERT INTO shop_gift_ledger
        (reference,owner_id,sales_mode,card_id,order_id,delta_minor,reason,created_at)
        VALUES(?,?,?,?,?,?,?,?)""", (reference, owner, card['sales_mode'], card['id'], order_id, delta, reason, store.now()))


def activate(c, store, owner, value):
    code = value.strip().upper() if isinstance(value,str) else ''
    if not re.fullmatch(r'RK-[A-Z0-9]{12,48}', code):
        abort(400, description='gift_invalid_code')
    card = c.execute("""SELECT * FROM shop_gift_cards WHERE code_digest=? AND sales_mode=?
        AND (expires_at IS NULL OR expires_at>?)""", (sha256(code.encode()).hexdigest(), scope(store), store.now())).fetchone()
    if not card or card['owner_id'] not in (None, owner):
        abort(404, description='gift_code_unavailable')
    if card['owner_id'] == owner:
        return {'balance_minor': wallet(c,store,owner), 'activated': False}
    if card['remaining_minor'] == 0:
        abort(409, description='gift_code_empty')
    result = c.execute('UPDATE shop_gift_cards SET owner_id=? WHERE id=? AND owner_id IS NULL', (owner,card['id']))
    if result.rowcount != 1:
        abort(409, description='gift_code_unavailable')
    write_entry(c,store,card,owner,'activate:'+card['id'],card['remaining_minor'],'Активация сертификата')
    return {'balance_minor': wallet(c,store,owner), 'activated': True}


def issue(c, store, purchase, data, actor):
    if purchase['state'] != 'pending':
        abort(409, description='gift_purchase_closed')
    method = data.get('method')
    reference = data.get('reference')
    if data.get('confirmed') is not True or method not in PAYMENT_METHODS or not isinstance(reference,str) or not 4<=len(reference.strip())<=120:
        abort(400, description='payment_evidence_required')
    if type(data.get('amount_minor')) is not int or data['amount_minor'] != purchase['amount_minor']:
        abort(409, description='amount_mismatch')
    reference = reference.strip()
    if c.execute('SELECT 1 FROM shop_order_settlements WHERE method=? AND reference=?', (method,reference)).fetchone():
        abort(409, description='payment_reference_used')
    result = c.execute("""UPDATE shop_gift_purchases
        SET state='issued',paid_at=?,payment_method=?,payment_reference=?
        WHERE id=? AND state='pending' AND NOT EXISTS (
          SELECT 1 FROM shop_gift_purchases WHERE payment_method=? AND payment_reference=?)""",
        (store.now(), method, reference, purchase['id'], method, reference))
    if result.rowcount != 1:
        abort(409, description='payment_reference_used')
    code = 'RK-' + secrets.token_hex(12).upper()
    c.execute("""INSERT INTO shop_gift_cards
        (id,purchase_id,sales_mode,code_digest,code_ciphertext,initial_minor,remaining_minor,issued_at)
        VALUES(?,?,?,?,?,?,?,?)""", (secrets.token_hex(16),purchase['id'],purchase['sales_mode'],
        sha256(code.encode()).hexdigest(),store.encrypt(code),purchase['amount_minor'],purchase['amount_minor'],store.now()))
    store.a.audit(c,'gift_issue','certificate_purchase',purchase['id'],{'amount_minor':purchase['amount_minor'],'method':method,'actor':actor})
    return {'purchase_id': purchase['id'], 'state': 'issued'}


def tender(c, order_id):
    total=c.execute('SELECT COALESCE(SUM(amount_minor),0) FROM shop_gift_allocations WHERE order_id=? AND returned_at IS NULL',
                    (order_id,)).fetchone()[0]
    return int(total)


def can_pay(c, store, order, bill):
    if not bill or bill['total_minor'] <= 0 or order['status'] not in OPEN_ORDERS or order['payment_method'] == 'yookassa_test':
        return False
    sale = c.execute('SELECT sales_mode FROM shop_order_quotes WHERE order_id=?',(order['id'],)).fetchone()
    return bool(sale and sale[0]==scope(store)
                and not c.execute('SELECT 1 FROM shop_gift_allocations WHERE order_id=?',(order['id'],)).fetchone()
                and not c.execute("SELECT 1 FROM shop_order_settlements WHERE order_id=? AND kind='receipt'", (order['id'],)).fetchone())


def pay_order(c, store, order, data, owner):
    from order_desk import payment_transition

    oid = order['id']
    bill = c.execute('SELECT * FROM shop_order_invoices WHERE order_id=?', (oid,)).fetchone()
    if not can_pay(c,store,order,bill):
        abort(409, description='gift_payment_not_open')
    if type(data.get('revision')) is not int or data['revision']!=bill['revision'] or data.get('confirmed') is not True:
        abort(409, description='invoice_changed')
    value = data.get('amount_minor')
    if value is None and isinstance(data.get('amount_rub'),str) and re.fullmatch(r'[0-9]{1,9}(?:[.,][0-9]{1,2})?',data['amount_rub']):
        value = int(Decimal(data['amount_rub'].replace(',','.'))*100)
    if type(value) is not int or not 0<value<=bill['total_minor']:
        abort(400, description='gift_invalid_amount')
    if value>wallet(c,store,owner):
        abort(409, description='gift_balance_insufficient')
    left = value
    cards = c.execute("""SELECT * FROM shop_gift_cards WHERE owner_id=? AND sales_mode=? AND remaining_minor>0
        AND (expires_at IS NULL OR expires_at>?)
        ORDER BY CASE WHEN expires_at IS NULL THEN 1 ELSE 0 END,expires_at,issued_at,id""",
        (owner,scope(store),store.now())).fetchall()
    for card in cards:
        used = min(left,card['remaining_minor'])
        c.execute('UPDATE shop_gift_cards SET remaining_minor=remaining_minor-? WHERE id=?', (used,card['id']))
        c.execute('INSERT INTO shop_gift_allocations(order_id,card_id,amount_minor) VALUES(?,?,?)', (oid,card['id'],used))
        write_entry(c,store,card,owner,'debit:'+oid+':'+card['id'],-used,'Оплата подарочным балансом',oid)
        left -= used
        if not left:
            break
    if left:
        abort(409, description='gift_balance_insufficient')
    due = bill['total_minor']-value
    if due == 0:
        c.execute("""INSERT INTO shop_order_settlements(order_id,kind,method,amount_minor,reference,actor,created_at)
            VALUES(?,'receipt','gift_balance',0,?,?,?)""",(oid,oid,owner,store.now()))
        payment_transition(c,store,order,'receipt',actor='customer')
    return {'gift_applied_minor':value,'due_minor':due}


def restore(c, store, oid):
    rows = c.execute("""SELECT a.amount_minor,b.id,b.owner_id,b.sales_mode FROM shop_gift_allocations a
        JOIN shop_gift_cards b ON b.id=a.card_id WHERE a.order_id=? AND a.returned_at IS NULL""",(oid,)).fetchall()
    for card in rows:
        c.execute('UPDATE shop_gift_allocations SET returned_at=? WHERE order_id=? AND card_id=?', (store.now(),oid,card['id']))
        c.execute('UPDATE shop_gift_cards SET remaining_minor=remaining_minor+? WHERE id=?', (card['amount_minor'],card['id']))
        write_entry(c,store,card,card['owner_id'],'return:'+oid+':'+card['id'],card['amount_minor'],'Возврат на подарочный баланс',oid)


def register(store, route):
    a=store.a

    def page(view, pid=None):
        owner, signed_in=store.identity()
        with store.db() as c:
            data={'view':view,'signed_in':signed_in,'nominals':NOMINALS,'balance':0,'csrf':a.csrf_token(),'money':money}
            if signed_in:
                data['balance']=wallet(c,store,owner)
                if view=='wallet':
                    data['purchases']=c.execute("""SELECT id,amount_minor,state,created_at FROM shop_gift_purchases
                        WHERE buyer_id=? AND sales_mode=? ORDER BY created_at DESC,id LIMIT 60""",(owner,scope(store))).fetchall()
                    data['entries']=c.execute("""SELECT reason,delta_minor,order_id,created_at FROM shop_gift_ledger
                        WHERE owner_id=? AND sales_mode=? ORDER BY created_at DESC,reference LIMIT 100""",(owner,scope(store))).fetchall()
            if pid is not None:
                entry=c.execute('SELECT * FROM shop_gift_purchases WHERE id=? AND buyer_id=? AND sales_mode=?',
                                (pid,owner,scope(store))).fetchone() if signed_in else None
                if not entry:
                    abort(404)
                card=c.execute('SELECT code_ciphertext FROM shop_gift_cards WHERE purchase_id=?',(pid,)).fetchone()
                data.update(purchase=entry,personal=store.decrypt(entry['details']),code=store.decrypt(card[0]) if card else '')
        return Response(render_template('gift_certificates.html',**data),headers=PRIVATE)

    def admin_page():
        with store.db() as c:
            rows=c.execute("""SELECT id,amount_minor,state,created_at FROM shop_gift_purchases
                WHERE sales_mode=? ORDER BY CASE WHEN state='pending' THEN 0 ELSE 1 END,created_at DESC,id LIMIT 100""",
                (scope(store),)).fetchall()
        return Response(render_template('gift_certificates.html',view='admin',purchases=rows,money=money,csrf=session.get('admin_csrf')),headers=PRIVATE)

    def mutate(action,pid=None):
        owner, signed_in=store.identity() if action!='issue' else (a.staff_access.actor(),True)
        if not signed_in:
            abort(401,description='gift_signin_required')
        if a.rate_limited('gift_'+action,12,120):
            abort(429)
        data=request.get_json()
        operation='gift:'+action+':'+(pid or scope(store))
        with store.db() as c:
            cached,replay=request_receipt(c,owner,operation,data)
            if replay:
                return jsonify(replay[0]),replay[1],PRIVATE
            if action!='issue' and store.ensure_profile(c,owner)['blocked']:
                abort(403)
            status=200
            if action=='activate':
                result=activate(c,store,owner,data.get('code'))
            elif action=='purchase':
                amount=data.get('amount_rub')
                if type(amount) is not int or amount not in NOMINALS:
                    abort(400,description='gift_invalid_amount')
                details={key:data.get(key,'') for key in ('recipient','greeting')}
                if not all(isinstance(value,str) and len(value)<=({'recipient':100,'greeting':400}[key])
                           for key,value in details.items()):
                    abort(400,description='gift_invalid_message')
                pid='GIFT-'+secrets.token_hex(8).upper()
                c.execute("""INSERT INTO shop_gift_purchases(id,buyer_id,sales_mode,amount_minor,state,details,created_at)
                    VALUES(?,?,?,?,'pending',?,?)""",(pid,owner,scope(store),amount*100,store.encrypt(details),store.now()))
                result,status={'purchase_id':pid,'url':'/certificates/purchase/'+pid,'state':'pending'},201
            else:
                purchase=c.execute('SELECT * FROM shop_gift_purchases WHERE id=? AND sales_mode=?',(pid,scope(store))).fetchone()
                if not purchase:
                    abort(404)
                result=issue(c,store,purchase,data,owner)
            save_receipt(c,owner,operation,cached,result,status,store.now())
        return jsonify(result),status,PRIVATE

    route('/certificates','gift_catalog',lambda:page('catalog'))
    route('/account/balance','gift_wallet',lambda:page('wallet'))
    route('/certificates/purchase/<pid>','gift_order',lambda pid:page('purchase',pid))
    route('/admin/certificates','gift_admin',admin_page,permission='payments.record')
    route('/api/certificates/purchase','gift_purchase',lambda:mutate('purchase'),('POST',))
    route('/api/certificates/activate','gift_activate',lambda:mutate('activate'),('POST',))
    route('/api/admin/certificates/<pid>/issue','gift_issue',lambda pid:mutate('issue',pid),('POST',),permission='payments.record')
