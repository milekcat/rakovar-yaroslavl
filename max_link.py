"""Signed MAX launches and explicitly approved web-account linking."""
import hashlib
import secrets
import time

from urllib.parse import parse_qs

from flask import abort, jsonify, request, session

TTL = 3600


def consume(c,raw):
    digest=hashlib.sha256(parse_qs(raw)['hash'][0].casefold().encode()).hexdigest()
    now=int(time.time())
    nonce=session.setdefault('max_browser',secrets.token_hex(24))
    c.execute('DELETE FROM shop_max_launch WHERE expires_at<=?',(now,))
    c.execute('INSERT INTO shop_max_launch(digest,nonce,expires_at) VALUES(?,?,?) ON CONFLICT DO NOTHING',(digest,nonce,now+TTL))
    row=c.execute('SELECT nonce FROM shop_max_launch WHERE digest=?',(digest,)).fetchone()
    if row[0]!=nonce:abort(409,description='max_launch_already_used')


def launch(store):
    a=store.a
    a.require_csrf()
    data=a.json_body()
    raw=data.get('init_data')
    if not isinstance(raw,str) or len(raw)>16384:abort(400,description='invalid_init_data')
    verified=a.validate_max_init_data(raw)
    subject=str(verified['user_id'])
    web_guest=None
    if session.get('customer_token'):
        existing,authenticated=store.identity()
        if authenticated:web_guest=existing
    with store.db() as c:
        consume(c,raw)
        row=c.execute('SELECT guest_id FROM shop_max_link WHERE subject=?',(subject,)).fetchone()
        guest=row[0] if row else 'max_'+subject
        if web_guest and guest!=web_guest:
            # Existing staff and customer cookies cannot be swapped by a host launch.
            return jsonify(status='link_required',guest_id=web_guest,csrf_token=a.csrf_token(),user=None)
        profile=c.execute('SELECT blocked FROM shop_profiles WHERE guest_id=?',(guest,)).fetchone()
        if profile and profile[0]:abort(403,description='customer_blocked')
    session.permanent=True
    session['max_guest_id']=guest
    session['max_user_id']=subject
    session['max_auth_date']=verified['auth_date']
    if not web_guest:session['guest_id']=guest
    return jsonify(status='authenticated',guest_id=guest,user={'id':verified['user_id'],'first_name':verified['user'].get('first_name','')},
                   start_param=verified.get('start_param',''),csrf_token=a.csrf_token())


def register(store,route):
    a=store.a
    route('/api/store/auth/token','customer_identity_token',lambda:jsonify(csrf_token=a.csrf_token()))

    def link():
        if not session.get('customer_token'):abort(401,description='web_login_required')
        guest,authenticated=store.identity()
        if not authenticated or not session.get('customer_token'):abort(401,description='web_login_required')
        data=request.get_json()
        raw=data.get('init_data')
        if not isinstance(raw,str) or data.get('confirm') is not True or len(raw)>16384:abort(400,description='link_confirmation_required')
        verified=a.validate_max_init_data(raw);subject=str(verified['user_id']);legacy='max_'+subject
        with store.db() as c:
            consume(c,raw)
            existing=c.execute('SELECT subject,guest_id FROM shop_max_link WHERE subject=? OR guest_id=?',(subject,guest)).fetchone()
            if existing:
                if existing['subject']!=subject or existing['guest_id']!=guest:abort(409,description='max_identity_link_conflict')
            else:
                if legacy!=guest:
                    for table,column in (('orders','guest_id'),('spins','guest_id'),('shop_bonus_ledger','guest_id'),('shop_accounts','guest_id'),('marina_games','guest_id')):
                        if c.execute(f'SELECT 1 FROM {table} WHERE {column}=? LIMIT 1',(legacy,)).fetchone():
                            abort(409,description='max_legacy_profile_requires_review')
                c.execute('INSERT INTO shop_max_link(subject,guest_id,linked_at) VALUES(?,?,?)',(subject,guest,store.now()))
                a.event(c,'customer_max_linked',guest)
        session['max_guest_id']=guest
        session['max_user_id']=subject
        session['max_auth_date']=verified['auth_date']
        return jsonify(status='linked')
    route('/api/store/auth/link-max','customer_link_max',link,('POST',))
