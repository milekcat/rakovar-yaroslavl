"""Weight confirmation, immutable invoices, settlements and private order records."""
import base64
import binascii
import json
import re
import secrets

from flask import Response, abort, jsonify, render_template, request, send_file, session
from io import BytesIO

import courier_work
import gift_certificates
from commerce_safety import request_receipt, save_receipt
from order_revision import RevisionError, is_weight_unit, revise_items

MUTABLE = ('awaiting_weight', 'awaiting_customer_confirmation')


def weighted(item):
    return not item.get('gift') and is_weight_unit(item.get('unit'))


def record(c, store, oid, quote):
    policy = quote['weight_policy']
    c.execute("""INSERT INTO shop_order_quotes(order_id,sales_mode,promo_type,promo_value,promo_min_rub,bonus_percent,original_points)
       VALUES(?,?,?,?,?,?,?)""",
       (oid,'preview' if store.a.DEMO_MODE else 'live',policy.get('discount_type',''),policy.get('discount_value',0),
        policy.get('min_order',0),quote['rules']['bonus_spend_percent'],quote['bonus_spent']))
    row = dict(items=quote['items'], subtotal_minor=quote['subtotal_rub']*100, discount_minor=quote['discount_rub']*100,
               points_rub=quote['bonus_spent'], delivery_minor=quote['delivery_rub']*100, total_minor=quote['total_rub']*100)
    append(c,store,oid,0,row,'Расчёт при оформлении')
    if quote['estimated']:return
    invoice(c,store,oid,0,row['total_minor'],'checkout')


def invoice(c, store, oid, revision, amount, accepted_by):
    c.execute('INSERT INTO shop_order_invoices(order_id,revision,total_minor,accepted_by,accepted_at) VALUES(?,?,?,?,?)',
              (oid,revision,amount,accepted_by,store.now()))


def append(c,store,oid,revision,row,reason):
    c.execute("""INSERT INTO shop_order_calculations(order_id,revision,items_json,subtotal_minor,discount_minor,points_rub,
       delivery_minor,total_minor,reason,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)""",
       (oid,revision,json.dumps(row['items'],ensure_ascii=False),row['subtotal_minor'],row['discount_minor'],
        row['points_rub'],row['delivery_minor'],row['total_minor'],store.encrypt(reason),store.now()))


def get_order(c,oid,guest=None):
    suffix = ' AND o.guest_id=?' if guest is not None else ''
    params = (oid,guest) if guest is not None else (oid,)
    row = c.execute("""SELECT o.*,d.payment_method,d.bonus_spent FROM orders o
                   JOIN shop_order_details d ON d.order_id=o.id WHERE o.id=?"""+suffix,params).fetchone()
    if not row:abort(404)
    return row


def latest(c,oid):
    return c.execute('SELECT * FROM shop_order_calculations WHERE order_id=? ORDER BY revision DESC LIMIT 1',(oid,)).fetchone()


