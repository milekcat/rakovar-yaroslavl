"""Gift checkout on isolated ledgers with document-backed issuance."""
import re
import uuid

from test_app import app_module, client, admin_login
from test_shop import shop, order
from test_unified_release import token, account


def post(client, path, headers, payload, key=None):
    return client.post(path, headers={**headers,'Idempotency-Key':key or uuid.uuid4().hex}, json=payload)


def issue(c, h, admin, amount=1500, reference='local-issued-document'):
    purchased=post(c,'/api/certificates/purchase',h,{'amount_rub':amount,'recipient':'Проверка','greeting':'С праздником!'})
    assert purchased.status_code==201,purchased.text
    pid=purchased.json['purchase_id']
    proof={'amount_minor':amount*100,'confirmed':True,'reference':reference,'method':'cash'}
    path='/api/admin/certificates/'+pid+'/issue'
    assert 'id="gift-code"' not in c.get(purchased.json['url']).text
    assert post(c,path,admin,{**proof,'confirmed':False}).status_code==400
    assert post(c,path,admin,{**proof,'amount_minor':1}).status_code==409
    key=uuid.uuid4().hex
    paid=post(c,path,admin,proof,key)
    assert paid.status_code==200,paid.text
    assert post(c,path,admin,proof,key).json==paid.json
    page=c.get(purchased.json['url'])
    assert page.headers['Cache-Control']=='private, no-store'
    code=re.search(r'<code id="gift-code">(RK-[A-F0-9]+)</code>',page.text)[1]
    return code,purchased.json['url'],proof


def test_nominals_issue_receipt_and_recipient_ownership(shop):
    c,a,_,_=shop
    client2=a.app.test_client()
    assert c.get('/certificates').text.count('data-gift-rub=')==11
    assert post(c,'/api/certificates/purchase',token(c),{'amount_rub':1500}).status_code==401
    h=account(c)
    admin={'X-CSRF-Token':admin_login(c)}
    code,url,proof=issue(c,h,admin)
    assert client2.get(url).status_code==404
    h2=account(client2,'gift-recipient@example.com')
    assert client2.get(url).status_code==404
    assert code not in c.get('/account/balance').text
    assert post(client2,'/api/certificates/activate',h2,{'code':code}).json=={'balance_minor':150000,'activated':True}
    assert post(client2,'/api/certificates/activate',h2,{'code':code}).json=={'balance_minor':150000,'activated':False}
    assert post(c,'/api/certificates/activate',h,{'code':code}).status_code==404
    another=post(c,'/api/certificates/purchase',h,{'amount_rub':1500}).json['purchase_id']
    assert post(c,'/api/admin/certificates/'+another+'/issue',admin,proof).status_code==409
    with a.connect_db() as db:
        assert db.execute('SELECT COUNT(*) FROM shop_gift_cards').fetchone()[0]==1
        enc=db.execute('SELECT code_ciphertext FROM shop_gift_cards').fetchone()[0]
        assert code not in enc and a.store.decrypt(enc)==code
        assert db.execute('SELECT COUNT(*) FROM shop_gift_ledger').fetchone()[0]==1


def test_partial_full_and_cancelled_order_gift_tender(shop):
    c,a,_,_=shop
    h=account(c)
    admin={'X-CSRF-Token':admin_login(c)}
    code,_,_=issue(c,h,admin)
    assert post(c,'/api/certificates/activate',h,{'code':code}).status_code==200
    weighted=order(c,h).json['order_id']
    data={'revision':0,'confirmed':True,'amount_minor':3500}
    assert post(c,'/api/store/orders/'+weighted+'/gift',h,data).status_code==409

    def fixed_order():
        response=order(c,h,items=[{'id':'sauce-creamy-garlic','quantity':1}])
        assert response.status_code==201
        return response.json['order_id']

    oid=fixed_order()
    own='/api/store/orders/'+oid
    desk='/api/admin/store/orders/'+oid
    key=uuid.uuid4().hex
    payment=post(c,own+'/gift',h,data,key)
    assert payment.status_code==200,payment.text
    assert payment.json=={'gift_applied_minor':3500,'due_minor':5500}
    assert post(c,own+'/gift',h,data,key).json==payment.json
    assert post(c,own+'/gift',h,data).status_code==409
    assert a.app.test_client().get('/account/orders/'+oid).status_code==404
    proof={'revision':0,'confirmed':True,'method':'cash','amount_minor':5500,'reference':'cash-balance-remainder'}
    assert post(c,desk+'/receipt',admin,{**proof,'amount_minor':9000}).status_code==409
    assert post(c,desk+'/receipt',admin,{**proof,'reference':'local-issued-document'}).status_code==409
    assert post(c,desk+'/receipt',admin,proof).status_code==200
    assert post(c,desk+'/refund',admin,{**proof,'reference':'refund-balance-remainder'}).status_code==200

    full=fixed_order()
    assert post(c,'/api/store/orders/'+full+'/gift',h,{**data,'amount_minor':9000}).json['due_minor']==0
    with a.connect_db() as db:
        assert db.execute('SELECT status FROM orders WHERE id=?',(full,)).fetchone()[0]=='paid'
    assert post(c,'/api/admin/store/orders/'+full+'/refund',admin,
                {**proof,'method':'gift_balance','amount_minor':0,'reference':'gift-balance'}).status_code==200

    cancelled=fixed_order()
    assert post(c,'/api/store/orders/'+cancelled+'/gift',h,data).status_code==200
    assert c.patch('/api/admin/orders/'+cancelled,headers=admin,json={'status':'cancelled'}).status_code==200
    with a.connect_db() as db:
        assert db.execute('SELECT remaining_minor FROM shop_gift_cards').fetchone()[0]==150000
        assert db.execute('SELECT SUM(delta_minor) FROM shop_gift_ledger').fetchone()[0]==150000


def test_preview_card_cannot_enter_live_wallet(shop,monkeypatch):
    c,a,_,_=shop
    h=account(c)
    admin={'X-CSRF-Token':admin_login(c)}
    code,url,_=issue(c,h,admin)
    monkeypatch.setattr(a,'DEMO_MODE',False)
    assert post(c,'/api/certificates/activate',h,{'code':code}).status_code==404
    assert c.get(url).status_code==404
