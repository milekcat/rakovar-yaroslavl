"""Public-entry acceptance for the shared commerce, games, delivery and club."""
import base64
import datetime as dt
import hashlib
import hmac
import json
import uuid

import pytest

from test_app import admin_login, app_module, client
from test_shop import order, shop


def token(c):
    return {'X-CSRF-Token':c.get('/api/store/auth/token').json['csrf_token']}


def post(c, path, headers, payload, key=None):
    return c.post(path,headers={**headers,'Idempotency-Key':key or uuid.uuid4().hex},json=payload)


def managed(c):
    return {'X-CSRF-Token':admin_login(c)}


def run_status(c,headers,oid,value):
    return c.patch('/api/admin/orders/'+oid,headers=headers,json={'status':value})


def settings(c,headers,value):
    return c.put('/api/admin/store/settings',headers=headers,json=value)


def test_weight_revision_minor_units_csrf_and_locked_payment(shop):
    c,a,h,g=shop
    admin=managed(c);h=token(c)
    assert settings(c,admin,{'pearls':{'enabled':True,'version':1,'rate':10,'first_bonus':200}}).status_code==200
    response=order(c,h,delivery_mode='pickup',items=[{'id':'crayfish-medium-kg','quantity':1},{'id':'sauce-creamy-garlic','quantity':1}])
    assert response.status_code==201,response.text
    oid=response.json['order_id']
    desk='/api/admin/store/orders/'+oid
    own='/api/store/orders/'+oid
    buyer='/account/orders/'+oid
    foreign=a.app.test_client()
    assert foreign.get(buyer).status_code==404
    assert 'Предварительный итог' in c.get(buyer).text
    data={'revision':0,'quantities_milli':{'crayfish-medium-kg':1111},'reason':'Вес зафиксирован после взвешивания'}
    estimate=post(c,desk+'/weight-preview',admin,data)
    assert estimate.status_code==200,estimate.text
    assert estimate.json['total_minor']==406738
    assert run_status(c,admin,oid,'paid').status_code==409
    assert post(c,desk+'/revise',{},data).status_code==400
    key=uuid.uuid4().hex
    updated=post(c,desk+'/revise',admin,data,key)
    assert updated.status_code==200,updated.text
    assert post(c,desk+'/revise',admin,data,key).json==updated.json
    assert post(c,desk+'/revise',admin,data).status_code==409
    assert post(foreign,own+'/accept',token(foreign),{'revision':1}).status_code==404
    assert post(c,own+'/accept',h,{'revision':0}).status_code==409
    assert post(c,own+'/message',h,{'text':'Комментарий к весу'}).status_code==200
    assert 'Комментарий к весу' in c.get(desk+'/desk').text
    assert post(c,own+'/accept',h,{'revision':1}).status_code==200
    receipt={'revision':1,'amount_minor':updated.json['total_minor'],'confirmed':True,'method':'cash','reference':'local-acceptance-receipt-1'}
    assert post(c,desk+'/receipt',admin,{**receipt,'amount_minor':1}).status_code==409
    assert post(c,desk+'/receipt',admin,receipt).status_code==200
    assert c.get('/api/store/profile').json['club']['balance']==0
    assert run_status(c,admin,oid,'completed').status_code==200
    assert run_status(c,admin,oid,'completed').status_code==200
    balance=c.get('/api/store/profile').json['club']
    assert balance['balance']==600 and balance['tier']=='Юнга'
    blob=b'%PDF-1.4\n'+b'x'*50
    uploaded=post(c,desk+'/file',admin,{'mime':'application/pdf','base64':base64.b64encode(blob).decode()})
    assert uploaded.status_code==200,uploaded.text
    download=buyer+'/receipts/'+uploaded.json['id']
    assert c.get(download).data==blob and foreign.get(download).status_code==404
    assert run_status(c,admin,oid,'cancelled').status_code==409
    refund={**receipt,'reference':'local-acceptance-refund-1'}
    key=uuid.uuid4().hex
    sent=post(c,desk+'/refund',admin,refund,key)
    assert sent.status_code==200 and post(c,desk+'/refund',admin,refund,key).json==sent.json
    club=c.get('/api/store/profile').json['club']
    assert club['balance']==0 and sorted(e['balance_delta'] for e in club['history'])==[-600,600]