def calculate(c, store, order, data):
    oid = order['id']
    previous = latest(c,oid)
    policy = c.execute('SELECT * FROM shop_order_quotes WHERE order_id=?',(oid,)).fetchone()
    if not previous or not policy or order['status'] not in MUTABLE:abort(409,description='order_not_revisable')
    if type(data.get('revision')) is not int or data['revision']!=previous['revision']:abort(409,description='stale_revision')
    items = json.loads(previous['items_json'])
    quantities = data.get('quantities_milli')
    if not isinstance(quantities,dict) or set(quantities)!={i['id'] for i in items if weighted(i)}:abort(400,description='invalid_weight_lines')
    try:result = revise_items(items,quantities)
    except RevisionError as exc:abort(400,description=str(exc))
    for pid,delta in result['stock_delta_milli'].items():
        stock = c.execute('SELECT tracked,quantity_milli FROM shop_inventory WHERE product_id=?',(pid,)).fetchone()
        if not stock or not stock['tracked'] or stock['quantity_milli']<max(0,delta):abort(409,description='insufficient_stock')
    for line in result['items']:
        if weighted(line):line['line_total_minor']=(line['quantity_milli']*line['unit_price']*100+500)//1000
        else:line['line_total_minor']=line['line_total']*100
    subtotal = sum(line['line_total_minor'] for line in result['items'])
    promo = 0
    if subtotal>=policy['promo_min_rub']*100 and policy['promo_type']:
        promo = (subtotal*policy['promo_value']//100 if policy['promo_type']=='percent' else policy['promo_value']*100)
        promo = min(subtotal,promo)
    net = subtotal-promo
    points = min(policy['original_points'],net*policy['bonus_percent']//10000,
                 max(0,store.bonus_balance(c,order['guest_id']))+order['bonus_spent'])
    fee = previous['delivery_minor']
    result.update(revision=previous['revision']+1,subtotal_minor=subtotal,discount_minor=promo,points_rub=points,
                  delivery_minor=fee,total_minor=net-points*100+fee)
    return result


def change_status(c,store,order,target,actor):
    c.execute('UPDATE orders SET status=? WHERE id=?',(target,order['id']))
    c.execute("""INSERT INTO order_status_history(id,order_id,previous_status,new_status,actor,created_at)
                 VALUES(?,?,?,?,?,?)""",(secrets.token_hex(16),order['id'],order['status'],target,actor,store.now()))


def adjust(c,store,order,data,actor):
    reason = data.get('reason')
    if not isinstance(reason,str) or not 3<=len(reason.strip())<=500:abort(400,description='weight_reason_required')
    result = calculate(c,store,order,data)
    oid, rev = order['id'],result['revision']
    for pid,delta in result['stock_delta_milli'].items():
        if not delta:continue
        res=c.execute('UPDATE shop_inventory SET quantity_milli=quantity_milli-?,updated_at=? WHERE product_id=? AND tracked=1 AND quantity_milli>=?',
                      (delta,store.now(),pid,max(delta,0)))
        if res.rowcount!=1:abort(409,description='insufficient_stock')
        c.execute("""INSERT INTO shop_stock_ledger(id,product_id,delta_milli,reason,reference,actor,created_at)
                    VALUES(?,?,?,?,?,?,?)""",(secrets.token_hex(16),pid,-delta,'Уточнение веса заказа',f'weigh:{oid}:{rev}',actor,store.now()))
    difference = order['bonus_spent']-result['points_rub']
    if difference:store.bonus(c,order['guest_id'],difference,'Уточнение списания после взвешивания',f'weigh:{oid}:{rev}')
    c.execute('UPDATE shop_order_details SET bonus_spent=? WHERE order_id=?',(result['points_rub'],oid))
    append(c,store,oid,rev,result,reason.strip())
    c.execute('UPDATE orders SET items_json=?,subtotal_rub=?,discount_rub=?,total_rub=? WHERE id=?',
              (json.dumps(result['items'],ensure_ascii=False),(result['subtotal_minor']+50)//100,
               (result['discount_minor']+50)//100+result['points_rub'],(result['total_minor']+50)//100,oid))
    change_status(c,store,order,'awaiting_customer_confirmation',actor)
    store.notice(c,order['guest_id'],oid,'customer','order_weighed','Согласуйте вес и сумму','Точный расчёт появился в карточке вашего заказа.')
    store.a.audit(c,'weigh','order',oid,{'revision':rev,'total_minor':result['total_minor']})
    return {'revision':rev,'total_minor':result['total_minor'],'status':'awaiting_customer_confirmation'}


def accept(c,store,order,data,guest):
    calc = latest(c,order['id'])
    if not calc or order['status']!='awaiting_customer_confirmation' or type(data.get('revision')) is not int or data['revision']!=calc['revision']:
        abort(409,description='stale_revision')
    invoice(c,store,order['id'],calc['revision'],calc['total_minor'],'customer')
    change_status(c,store,order,'confirmed','customer')
    store.notice(c,'',order['id'],'staff','order_accepted','Покупатель согласовал вес','Расчёт №'+str(calc['revision'])+' принят.')
    return {'revision':calc['revision'],'total_minor':calc['total_minor'],'status':'confirmed'}


def receipt_view(c,oid):
    return [dict(row) for row in c.execute('SELECT id,created_at FROM shop_order_receipts WHERE order_id=? ORDER BY created_at,id',(oid,))]


def payment_transition(c,store,order,kind,actor=None):
    response=store.a.transition_order(c,order,'paid' if kind=='receipt' else 'refunded',
        preserve_stage=kind=='receipt' and order['status'] in ('preparing','ready','out_for_delivery'),actor=actor)
    if isinstance(response,tuple):
        abort(response[1],description='invalid_order_transition')
    return response.get_json()


def evidence(c,store,order,data,actor,kind):
    oid = order['id']
    bill = c.execute('SELECT * FROM shop_order_invoices WHERE order_id=?',(oid,)).fetchone()
    if not bill or type(data.get('revision')) is not int or data['revision']!=bill['revision']:abort(409,description='invoice_changed')
    method,reference = data.get('method'),data.get('reference')
    valid_method=method in gift_certificates.PAYMENT_METHODS or (kind=='refund' and method=='gift_balance')
    if not valid_method or not isinstance(reference,str) or not 4<=len(reference.strip())<=120 or data.get('confirmed') is not True:
        abort(400,description='payment_evidence_required')
    reference=reference.strip()
    if method=='transfer' and kind=='receipt' and not store.settings(c).get('manual_transfer_enabled',False):abort(409,description='payment_method_unavailable')
    if order['payment_method']=='yookassa_test':abort(409,description='provider_reconciliation_required')
    if kind=='receipt':
        if order['status'] not in gift_certificates.OPEN_ORDERS:abort(409,description='payment_not_open')
        expected={'cash':'cash','card_on_receipt':'terminal'}.get(order['payment_method'])
        if expected and expected!=method:abort(409,description='payment_method_mismatch')
        amount=bill['total_minor']-gift_certificates.tender(c,oid)
        if c.execute('SELECT 1 FROM shop_gift_purchases WHERE payment_method=? AND payment_reference=?',(method,reference)).fetchone():
            abort(409,description='payment_reference_used')
    else:
        receipt = c.execute("SELECT * FROM shop_order_settlements WHERE order_id=? AND kind='receipt'",(oid,)).fetchone()
        if not receipt or receipt['method']!=method or order['status'] in ('cancelled','refunded'):abort(409,description='refund_not_open')
        amount=receipt['amount_minor']
        if method=='gift_balance':
            reference='return:'+oid
    if type(data.get('amount_minor')) is not int or data['amount_minor']!=amount:abort(409,description='amount_mismatch')
    row = c.execute("""INSERT INTO shop_order_settlements(order_id,kind,method,amount_minor,reference,actor,created_at)
                   VALUES(?,?,?,?,?,?,?) ON CONFLICT DO NOTHING""",(oid,kind,method,amount,reference,actor,store.now()))
    if row.rowcount!=1:abort(409,description='settlement_already_recorded')
    return payment_transition(c,store,order,kind,actor=actor)


def settlement_guard(c,order,status):
    if status not in ('paid','completed','cancelled','refunded'):return
    if not c.execute('SELECT 1 FROM shop_order_quotes WHERE order_id=?',(order['id'],)).fetchone():return
    lookup = {r['kind'] for r in c.execute('SELECT kind FROM shop_order_settlements WHERE order_id=?',(order['id'],))}
    if status in ('paid','completed') and 'receipt' not in lookup:abort(409,description='payment_evidence_required')
    if status=='completed' and order['delivery_mode']=='delivery':
        task=courier_work.current(c,order['id'])
        if not task or task['status']!='delivered':abort(409,description='handover_required')
    if status=='cancelled' and c.execute("SELECT 1 FROM shop_test_payment WHERE order_id=? AND phase IN ('creating','pending')",(order['id'],)).fetchone():
        abort(409,description='provider_reconciliation_required')
    if status=='cancelled' and 'receipt' in lookup:abort(409,description='refund_required')
    if status=='refunded' and 'refund' not in lookup:abort(409,description='refund_required')


def register(store, route):
    a=store.a

    def desk(oid,staff=False):
        guest,signed_in=(None,False) if staff else store.identity()
        with store.db() as c:
            order=get_order(c,oid,guest)
            revisions=[{'revision':r['revision'],'total_minor':r['total_minor'],'at':r['created_at'],
                        'reason':store.decrypt(r['reason'])} for r in c.execute(
                'SELECT revision,total_minor,created_at,reason FROM shop_order_calculations WHERE order_id=? ORDER BY revision DESC LIMIT 20',(oid,))]
            rows=c.execute('SELECT sender,created_at,ciphertext FROM shop_order_thread WHERE order_id=? ORDER BY created_at DESC,id DESC LIMIT 100',(oid,)).fetchall()
            messages=[{'sender':r['sender'],'at':r['created_at'],'text':store.decrypt(r['ciphertext'])} for r in reversed(rows)]
            attachments=receipt_view(c,oid)
            bill=c.execute('SELECT * FROM shop_order_invoices WHERE order_id=?',(oid,)).fetchone()
            pay=c.execute('SELECT kind,method,amount_minor,created_at FROM shop_order_settlements WHERE order_id=? ORDER BY kind',(oid,)).fetchall()
            gift_paid=gift_certificates.tender(c,oid) if bill else 0
            gift_max=min(bill['total_minor'],gift_certificates.wallet(c,store,guest)) if signed_in and gift_certificates.can_pay(c,store,order,bill) else 0
            if order['payment_method']=='yookassa_test':
                from payment_sandbox import configuration
                sandbox=bool(configuration(store))
            else:sandbox=False
            from shop import STATUS
            items=json.loads(order['items_json'])
            body=render_template('order_desk.html',order=order,items=items,weight_items=[item for item in items if weighted(item)],
                bill=bill, gift_paid=gift_paid, gift_max=gift_max, sandbox=sandbox, delivery=courier_work.customer_info(c,store,oid,staff), payments=pay, revisions=revisions, messages=messages, receipts=attachments,
                staff=staff, can_chat=not staff or store.principal_can('orders.write'),
                can_settle=staff and store.principal_can('payments.record'),transfer_enabled=store.settings(c)['manual_transfer_enabled'],
                label=STATUS.get(order['status'],order['status']),csrf=session.get('admin_csrf') if staff else a.csrf_token())
        return Response(body,headers={'Cache-Control':'private, no-store'})

    def mutate(oid,action,staff=False):
        guest,signed_in=(None,False) if staff else store.identity()
        if action=='gift' and not signed_in:
            abort(401,description='gift_signin_required')
        data = request.get_json()
        with store.db() as c:
            order = get_order(c,oid,guest)
            actor = a.staff_access.actor() if staff else guest
            receipt,replay = request_receipt(c,actor,f'order:{oid}:{action}',data)
            if replay:return jsonify(replay[0]),replay[1]
            if action=='revise':
                result=adjust(c,store,order,data,actor)
            elif action=='accept':
                result=accept(c,store,order,data,guest)
            elif action=='gift':
                if store.ensure_profile(c,guest)['blocked']:
                    abort(403)
                result=gift_certificates.pay_order(c,store,order,data,guest)
            elif action in ('receipt','refund'):
                result=evidence(c,store,order,data,actor,action)
            elif action=='file':
                if not c.execute("SELECT 1 FROM shop_order_settlements WHERE order_id=?",(oid,)).fetchone():abort(409,description='payment_evidence_required')
                mime,data64=data.get('mime'),data.get('base64')
                if mime not in ('image/jpeg','image/png','application/pdf') or not isinstance(data64,str):abort(400,description='invalid_receipt')
                try:blob=base64.b64decode(data64,validate=True)
                except (ValueError,binascii.Error):abort(400,description='invalid_receipt')
                signatures={'image/jpeg':b'\xff\xd8\xff','image/png':b'\x89PNG\r\n\x1a\n','application/pdf':b'%PDF-'}
                if not 32<=len(blob)<=1500000 or not blob.startswith(signatures[mime]):abort(400,description='invalid_receipt')
                if c.execute('SELECT COUNT(*) FROM shop_order_receipts WHERE order_id=?',(oid,)).fetchone()[0]>=8:abort(409,description='receipt_limit')
                file_id=secrets.token_hex(16)
                c.execute('INSERT INTO shop_order_receipts(id,order_id,ciphertext,mime_type,created_at) VALUES(?,?,?,?,?)',
                          (file_id,oid,store.encrypt(data64),mime,store.now()))
                store.notice(c,order['guest_id'],oid,'customer','receipt_attached','Документ по оплате','Документ доступен в карточке заказа.')
                a.audit(c,'attach_receipt','order',oid,{'attachment':file_id})
                result={'id':file_id}
            else:
                message=data.get('text')
                if not isinstance(message,str) or not 1<=len(message.strip())<=2000:abort(400,description='invalid_message')
                if a.rate_limited('order_message',35):abort(429)
                message_id=secrets.token_hex(16)
                c.execute('INSERT INTO shop_order_thread(id,order_id,sender,ciphertext,created_at) VALUES(?,?,?,?,?)',
                          (message_id,oid,'staff' if staff else 'customer',store.encrypt(message.strip()),store.now()))
                store.notice(c,order['guest_id'] if staff else '',oid,'customer' if staff else 'staff','order_message',
                             'Сообщение по заказу','Откройте переписку в карточке заказа.')
                result={'id':message_id}
            save_receipt(c,actor,f'order:{oid}:{action}',receipt,result,200,store.now())
        return jsonify(result)

    def attachment(oid,fid,staff=False):
        guest=None if staff else store.identity()[0]
        with store.db() as c:
            get_order(c,oid,guest)
            row=c.execute('SELECT * FROM shop_order_receipts WHERE order_id=? AND id=?',(oid,fid)).fetchone()
            if not row:abort(404)
            blob=base64.b64decode(store.decrypt(row['ciphertext']))
        ext={'image/png':'png','image/jpeg':'jpg','application/pdf':'pdf'}[row['mime_type']]
        response=send_file(BytesIO(blob),mimetype=row['mime_type'],as_attachment=True,download_name='receipt.'+ext)
        response.headers['Cache-Control']='private, no-store'
        return response

    route('/account/orders/<oid>','order_customer_desk',desk)
    route('/api/admin/store/orders/<oid>/desk','order_staff_desk',lambda oid:desk(oid,True),permission='orders.read')
    route('/account/orders/<oid>/receipts/<fid>','order_customer_download',attachment)
    route('/api/admin/store/orders/<oid>/receipts/<fid>','order_staff_download',lambda oid,fid:attachment(oid,fid,True),permission='orders.read')
    for action in ('accept','message','gift'):
        route('/api/store/orders/<oid>/'+action,'order_customer_'+action,lambda oid,action=action:mutate(oid,action),('POST',))
    for action in ('revise','message','receipt','refund','file'):
        route('/api/admin/store/orders/<oid>/'+action,'order_staff_'+action,lambda oid,action=action:mutate(oid,action,True),
              ('POST',),permission='payments.record' if action in ('receipt','refund','file') else 'orders.write')
