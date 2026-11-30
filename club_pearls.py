"""Customer purchase rewards. Ledgers are partitioned from the rehearsal economy."""
import datetime as dt
import hashlib
import os
import re
import secrets

from flask import Response, abort, jsonify, render_template, request

from commerce_safety import request_receipt, save_receipt

DEFAULT = {'version': 1, 'rate': 10, 'first_bonus': 200, 'enabled': False}
TIERS = ('Гость','Юнга','Моряк','Капитан','Адмирал','Легенда')


def mode(store):
    return 'preview' if store.a.DEMO_MODE else 'live'


def live_allowed():
    return os.environ.get('RAKOVAR_CLUB_LIVE_APPROVED') == '1'


def effective(store, settings):
    return (store.a.DEMO_MODE or live_allowed()) and settings['enabled']


def uid():
    return secrets.token_hex(16)


def plan(c,store,oid,settings):
    c.execute('INSERT INTO club_purchase_policy(order_id,active,rule_version,rate,first_bonus) VALUES(?,?,?,?,?)',
              (oid,int(effective(store,settings)),settings['version'],settings['rate'],settings['first_bonus']))


def balance(c, guest, environment):
    row=c.execute('SELECT balance,debt FROM club_wallet WHERE guest_id=? AND sales_mode=?',(guest,environment)).fetchone()
    return dict(row) if row else {'balance':0,'debt':0}


def post(c, store, guest, environment, source, amount, reason, *, compensate=False):
    if c.execute('SELECT 1 FROM club_wallet_entries WHERE source=?',(source,)).fetchone():
        return
    c.execute('INSERT INTO club_wallet(guest_id,sales_mode) VALUES(?,?) ON CONFLICT DO NOTHING',(guest,environment))
    old=balance(c,guest,environment)
    debt=-min(max(0,amount),old['debt'])
    if compensate:debt+=max(0,-old['balance']-amount)
    delta=amount+debt
    if old['balance']+delta<0 or (amount<0 and old['debt'] and not compensate):abort(409,description='insufficient_pearls')
    c.execute('UPDATE club_wallet SET balance=balance+?,debt=debt+? WHERE guest_id=? AND sales_mode=?',(delta,debt,guest,environment))
    c.execute("""INSERT INTO club_wallet_entries(source,guest_id,sales_mode,balance_delta,debt_delta,reason,created_at)
        VALUES(?,?,?,?,?,?,?)""",(source,guest,environment,delta,debt,reason,store.now()))


