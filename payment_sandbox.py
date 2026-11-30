"""YooKassa test shop adapter. Browser callbacks never represent payment."""
import base64
import json
import os
import re
import time
import uuid
from urllib.error import URLError, HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener

from flask import abort, jsonify, request

from connections import NoRedirect
import order_desk


REMOTE_ID = re.compile(r'[a-f0-9-]{30,50}')
CONFIRMATION_HOSTS = ('yookassa.ru','yoomoney.ru')


def configuration(store):
    shop=os.environ.get('YOOKASSA_TEST_SHOP_ID','')
    key=os.environ.get('YOOKASSA_TEST_SECRET','')
    origin=os.environ.get('YOOKASSA_TEST_RETURN_ORIGIN','')
    hook=os.environ.get('YOOKASSA_TEST_WEBHOOK_ENABLED')=='1'
    try:
        url=urlsplit(origin)
        allowed=(url.scheme=='https' and url.hostname and not url.username and not url.password and
                 url.path in ('','/') and not url.query and not url.fragment)
    except ValueError:
        allowed=False
    if (store.a.DEMO_MODE and re.fullmatch(r'[0-9]{4,16}',shop) and
        re.fullmatch(r'test_[A-Za-z0-9_-]{16,100}',key) and allowed):
        return shop,key,origin.rstrip('/'),hook
    return None


def provider(config,path,body=None, idem=None):
    shop,key,_,_=config
    headers={'Authorization':'Basic '+base64.b64encode((shop+':'+key).encode()).decode(),'Accept':'application/json'}
    if body is not None:headers.update({'Content-Type':'application/json','Idempotence-Key':idem})
    payload=json.dumps(body).encode() if body is not None else None
    req=Request('https://api.yookassa.ru/v3/payments'+path,data=payload,headers=headers,method='POST' if body is not None else 'GET')
    try:
        with build_opener(NoRedirect()).open(req,timeout=7) as response:
            return json.loads(response.read(65536))
    except (URLError,HTTPError,ValueError,TimeoutError):abort(503,description='provider_reconciliation_required')


