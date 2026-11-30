"""Assignment, opt-in latest position, and delivery proof using the settled invoice."""
import hmac
import re
import secrets
import time

from flask import Response, abort, jsonify, render_template, request, session

import delivery_policy as policy
from commerce_safety import request_receipt, save_receipt

MOVES = {'accept':('assigned','accepted'),'pickup':('accepted','en_route'),'arrive':('en_route','arrived'),
         'handover':('arrived','delivered')}


def current(c,oid):
    return c.execute('SELECT * FROM shop_delivery_tasks WHERE order_id=?',(oid,)).fetchone()


def log(c,store,oid,transition,actor):
    c.execute('INSERT INTO shop_delivery_events(id,order_id,transition,actor,at) VALUES(?,?,?,?,?)',
              (secrets.token_hex(16),oid,transition,actor,store.now()))


def customer_info(c,store,oid,staff=False):
    job=current(c,oid)
    if not job:return None
    return {'status':job['status'],'code':store.decrypt(job['proof']) if not staff and job['status'] in ('assigned','accepted','en_route','arrived') else ''}


def close(c,store,oid,actor):
    changed=c.execute("""UPDATE shop_delivery_tasks SET status='closed',revision=revision+1,
       proof='',updated_at=? WHERE order_id=? AND status NOT IN ('closed','delivered')""",(store.now(),oid))
    if changed.rowcount:log(c,store,oid,'closed',actor)
    c.execute('DELETE FROM shop_delivery_location WHERE order_id=?',(oid,))


def assign(c,store,oid,staff_id):
    order=c.execute('SELECT * FROM orders WHERE id=?',(oid,)).fetchone()
    if not order or order['delivery_mode']!='delivery' or order['status'] not in ('confirmed','paid','preparing','ready'):
        abort(409,description='order_not_assignable')
    if not c.execute('SELECT 1 FROM shop_order_invoices WHERE order_id=?',(oid,)).fetchone():abort(409,description='invoice_required')
    if not isinstance(staff_id,str) or not c.execute("SELECT 1 FROM staff_accounts WHERE id=? AND active=1 AND role='courier'",(staff_id,)).fetchone():
        abort(400,description='courier_unavailable')
    old=current(c,oid)
    if old and old['staff_id']==staff_id and old['status'] in ('assigned','accepted'):
        return {'revision':old['revision'],'status':old['status']}
    if old and old['status'] not in ('assigned','accepted'):abort(409,description='assignment_active')
    proof=store.encrypt(f'{secrets.randbelow(1000000):06d}')
    c.execute("""INSERT INTO shop_delivery_tasks(order_id,staff_id,status,proof,updated_at)
       VALUES(?,?,'assigned',?,?) ON CONFLICT(order_id) DO UPDATE SET staff_id=excluded.staff_id,
       status='assigned',attempts=0,proof=excluded.proof,updated_at=excluded.updated_at,revision=shop_delivery_tasks.revision+1""",
              (oid,staff_id,proof,store.now()))
    log(c,store,oid,'assigned',store.a.staff_access.actor())
    store.notice(c,order['guest_id'],oid,'customer','courier_assigned','Назначен курьер','Код вручения доступен в заказе.')
    return {'revision':current(c,oid)['revision'],'status':'assigned'}


def apply(c,store,job,action,data,actor):
    oid=job['order_id'];status=job['status']
    if type(data.get('revision')) is not int or data['revision']!=job['revision']:abort(409,description='delivery_changed')
    if action=='location':
        if status not in ('en_route','arrived') or data.get('consent') is not True:abort(409,description='location_not_enabled')
        previous=c.execute('SELECT seq FROM shop_delivery_location WHERE order_id=?',(oid,)).fetchone()
        values=[data.get(key) for key in ('latitude','longitude','accuracy_m','captured_at')]
        seq=data.get('seq')
        if not policy.location_valid(*values,time.time(),seq,previous[0] if previous else 0):abort(422,description='invalid_location')
        c.execute("""INSERT INTO shop_delivery_location(order_id,seq,latitude,longitude,accuracy_m,captured_at)
             VALUES(?,?,?,?,?,?) ON CONFLICT(order_id) DO UPDATE SET seq=excluded.seq,latitude=excluded.latitude,
             longitude=excluded.longitude,accuracy_m=excluded.accuracy_m,captured_at=excluded.captured_at""",
             (oid,seq,values[0],values[1],values[2],int(values[3])))
        return {'status':status,'seq':seq},200
    original,target=MOVES[action]
    if status!=original:abort(409,description='delivery_transition')
    order=c.execute('SELECT * FROM orders WHERE id=?',(oid,)).fetchone()
    if action=='pickup':
        if order['status']!='ready':abort(409,description='order_not_ready')
        change=store.a.transition_order(c,order,'out_for_delivery')
        if isinstance(change,tuple):abort(change[1],description='delivery_transition')
    if action=='handover':
        bill=c.execute('SELECT * FROM shop_order_invoices WHERE order_id=?',(oid,)).fetchone()
        paid=c.execute("SELECT * FROM shop_order_settlements WHERE order_id=? AND kind='receipt'",(oid,)).fetchone()
        method={'cash':'cash','terminal':'terminal','transfer':'online_prepaid'}.get(paid['method']) if paid else None
        if not paid or not policy.handover_allowed(status,method,bill['revision']+1,bill['revision']+1,bill['total_minor'],
                                                   paid['amount_minor'],'settled',True):
            abort(409,description='payment_evidence_required')
        code=data.get('code')
        if job['attempts']>=5:abort(409,description='handover_code_locked')
        valid=isinstance(code,str) and re.fullmatch(r'[0-9]{6}',code) and hmac.compare_digest(store.decrypt(job['proof']),code)
        if not valid:
            c.execute('UPDATE shop_delivery_tasks SET attempts=attempts+1 WHERE order_id=?',(oid,))
            return {'error':'handover_code_incorrect'},422
    c.execute('UPDATE shop_delivery_tasks SET status=?,revision=revision+1,updated_at=? WHERE order_id=?',
              (target,store.now(),oid))
    log(c,store,oid,target,actor)
    if target=='delivered':
        c.execute("UPDATE shop_delivery_tasks SET proof='' WHERE order_id=?",(oid,))
        c.execute('DELETE FROM shop_delivery_location WHERE order_id=?',(oid,))
        change=store.a.transition_order(c,order,'completed')
        if isinstance(change,tuple):abort(change[1],description='delivery_transition')
    elif target=='arrived':
        store.notice(c,order['guest_id'],oid,'customer','courier_arrived','Курьер прибыл','Покажите курьеру код из карточки заказа после получения.')
    return {'status':target,'revision':job['revision']+1},200