def order_event(c,store,order,status):
    oid=order['id']
    if status=='refunded':
        row=c.execute('SELECT * FROM club_purchase WHERE order_id=? AND reversed_at IS NULL',(oid,)).fetchone()
        if row:
            c.execute('UPDATE club_purchase SET reversed_at=? WHERE order_id=?',(store.now(),oid))
            post(c,store,row['guest_id'],row['sales_mode'],'refund:'+oid,-row['earned'],'Возврат заказа '+oid,compensate=True)
        return
    if status!='completed' or c.execute('SELECT 1 FROM club_purchase WHERE order_id=?',(oid,)).fetchone():return
    row=c.execute("""SELECT q.sales_mode,p.rule_version,p.rate,p.first_bonus,o.guest_id,
        a.subtotal_minor-a.discount_minor-a.points_rub*100 AS eligible
        FROM shop_order_quotes q JOIN orders o ON o.id=q.order_id
        JOIN club_purchase_policy p ON p.order_id=q.order_id
        JOIN shop_order_invoices i ON i.order_id=q.order_id
        JOIN shop_order_settlements t ON t.order_id=q.order_id AND t.kind='receipt'
            AND t.amount_minor+COALESCE((SELECT SUM(g.amount_minor) FROM shop_gift_allocations g
                WHERE g.order_id=o.id AND g.returned_at IS NULL),0)=i.total_minor
        JOIN shop_order_calculations a ON a.order_id=q.order_id AND a.revision=i.revision
        WHERE q.order_id=? AND p.active=1 AND o.status='completed' AND o.is_demo=0
          AND NOT EXISTS(SELECT 1 FROM shop_order_settlements r WHERE r.order_id=q.order_id AND r.kind='refund')""",(oid,)).fetchone()
    if not row or row['eligible']<=0 or row['sales_mode']!=mode(store):return
    if row['sales_mode']=='live' and not live_allowed():return
    guest, env = row['guest_id'], row['sales_mode']
    first=not c.execute('SELECT 1 FROM club_purchase WHERE guest_id=? AND sales_mode=? LIMIT 1',(guest,env)).fetchone()
    earned=(row['eligible']//10000)*row['rate']+(row['first_bonus'] if first else 0)
    c.execute("""INSERT INTO club_purchase(order_id,guest_id,sales_mode,net_minor,earned,first_grant,rule_version,completed_at)
          VALUES(?,?,?,?,?,?,?,?)""",(oid,guest,env,row['eligible'],earned,int(first),row['rule_version'],store.now()))
    post(c,store,guest,env,'buy:'+oid,earned,'Завершённый заказ '+oid)


def activity(c, guest, env, now, days):
    since=(dt.datetime.fromisoformat(now)-dt.timedelta(days=days)).isoformat(timespec='seconds')
    return c.execute("""SELECT COUNT(*) AS purchases,COALESCE(SUM(net_minor),0) AS eligible FROM club_purchase
        WHERE guest_id=? AND sales_mode=? AND reversed_at IS NULL AND completed_at BETWEEN ? AND ?""",(guest,env,since,now)).fetchone()


def account(c,store,guest):
    env=mode(store);now=store.now()
    recent=activity(c,guest,env,now,90);longer=activity(c,guest,env,now,180)
    ever=c.execute('SELECT 1 FROM club_purchase WHERE guest_id=? AND sales_mode=? AND reversed_at IS NULL LIMIT 1',(guest,env)).fetchone()
    tier=TIERS[1 if ever else 0]
    for i,count,minimum,row in ((2,3,750000,recent),(3,5,2000000,recent),(4,8,4000000,recent),(5,15,7500000,longer)):
        if row['purchases']>=count and row['eligible']>=minimum:tier=TIERS[i]
    entries=[dict(x) for x in c.execute("""SELECT balance_delta,debt_delta,reason,created_at FROM club_wallet_entries
        WHERE guest_id=? AND sales_mode=? ORDER BY created_at DESC,source DESC LIMIT 30""",(guest,env))]
    return dict(**balance(c,guest,env),tier=tier,days_90=dict(recent),history=entries)


def stock(c, campaign):
    cid=campaign['id']
    given=c.execute("SELECT COUNT(*) FROM club_reward_claims WHERE campaign_id=? AND state IN ('reserved','issued')",(cid,)).fetchone()[0]
    total=c.execute('SELECT COUNT(*) FROM club_reward_codes WHERE campaign_id=?',(cid,)).fetchone()[0]
    cap=min(total,campaign['face_cap_minor']//campaign['unit_value_minor'])
    if campaign['unit_cost_minor']:cap=min(cap,campaign['cost_cap_minor']//campaign['unit_cost_minor'])
    return max(0,cap-given)


def eligibility(c, campaign, guest, now):
    cid=campaign['id'];env=campaign['sales_mode']
    history=activity(c,guest,env,now,campaign['period_days'])
    if history['purchases']<campaign['min_orders'] or history['eligible']<campaign['min_net_minor']:return 'purchase_required'
    if not campaign['enabled'] or not campaign['starts_at']<=now<campaign['ends_at']:return 'campaign_closed'
    purse=balance(c,guest,env)
    if purse['balance']<campaign['price'] or purse['debt']:return 'insufficient_pearls'
    if c.execute("SELECT COUNT(*) FROM club_reward_claims WHERE guest_id=? AND campaign_id=? AND state IN ('reserved','issued')",(guest,cid)).fetchone()[0]>=campaign['per_user']:return 'reward_user_limit'
    if not stock(c,campaign):return 'campaign_exhausted'
    return ''


def utc(value):
    try:
        date=dt.datetime.fromisoformat(value)
        if date.tzinfo:return date.astimezone(dt.timezone.utc).isoformat(timespec='seconds')
    except (TypeError,ValueError,OverflowError):pass
    abort(400,description='invalid_campaign_date')


def new_campaign(c, store, data):
    fields={'period_days':(1,365),'min_orders':(1,100),'min_net_minor':(0,10000000000),
            'per_user':(1,20),'price':(0,10000000),'unit_cost_minor':(0,100000000),
            'unit_value_minor':(1,100000000),'cost_cap_minor':(0,100000000000),'face_cap_minor':(1,100000000000)}
    for key,(low,high) in fields.items():
        if type(data.get(key)) is not int or not low<=data[key]<=high:abort(400,description='invalid_campaign_limits')
    for key,limit in (('title',100),('rules',1200)):
        if not isinstance(data.get(key),str) or not 1<=len(data[key].strip())<=limit:abort(400,description='invalid_campaign_text')
    env=mode(store)
    if env=='live' and not live_allowed():abort(403,description='live_campaign_locked')
    fund=data.get('fund')
    start,end=utc(data.get('starts_at')),utc(data.get('ends_at'))
    if fund not in ('purchases','games','partner') or end<=max(start,store.now()) or data['unit_cost_minor']>data['cost_cap_minor'] or data['unit_value_minor']>data['face_cap_minor']:
        abort(400,description='invalid_campaign_budget_or_schedule')
    codes=data.get('codes')
    if not isinstance(codes,list) or not 1<=len(codes)<=250 or any(not isinstance(s,str) or not re.fullmatch(r'[A-Z0-9][A-Z0-9-]{7,63}',s) for s in codes):
        abort(400,description='invalid_partner_codes')
    if env=='preview' and any(not s.startswith('TEST-') for s in codes):abort(400,description='test_codes_required')
    if env=='live' and any(s.startswith('TEST-') for s in codes):abort(400,description='test_codes_not_eligible')
    if len(set(codes))!=len(codes):abort(409,description='duplicate_codes')
    cid=uid()
    c.execute("""INSERT INTO club_reward_campaigns(id,title,rules,sales_mode,fund,starts_at,ends_at,period_days,min_orders,min_net_minor,
          per_user,price,unit_cost_minor,unit_value_minor,cost_cap_minor,face_cap_minor,created_at)
          VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
          (cid,data['title'].strip(),data['rules'].strip(),env,fund,start,end,*(data[key] for key in fields),store.now()))
    for code in codes:
        fingerprint=hashlib.sha256(code.encode()).hexdigest()
        result=c.execute("""INSERT INTO club_reward_codes(id,campaign_id,fingerprint,ciphertext) VALUES(?,?,?,?)
            ON CONFLICT(fingerprint) DO NOTHING""",(uid(),cid,fingerprint,store.encrypt(code)))
        if result.rowcount!=1:abort(409,description='duplicate_codes')
    store.a.audit(c,'create','club_campaign',cid,{'fund':fund,'count':len(codes),'mode':env})
    return cid


def reserve(c, store, cid, guest):
    rule=c.execute('SELECT * FROM club_reward_campaigns WHERE id=? AND sales_mode=?',(cid,mode(store))).fetchone()
    if not rule:abort(404)
    denied=eligibility(c,rule,guest,store.now())
    if denied:abort(409,description=denied)
    code=c.execute("""SELECT p.id FROM club_reward_codes p WHERE p.campaign_id=?
        AND NOT EXISTS(SELECT 1 FROM club_reward_claims r WHERE r.code_id=p.id) ORDER BY p.id LIMIT 1""",(cid,)).fetchone()
    if not code:abort(409,description='campaign_exhausted')
    claim=uid();now=store.now()
    c.execute("INSERT INTO club_reward_claims(id,campaign_id,guest_id,code_id,state,created_at) VALUES(?,?,?,?,'reserved',?)",(claim,cid,guest,code[0],now))
    post(c,store,guest,rule['sales_mode'],'reserve:'+claim,-rule['price'],'Резерв · '+rule['title'])
    c.execute("INSERT INTO club_reward_history(claim_id,state,created_at) VALUES(?,'reserved',?)",(claim,now))
    return {'id':claim,'state':'reserved'}


def finish(c, store, claim, guest, action):
    row=c.execute("""SELECT r.*,p.title,p.price,p.sales_mode,p.period_days,p.min_orders,p.min_net_minor,p.ends_at
        FROM club_reward_claims r JOIN club_reward_campaigns p ON p.id=r.campaign_id
        WHERE r.id=? AND r.guest_id=? AND p.sales_mode=?""",(claim,guest,mode(store))).fetchone()
    if not row:abort(404)
    old=row['state'];target='issued' if action=='issue' else 'cancelled'
    if old not in ('reserved',target):abort(409,description='claim_state_conflict')
    if old!=target:
        now=store.now()
        if target=='issued':
            history=activity(c,guest,row['sales_mode'],now,row['period_days'])
            if history['purchases']<row['min_orders'] or history['eligible']<row['min_net_minor'] or balance(c,guest,row['sales_mode'])['debt']:
                abort(409,description='purchase_required')
            if now>=row['ends_at']:abort(409,description='campaign_closed')
            c.execute("UPDATE club_reward_claims SET state='issued' WHERE id=?",(claim,))
        else:
            post(c,store,guest,row['sales_mode'],'release:'+claim,row['price'],'Отмена резерва · '+row['title'])
            c.execute("UPDATE club_reward_claims SET state='cancelled',code_id=NULL WHERE id=?",(claim,))
        c.execute('INSERT INTO club_reward_history(claim_id,state,created_at) VALUES(?,?,?)',(claim,target,now))
    return {'id':claim,'state':target}


def register(store, route):
    app=store.app; a=store.a

    def club():
        guest, authenticated=store.identity()
        with store.db() as c:
            rules=store.settings(c)['pearls']
            env=mode(store)
            rows=[{**dict(r),'left':stock(c,r),'blocked':eligibility(c,r,guest,store.now())}
                  for r in c.execute("SELECT * FROM club_reward_campaigns WHERE sales_mode=? AND enabled=1 ORDER BY ends_at,id LIMIT 40",(env,))]
            claims=[dict(x) for x in c.execute("""SELECT r.id,r.state,p.title FROM club_reward_claims r JOIN club_reward_campaigns p ON p.id=r.campaign_id
               WHERE r.guest_id=? AND p.sales_mode=? ORDER BY r.created_at DESC LIMIT 50""",(guest,env))]
            body=render_template('club.html',settings=rules,active=effective(store,rules),preview=store.a.DEMO_MODE,
                                   authenticated=authenticated,wallet=account(c,store,guest),campaigns=rows,claims=claims,csrf=a.csrf_token())
            return Response(body,headers={'Cache-Control':'private, no-store'})
    route('/club','pearl_club_page',club)

    def claim_result(action):
        guest,authenticated=store.identity()
        if not authenticated:abort(401)
        env=mode(store)
        if env=='live' and not live_allowed():abort(403,description='live_campaign_locked')
        data=request.get_json(); target=data.get('id')
        if not isinstance(target,str) or not re.fullmatch(r'[a-f0-9]{32}',target):abort(400)
        with store.db() as c:
            profile=store.ensure_profile(c,guest)
            if profile['blocked']:abort(403)
            if action=='code':
                row=c.execute("""SELECT p.ciphertext FROM club_reward_claims r JOIN club_reward_codes p ON p.id=r.code_id
                    JOIN club_reward_campaigns s ON s.id=r.campaign_id
                    WHERE r.id=? AND r.guest_id=? AND r.state='issued' AND s.sales_mode=?""",(target,guest,env)).fetchone()
                if not row:abort(404)
                return jsonify(code=store.decrypt(row['ciphertext']))
            receipt,replay=request_receipt(c,guest,'club:'+action,data)
            if replay:return jsonify(replay[0]),replay[1]
            result=reserve(c,store,target,guest) if action=='reserve' else finish(c,store,target,guest,action)
            save_receipt(c,guest,'club:'+action,receipt,result,200,store.now())
        return jsonify(result)
    for action in ('reserve','issue','cancel','code'):
        route('/api/club/'+action,'club_'+action,lambda action=action:claim_result(action),('POST',))

    def admin_page():
        with store.db() as c:
            rows=[{**dict(r),'remaining':stock(c,r)} for r in c.execute(
                'SELECT * FROM club_reward_campaigns WHERE sales_mode=? ORDER BY created_at DESC LIMIT 100',(mode(store),))]
            from flask import session
            return render_template('club_admin.html',campaigns=rows,preview=a.DEMO_MODE,write=store.principal_can('loyalty.write'),csrf=session.get('admin_csrf',''))
    route('/admin/club','club_admin_page',admin_page,permission='loyalty.read')

    def admin_create():
        with store.db() as c:return jsonify(id=new_campaign(c,store,request.get_json())),201
    route('/api/admin/club/campaigns','club_campaign_add',admin_create,('POST',),permission='loyalty.write')

    def admin_disable(cid):
        with store.db() as c:
            effect=c.execute('UPDATE club_reward_campaigns SET enabled=0 WHERE id=? AND sales_mode=?',(cid,mode(store)))
            if effect.rowcount!=1:abort(404)
            a.audit(c,'disable','club_campaign',cid)
        return jsonify(ok=True)
    route('/api/admin/club/campaigns/<cid>/close','club_campaign_disable',admin_disable,('POST',),permission='loyalty.write')