def amount(minor):
    return str(minor//100)+'.'+f'{minor%100:02d}'


def matches(remote, oid, bill, expected=None):
    if not isinstance(remote,dict):return False
    rid,value,metadata=remote.get('id'),remote.get('amount'),remote.get('metadata')
    return (isinstance(rid,str) and REMOTE_ID.fullmatch(rid) and (expected is None or expected==rid)
            and remote.get('test') is True and isinstance(value,dict) and value.get('currency')=='RUB'
            and value.get('value')==amount(bill['total_minor']) and isinstance(metadata,dict)
            and metadata.get('order_id')==oid and metadata.get('revision')==str(bill['revision']))


def checkout_url(remote):
    confirmation=remote.get('confirmation')
    link=confirmation.get('confirmation_url') if isinstance(confirmation,dict) else None
    if not isinstance(link,str) or len(link)>2000:return None
    try:parsed=urlsplit(link)
    except ValueError:return None
    host=parsed.hostname or ''
    return link if parsed.scheme=='https' and not parsed.username and not parsed.password and any(host==domain or host.endswith('.'+domain) for domain in CONFIRMATION_HOSTS) else None


def invoice(c, oid):
    row=c.execute('SELECT * FROM shop_order_invoices WHERE order_id=?',(oid,)).fetchone()
    if not row or row['total_minor']<=0:abort(409,description='invoice_required')
    return row


def verify(store,cfg,oid,rid,guest=None):
    with store.db() as c:
        o=order_desk.get_order(c,oid,guest)
        p=c.execute('SELECT * FROM shop_test_payment WHERE order_id=? AND external_id=?',(oid,rid)).fetchone()
        if not p or o['payment_method']!='yookassa_test':abort(404)
        if p['phase'] in ('succeeded','canceled'):return {'status':p['phase']}
        bill=invoice(c,oid)
    remote=provider(cfg,'/'+rid)
    if not matches(remote,oid,bill,rid):abort(502,description='provider_identity_mismatch')
    stage=remote.get('status')
    if stage not in ('pending','waiting_for_capture','succeeded','canceled'):abort(502,description='provider_unknown_status')
    if stage in ('pending','waiting_for_capture'):return {'status':'pending'}
    with store.db() as c:
        order=order_desk.get_order(c,oid,guest)
        p=c.execute('SELECT phase FROM shop_test_payment WHERE order_id=? AND external_id=?',(oid,rid)).fetchone()
        if not p:abort(409)
        if p['phase'] in ('succeeded','canceled'):return {'status':p['phase']}
        if stage=='succeeded':
            if remote.get('paid') is not True or order['status'] not in ('received','confirmed'):abort(409,description='provider_reconciliation_required')
            c.execute("""INSERT INTO shop_order_settlements(order_id,kind,method,amount_minor,reference,actor,created_at)
                VALUES(?,'receipt','yookassa_test',?,?,'provider:test',?)""",(oid,bill['total_minor'],rid,store.now()))
            result=store.a.transition_order(c,order,'paid')
            if isinstance(result,tuple):abort(409,description='provider_reconciliation_required')
        c.execute('UPDATE shop_test_payment SET phase=? WHERE order_id=?',(stage,oid))
    return {'status':stage}


def start(store,cfg,oid,guest):
    with store.db() as c:
        o=order_desk.get_order(c,oid,guest)
        if o['payment_method']!='yookassa_test' or o['status'] not in ('received','confirmed'):
            abort(409,description='payment_not_open')
        bill=invoice(c,oid)
        row=c.execute('SELECT * FROM shop_test_payment WHERE order_id=?',(oid,)).fetchone()
        if not row:
            key=str(uuid.uuid4())
            c.execute("INSERT INTO shop_test_payment(order_id,request_key,phase,created_at_epoch) VALUES(?,?,'creating',?)",
                      (oid,key,int(time.time())))
        else:
            key=row['request_key']
            if row['checkout_url'] or row['phase']!='creating':
                return {'status':row['phase'],'url':row['checkout_url']}
            if int(time.time())-row['created_at_epoch']>=23*3600:abort(409,description='provider_reconciliation_required')
    remote=provider(cfg,'',{'amount':{'currency':'RUB','value':amount(bill['total_minor'])},'capture':True,
                  'confirmation':{'type':'redirect','return_url':cfg[2]+'/account/orders/'+oid},
                  'description':'Раковаръ · '+oid,'metadata':{'order_id':oid,'revision':str(bill['revision'])}},key)
    if not matches(remote,oid,bill):abort(502,description='provider_identity_mismatch')
    url=checkout_url(remote)
    if not url and remote.get('status') not in ('canceled','succeeded'):abort(502,description='provider_invalid_checkout_url')
    with store.db() as c:
        row=c.execute('SELECT * FROM shop_test_payment WHERE order_id=?',(oid,)).fetchone()
        if row['external_id'] and row['external_id']!=remote['id']:abort(409,description='provider_reconciliation_required')
        if row['phase']=='creating':
            c.execute("UPDATE shop_test_payment SET external_id=?,checkout_url=?,phase='pending' WHERE order_id=?",
                      (remote['id'],url,oid))
        elif row['phase'] in ('succeeded','canceled'):return {'status':row['phase']}
    if remote.get('status') in ('succeeded','canceled'):return verify(store,cfg,oid,remote['id'],guest)
    return {'status':'pending','url':url}


def register(store,route):
    a=store.a
    def checkout(oid,action):
        cfg=configuration(store)
        if not cfg:abort(404)
        guest,_=store.identity()
        if action=='start':return jsonify(start(store,cfg,oid,guest))
        if action!='verify':abort(404)
        with store.db() as c:
            order_desk.get_order(c,oid,guest)
            row=c.execute('SELECT external_id FROM shop_test_payment WHERE order_id=?',(oid,)).fetchone()
            if not row or not row[0]:abort(409,description='payment_not_open')
            rid=row[0]
        return jsonify(verify(store,cfg,oid,rid,guest))
    route('/api/store/orders/<oid>/online/<action>','order_online',checkout,('POST',))

    @store.app.post('/api/webhooks/yookassa-test')
    def sandbox_payment_event():
        cfg=configuration(store)
        if not cfg or not cfg[3]:abort(404)
        if a.rate_limited('sandbox_payment_webhook',50):abort(429)
        data=request.get_json(silent=True)
        if not isinstance(data,dict) or data.get('event') not in ('payment.succeeded','payment.canceled'):abort(400)
        obj=data.get('object')
        rid=obj.get('id') if isinstance(obj,dict) else None
        if not isinstance(rid,str) or not REMOTE_ID.fullmatch(rid):abort(400)
        with store.db() as c:
            row=c.execute('SELECT order_id FROM shop_test_payment WHERE external_id=?',(rid,)).fetchone()
        if not row:abort(409,description='payment_not_linked')
        return jsonify(verify(store,cfg,row[0],rid))