def test_cart_recommendations_stock_editorial_and_sales_history(shop,monkeypatch):
    c,a,h,g=shop
    cray='live-crayfish-mini-kg';cream='sauce-creamy-garlic';chili='sauce-sweet-chili'
    def cart(ids):return post(c,'/api/store/recommendations',h,{'ids':ids}).json['items']
    assert not cart([])
    assert cart([cray])[0]=={'id':cream,'reason':'Подходит к заказу'}
    assert cream not in [p['id'] for p in cart([cray,cream])]
    admin=managed(c);h=token(c)
    assert settings(c,admin,{'cart_advice_mode':'editorial','cart_advice_products':[chili,cream]}).status_code==200
    assert [i['id'] for i in cart([cray])]==[chili,cream]
    assert settings(c,admin,{'cart_advice_mode':'off'}).status_code==200 and not cart([cray])
    assert settings(c,admin,{'cart_advice_mode':'auto','cart_advice_products':[]}).status_code==200
    with a.connect_db() as db:
        for i in range(5):
            when=a.NOW() if i!=4 else (dt.datetime.now(dt.timezone.utc)-dt.timedelta(days=95)).isoformat()
            key='pair-'+str(i)
            items=json.dumps([{'id':cray,'line_total':200},{'id':chili,'line_total':60},{'id':cream,'line_total':0,'gift':True}])
            db.execute("""INSERT INTO orders(id,created_at,customer_label,contact_label,delivery_mode,address_label,items_json,
                     subtotal_rub,discount_rub,delivery_rub,total_rub,status,is_demo) VALUES(?,?,'','','pickup','',?,260,0,0,260,'completed',0)""",(key,when,items))
            db.execute("INSERT INTO shop_order_quotes VALUES(?,?,'',0,0,0,0)",(key,'preview' if i==3 else 'live'))
            db.execute("INSERT INTO shop_order_calculations VALUES(?,0,?,26000,0,0,0,26000,'',?)",(key,items,when))
            db.execute("INSERT INTO shop_order_invoices VALUES(?,0,26000,'checkout',?)",(key,when))
            db.execute("INSERT INTO shop_order_settlements VALUES(?,'receipt','cash',26000,?,'fixture',?)",(key,key,when))
    assert cart([cray])[0]=={'id':chili,'reason':'Покупали вместе'}
    with a.connect_db() as db:
        db.execute("UPDATE orders SET status='refunded' WHERE id='pair-1'")
        db.execute('UPDATE shop_inventory SET tracked=1,quantity_milli=0 WHERE product_id=?',(chili,))
    assert cart([cray])==[{'id':cream,'reason':'Подходит к заказу'}]
    monkeypatch.setattr(a,'DEMO_MODE',False)
    assert not cart([cray])
    assert post(c,'/api/store/quote',h,{'items':[{'id':cray,'quantity':1}]}).status_code==409


def account(c,email='fixture-customer@example.com'):
    h=token(c)
    result=post(c,'/api/store/auth/register',h,{'email':email,'password':'fixture-password-0385'})
    assert result.status_code==201,result.text
    return token(c)