def jobs(c,store,staff_id):
    rows=c.execute("""SELECT j.order_id,j.status,j.revision,d.ciphertext,o.total_rub,o.status AS order_status FROM shop_delivery_tasks j
       JOIN orders o ON o.id=j.order_id JOIN shop_order_details d ON d.order_id=j.order_id
       WHERE j.staff_id=? AND j.status IN ('assigned','accepted','en_route','arrived') ORDER BY j.updated_at DESC LIMIT 50""",(staff_id,))
    result=[]
    for row in rows:
        item=dict(row);personal=store.decrypt(item.pop('ciphertext'))
        item['address']=personal.get('address','')
        if item['status'] in ('en_route','arrived'):item['phone']=personal.get('phone','')
        location=c.execute('SELECT seq FROM shop_delivery_location WHERE order_id=?',(item['order_id'],)).fetchone()
        item['location_seq']=location[0] if location else 0
        result.append(item)
    return result


def register(store,route):
    a=store.a

    def desk():
        staff=a.staff_access.current_principal()
        with store.db() as c:
            records=jobs(c,store,staff['id'])
        return Response(render_template('courier.html',jobs=records,csrf=session.get('admin_csrf')),headers={'Cache-Control':'private, no-store'})

    def tasks():
        staff=a.staff_access.current_principal()
        with store.db() as c:return jsonify(tasks=jobs(c,store,staff['id']))
    route('/courier','courier_page',desk,permission='delivery.own')
    route('/api/staff/courier/tasks','courier_task_list',tasks,permission='delivery.own')

    def courier_action(oid,action):
        if action!='location' and action not in MOVES:abort(404)
        staff=a.staff_access.current_principal()
        data=request.get_json()
        with store.db() as c:
            old=current(c,oid)
            if not old or old['staff_id']!=staff['id']:abort(404)
            actor=a.staff_access.actor()
            receipt,replay=request_receipt(c,actor,f'delivery:{oid}:{action}',data)
            if replay:return jsonify(replay[0]),replay[1]
            result,status=apply(c,store,old,action,data,actor)
            save_receipt(c,actor,f'delivery:{oid}:{action}',receipt,result,status,store.now())
        return jsonify(result),status
    route('/api/staff/courier/tasks/<oid>/<action>','courier_task_move',courier_action,('POST',),permission='delivery.own')

    def dispatch_page():
        with store.db() as c:
            people=[dict(x) for x in c.execute("SELECT id,username FROM staff_accounts WHERE active=1 AND role='courier' ORDER BY username")]
            orders=[dict(x) for x in c.execute("""SELECT o.id,o.status,d.staff_id,d.status AS delivery_status FROM orders o
              JOIN shop_order_invoices i ON i.order_id=o.id LEFT JOIN shop_delivery_tasks d ON d.order_id=o.id
              WHERE o.delivery_mode='delivery' AND o.status IN ('confirmed','paid','preparing','ready','out_for_delivery')
              ORDER BY o.created_at DESC LIMIT 100""")]
        return Response(render_template('dispatch.html',people=people,orders=orders,csrf=session.get('admin_csrf')),headers={'Cache-Control':'private, no-store'})

    def dispatch_assign(oid):
        with store.db() as c:return jsonify(assign(c,store,oid,request.get_json().get('staff_id')))
    route('/admin/dispatch','dispatch_page',dispatch_page,permission='orders.write')
    route('/api/admin/delivery/<oid>/assign','dispatch_assignment',dispatch_assign,('POST',),permission='orders.write')