def test_reward_caps_and_owner_and_refund_debt(shop):
    c,a,h,g=shop
    admin=managed(c)
    h=account(c)
    assert settings(c,admin,{'pearls':{'enabled':True,'version':1,'rate':10,'first_bonus':200}}).status_code==200
    when=dt.datetime.fromisoformat(a.NOW())
    campaign=dict(title='Подарок участнику',rules='Один код на заказ',fund='partner',
        starts_at=(when-dt.timedelta(days=1)).isoformat(),ends_at=(when+dt.timedelta(days=2)).isoformat(),
        period_days=90,min_orders=1,min_net_minor=0,per_user=2,price=100,
        unit_cost_minor=1000,unit_value_minor=10000,cost_cap_minor=1000,face_cap_minor=10000,
        codes=['TEST-PARTNER-CODE-0123','TEST-PARTNER-CODE-0456'])
    r=post(c,'/api/admin/club/campaigns',admin,campaign)
    assert r.status_code==201,r.text
    cid=r.json['id']
    assert post(c,'/api/club/reserve',h,{'id':cid}).json['error']=='purchase_required'
    buy=order(c,h,items=[{'id':'sauce-creamy-garlic','quantity':2}]).json['order_id']
    desk='/api/admin/store/orders/'+buy
    payload={'revision':0,'amount_minor':18000,'confirmed':True,'method':'cash','reference':'receipt-club-fixture'}
    assert post(c,desk+'/receipt',admin,payload).status_code==200
    assert run_status(c,admin,buy,'completed').status_code==200
    key=uuid.uuid4().hex
    held=post(c,'/api/club/reserve',h,{'id':cid},key)
    assert held.status_code==200 and post(c,'/api/club/reserve',h,{'id':cid},key).json==held.json
    claim=held.json['id']
    assert post(c,'/api/club/reserve',h,{'id':cid}).json['error']=='campaign_exhausted'
    assert post(c,'/api/club/code',h,{'id':claim}).status_code==404
    other=a.app.test_client()
    oh=account(other,'unrelated@example.com')
    assert post(other,'/api/club/issue',oh,{'id':claim}).status_code==404
    assert post(c,'/api/club/issue',h,{'id':claim}).status_code==200
    assert post(c,'/api/club/code',h,{'id':claim}).json['code'] in campaign['codes']
    assert post(c,desk+'/refund',admin,{**payload,'reference':'return-club-fixture'}).status_code==200
    wallet=c.get('/api/store/profile').json['club']
    assert wallet['balance']==0 and wallet['debt']==100
    assert post(c,'/api/club/cancel',h,{'id':claim}).status_code==409
    assert post(c,'/api/club/reserve',h,{'id':cid}).json['error']=='purchase_required'


def test_games_resume_puzzles_are_private_and_chef_merge_and_aquarium_work(shop,monkeypatch):
    import marina, puzzle_engine
    c,a,h,g=shop
    clock=[200000]
    monkeypatch.setattr(marina,'now_ms',lambda:clock[0])
    def act(game,command='action',**fields):
        path='/api/marina/'+game
        prev=c.get(path).json
        result=post(c,path,h,{'revision':prev['revision'],'session_id':prev.get('session_id'),'command':command,**fields})
        clock[0]+=1500
        assert result.status_code==200,result.text
        return result.json
    for slug in ('match-4','merge','aquarium','river','chef','memory'):
        assert c.get('/games/'+slug).status_code==200
        assert act(slug,'start',level=1,timed=False)['phase']=='active'
    board=c.get('/api/marina/match-4').json['state']['board']
    a1,b1=puzzle_engine.legal_swaps(board)[0]
    current=c.get('/api/marina/match-4').json
    assert post(c,'/api/marina/match-4',h,{'revision':current['revision'],'command':'start','level':2}).status_code==409
    assert act('match-4','pause')['phase']=='paused'
    assert act('match-4','resume')['phase']=='active'
    assert act('match-4',action={'type':'swap','a':a1,'b':b1})['phase']=='won'
    assert '21 XP' in c.get('/games').text
    outside=a.app.test_client()
    assert outside.get('/api/marina/match-4').json['state'] is None
    assert 'deck' not in c.get('/api/marina/memory').json['state']
    for action in ({'type':'produce','chain':0},{'type':'produce','chain':0},{'type':'move','from':0,'to':1},{'type':'serve'}):
        merge=act('merge',action=action)
    assert merge['state']['done']==1
    aquarium=act('aquarium',action={'type':'place','item':3,'place':2})
    assert aquarium['unlock']==1 and aquarium['state']['layout'][0]['place']==2
    act('chef',action={'type':'station','station':0})
    assert act('chef',action={'type':'station','station':3})['state']['done']==1
    clock[0]+=45000
    assert act('river',action={'type':'finish'})['phase']=='lost'


def add_courier(a, identity):
    from werkzeug.security import generate_password_hash
    with a.connect_db() as db:
        db.execute("INSERT INTO staff_accounts(id,username,password_hash,role,created_at) VALUES(?,?,?,'courier',1)",
                   (identity,identity,generate_password_hash('courier-testing-password')))
    browser=a.app.test_client()
    browser.get('/team/rakovar-control/login')
    with browser.session_transaction() as s:csrf=s['admin_csrf']
    response=browser.post('/team/rakovar-control/login',data={'username':identity,'password':'courier-testing-password','csrf_token':csrf})
    assert response.status_code==302,response.text
    with browser.session_transaction() as s:return browser,{'X-CSRF-Token':s['admin_csrf']}


def test_delivery_receipt_and_handover_checkout_to_courier(shop):
    c,a,h,g=shop
    admin=managed(c);h=token(c)
    courier,ch=add_courier(a,'courier-one')
    wrong,wh=add_courier(a,'courier-two')
    response=order(c,h,delivery_mode='delivery',address='Тестовый адрес: улица, дом 10',items=[{'id':'set-classic','quantity':1}])
    assert response.status_code==201,response.text
    oid=response.json['order_id'];url='/api/staff/courier/tasks/'+oid
    assert run_status(c,admin,oid,'confirmed').status_code==200
    assigned=post(c,'/api/admin/delivery/'+oid+'/assign',admin,{'staff_id':'courier-one'})
    assert assigned.status_code==200,assigned.text
    assert wrong.get('/api/staff/courier/tasks').json['tasks']==[]
    assert post(wrong,url+'/accept',wh,{'revision':1}).status_code==404
    assert post(courier,url+'/accept',ch,{'revision':1}).status_code==200
    assert post(courier,url+'/pickup',ch,{'revision':2}).status_code==409
    for state in ('preparing','ready'):assert run_status(c,admin,oid,state).status_code==200
    assert post(courier,url+'/pickup',ch,{'revision':2}).status_code==200
    assert post(courier,url+'/arrive',ch,{'revision':3}).status_code==200
    with a.connect_db() as db:
        proof=db.execute('SELECT proof FROM shop_delivery_tasks WHERE order_id=?',(oid,)).fetchone()[0]
        code=a.store.decrypt(proof)
    assert code in c.get('/account/orders/'+oid).text
    assert post(courier,url+'/handover',ch,{'revision':4,'code':code}).json['error']=='payment_evidence_required'
    location={'revision':4,'seq':1,'latitude':57.6,'longitude':39.8,'accuracy_m':10,
              'captured_at':dt.datetime.now(dt.timezone.utc).timestamp(),'consent':True}
    assert post(courier,url+'/location',ch,location).status_code==200
    assert post(courier,url+'/location',ch,location).status_code==422
    pay={'revision':0,'amount_minor':response.json['total_rub']*100,'confirmed':True,'method':'cash','reference':'route-receipt-one'}
    assert post(c,'/api/admin/store/orders/'+oid+'/receipt',admin,pay).status_code==200
    wrong_code='111111' if code!='111111' else '111112'
    assert post(courier,url+'/handover',ch,{'revision':4,'code':wrong_code}).status_code==422
    k=uuid.uuid4().hex
    delivered=post(courier,url+'/handover',ch,{'revision':4,'code':code},k)
    assert delivered.status_code==200,delivered.text
    assert post(courier,url+'/handover',ch,{'revision':4,'code':code},k).json==delivered.json
    assert courier.get('/api/staff/courier/tasks').json['tasks']==[]
    with a.connect_db() as db:
        assert db.execute('SELECT status FROM orders WHERE id=?',(oid,)).fetchone()[0]=='completed'
        assert not db.execute('SELECT 1 FROM shop_delivery_location WHERE order_id=?',(oid,)).fetchone()


def test_sandbox_ignores_browser_and_accepts_verified_exact_provider_state(shop,monkeypatch):
    import payment_sandbox
    c,a,h,g=shop
    monkeypatch.setenv('YOOKASSA_TEST_SHOP_ID','12340000')
    monkeypatch.setenv('YOOKASSA_TEST_SECRET','test_'+'Q'*24)
    monkeypatch.setenv('YOOKASSA_TEST_RETURN_ORIGIN','https://fixture.example.net')
    monkeypatch.setenv('YOOKASSA_TEST_WEBHOOK_ENABLED','1')
    remote_id='e1e5290a-dcdb-4c33-abea-623350190002'
    pending={'id':remote_id,'status':'pending','paid':False,'test':True,'amount':{'value':'90.00','currency':'RUB'},
             'confirmation':{'confirmation_url':'https://yoomoney.ru/checkout/fixture'}}
    calls=[]
    def provider(cfg,path,body=None,idem=None):
        calls.append((path,body,idem))
        if body:return {**pending,'metadata':body['metadata']}
        return {**pending,'metadata':{'order_id':oid,'revision':'0'}}
    monkeypatch.setattr(payment_sandbox,'provider',provider)
    created=order(c,h,payment_method='yookassa_test',items=[{'id':'sauce-creamy-garlic','quantity':1}])
    assert created.status_code==201,created.text
    oid=created.json['order_id'];api='/api/store/orders/'+oid+'/online/'
    assert c.get('/account/orders/'+oid+'?payment=succeeded').status_code==200
    started=post(c,api+'start',h,{})
    assert started.status_code==200 and len(calls)==1
    assert post(c,api+'start',h,{}).json==started.json and len(calls)==1
    fake=c.post('/api/webhooks/yookassa-test',json={'event':'payment.succeeded','object':{'id':remote_id,'paid':True}})
    assert fake.json['status']=='pending'
    pending['status']='succeeded';pending['paid']=True;pending['amount']['value']='89.00'
    assert post(c,api+'verify',h,{}).status_code==502
    pending['amount']['value']='90.00'
    assert post(c,api+'verify',h,{}).json['status']=='succeeded'
    assert c.get('/api/store/profile').json['orders'][0]['status']=='paid'
    with a.connect_db() as db:assert db.execute('SELECT COUNT(*) FROM shop_order_settlements WHERE order_id=?',(oid,)).fetchone()[0]==1


def test_max_signed_launch_single_browser_and_explicit_link(shop):
    from urllib.parse import urlencode
    import time
    c,a,h,g=shop
    a.MAX_BOT_TOKEN='fixture-bot-token-only'
    params={'auth_date':str(int(time.time())),'user':json.dumps({'id':179862,'first_name':'Test'},separators=(',',':'))}
    secret=hmac.new(b'WebAppData',a.MAX_BOT_TOKEN.encode(),hashlib.sha256).digest()
    params['hash']=hmac.new(secret,'\n'.join(f'{k}={params[k]}' for k in sorted(params)).encode(),hashlib.sha256).hexdigest()
    signed=urlencode(params)
    h=account(c)
    assert post(c,'/api/max/auth',{}, {'init_data':signed}).status_code==400
    assert post(c,'/api/max/auth',h,{'init_data':signed}).json['status']=='link_required'
    other=a.app.test_client();other_h=token(other)
    equivalent=urlencode(list(reversed(list(params.items()))))
    assert post(other,'/api/max/auth',other_h,{'init_data':equivalent}).status_code==409
    assert post(c,'/api/store/auth/link-max',h,{'init_data':signed,'confirm':True}).status_code==200
    expected=c.get('/api/store/profile').json['guest_id']
    with a.connect_db() as db:
        row=db.execute('SELECT guest_id FROM shop_max_link').fetchone()
        assert row[0]==expected
    assert post(c,'/api/max/auth',h,{'init_data':signed}).json['status']=='authenticated'
    assert c.get('/manifest.webmanifest').mimetype=='application/manifest+json'
    assert c.get('/sw.js').headers['Service-Worker-Allowed']=='/'
    assert 'без связи' in c.get('/offline').text


def test_game_calendar_staff_only_and_restores_saved_progress(shop):
    from zoneinfo import ZoneInfo
    c, a, h, _ = shop
    game = '/api/marina/match-4'
    calendar = '/api/admin/marina/settings'
    assert c.post(calendar, headers=h, json={'shown': []}).status_code == 401
    admin = managed(c)
    player = token(c)
    game_start = post(c, game, player, {'level': 1, 'revision': -1, 'command': 'start'})
    assert game_start.status_code == 200
    now = dt.datetime.now(ZoneInfo('Europe/Moscow'))
    format_minute = '%Y-%m-%dT%H:%M'
    start = (now + dt.timedelta(hours=1)).strftime(format_minute)
    end = (now + dt.timedelta(hours=2)).strftime(format_minute)
    payload = {'shown': ['match-4', 'memory'],
               'calendar': {'match-4': {'starts_at': start, 'ends_at': end}}}
    assert post(c, calendar, admin, payload).status_code == 200
    assert c.get('/games/match-4').status_code == 404 and c.get(game).status_code == 404
    assert c.get('/games/memory').status_code == 200
    assert start in c.get('/admin/games').text
    assert 'Игроков 1' in c.get('/admin/games').text
    payload['calendar']['match-4'] = {'starts_at': end, 'ends_at': start}
    assert post(c, calendar, admin, payload).status_code == 400
    assert c.get(game).status_code == 404
    payload['calendar']['match-4'] = {'starts_at': '', 'ends_at': ''}
    assert post(c, calendar, admin, payload).status_code == 200
    assert c.get(game).json['session_id'] == game_start.json['session_id']
