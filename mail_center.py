"""Role-scoped ERP mailbox, encrypted drafts and deliberate SMTP submission."""
from dataclasses import dataclass,field
from email.utils import make_msgid
from io import BytesIO
import base64
import binascii
import json
import os
import re
import secrets
import time
from urllib.parse import urlsplit

from flask import Response, abort, jsonify, render_template, request, send_file, session

import mail_imap
import mail_transport

ID = re.compile(r'[a-z][a-z0-9_-]{1,30}')
HOST = re.compile(r'[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?')
ENV = re.compile(r'RAKOVAR_MAIL_[A-Z0-9_]{3,60}')
FOLDERS = {'inbox':'Входящие','sent':'Отправленные','drafts':'Черновики','archive':'Архив','trash':'Корзина'}
LOCAL_ROLES = frozenset(('owner','admin','customer_support','store_manager','order_manager','finance_analyst'))


@dataclass(frozen=True)
class Box:
    id: str
    label: str
    address: str
    username: str
    password: str = field(repr=False)
    roles: tuple
    imap_host: str
    imap_port: int
    smtp: mail_transport.MailConfig


def boxes():
    if os.environ.get('RAKOVAR_MAIL_ENABLED')!='1':return {}
    try:
        imap_host=os.environ['RAKOVAR_MAIL_IMAP_HOST'];smtp_host=os.environ['RAKOVAR_MAIL_HOST']
        imap_port=int(os.environ.get('RAKOVAR_MAIL_IMAP_PORT','993'))
        smtp_port=int(os.environ.get('RAKOVAR_MAIL_PORT','465'))
        if not HOST.fullmatch(imap_host) or not HOST.fullmatch(smtp_host) or not 1<=imap_port<=65535:raise ValueError()
        source=os.environ.get('RAKOVAR_MAIL_BOXES','')
        entries=json.loads(source) if source else [{
            'id':'office','label':'Рабочая почта','address':os.environ['RAKOVAR_MAIL_SENDER'],
            'username':os.environ['RAKOVAR_MAIL_USERNAME'],'password_env':'RAKOVAR_MAIL_PASSWORD','roles':['owner','admin']}]
        if not isinstance(entries,list) or not 1<=len(entries)<=20:raise ValueError()
        result={}
        for row in entries:
            key,label,addr=row['id'],row['label'],mail_transport._address(row['address'])
            secret_key=row['password_env']
            if not ID.fullmatch(key) or key in result or not isinstance(label,str) or not 1<=len(label.strip())<=80 or not ENV.fullmatch(secret_key):
                raise ValueError()
            roles=row.get('roles',['owner','admin'])
            if not isinstance(roles,list) or not roles or any(not isinstance(r,str) or r not in LOCAL_ROLES for r in roles):
                raise ValueError()
            username=row.get('username',addr)
            if not isinstance(username,str) or not 1<=len(username)<=254 or any(ch in username for ch in '\r\n\x00'):
                raise ValueError()
            secret=os.environ[secret_key]
            if not secret or any(ch in secret for ch in '\r\n\x00'):raise ValueError()
            cfg=mail_transport.MailConfig(smtp_host,username,secret,addr,smtp_port,os.environ.get('RAKOVAR_MAIL_TLS_MODE') or None)
            cfg.validate()
            result[key]=Box(key,label.strip(),addr,username,secret,tuple(roles),imap_host,imap_port,cfg)
        return result
    except (ValueError,TypeError,KeyError):
        raise mail_imap.MailError('mail_configuration_invalid') from None


def send_enabled(store):
    return (os.environ.get('RAKOVAR_MAIL_ALLOW_SEND')=='1' and
            (not store.a.DEMO_MODE or os.environ.get('RAKOVAR_MAIL_ALLOW_TEST_SEND')=='1'))


def allowed(store):
    principal=store.a.staff_access.current_principal()
    return {key:box for key,box in boxes().items() if principal and (principal['role']=='owner' or principal['role'] in box.roles)}


def number(value):
    if isinstance(value,str) and len(value)<=12 and value.isascii() and value.isdigit():value=int(value)
    if type(value) is not int or not 0<value<=4294967295:abort(400,description='mail_invalid_id')
    return value


def draft_payload(body):
    recipient,subject,content=body.get('to',''),body.get('subject',''),body.get('text','')
    if not isinstance(recipient,str) or len(recipient)>254 or not isinstance(subject,str) or len(subject)>180 or any(ch in subject for ch in '\r\n'):
        abort(400,description='mail_invalid_header')
    if recipient:
        try:recipient=mail_transport._address(recipient)
        except ValueError:abort(400,description='mail_invalid_address')
    if not isinstance(content,str) or len(content.encode('utf-8'))>125000:abort(400,description='mail_text_too_long')
    files=body.get('files',[])
    if not isinstance(files,list) or len(files)>5:abort(400,description='mail_attachment_limit')
    cleaned=[];size=0
    for item in files:
        if not isinstance(item,dict) or not isinstance(item.get('base64'),str) or not isinstance(item.get('name'),str):
            abort(400,description='mail_invalid_attachment')
        try:raw=base64.b64decode(item['base64'],validate=True)
        except (ValueError,binascii.Error):abort(400,description='mail_invalid_attachment')
        size+=len(raw)
        if not raw or size>1400000:abort(400,description='mail_attachment_limit')
        cleaned.append({'base64':item['base64'],'name':mail_imap.filename(item['name'])})
    return {'to':recipient,'subject':subject,'text':content,'files':cleaned}


def state(row):
    if row['state']=='sending' and row['started_epoch']<int(time.time())-600:return 'uncertain'
    return row['state']


def register(store,route):
    a=store.a
    def target(key):
        try:box=allowed(store).get(key)
        except mail_imap.MailError as err:abort(503,description=str(err))
        if not box:abort(404)
        return box

    def home():
        try:
            visible=allowed(store);error=''
        except mail_imap.MailError as exc:
            visible={};error=str(exc)
        management=None
        if store.principal_can('staff.manage'):
            try:
                url=urlsplit(os.environ.get('RAKOVAR_MAIL_ADMIN_URL',''))
                if url.scheme=='https' and url.hostname and not url.username and not url.password and not url.query:
                    management=url.geturl()
            except ValueError:pass
        return render_template('mail_center.html',boxes=visible,folders=FOLDERS,error=error,csrf=session.get('admin_csrf'),
                               writable=store.principal_can('mail.write'),management=management,send_enabled=send_enabled(store))
    route('/admin/mail','erp_mail_home',home,permission='mail.read')

    def inbox(key):
        box=target(key)
        if a.rate_limited('erp_mail_inbox',80):abort(429)
        folder=request.args.get('folder','inbox')
        query=request.args.get('q','')[:160]
        before=number(request.args['before']) if request.args.get('before') else None
        try:
            with mail_imap.session(box) as imap:
                return jsonify(mail_imap.list_messages(imap,folder,query,request.args.get('unread')=='1',before))
        except mail_imap.MailError as err:abort(503,description=str(err))
    route('/api/admin/mail/<key>/list','erp_mail_list',inbox,permission='mail.read')

    def read(key,uid):
        box=target(key);uid=number(uid);validity=number(request.args.get('validity'));folder=request.args.get('folder','inbox')
        part=request.args.get('file')
        try:
            with mail_imap.session(box) as imap:
                message=mail_imap.message(imap,folder,uid,validity)
            if part is None:return jsonify(mail_imap.display(message))
            if not part.isdigit() or len(part)>4:abort(400)
            raw,name=mail_imap.downloaded(message,int(part))
            return send_file(BytesIO(raw),mimetype='application/octet-stream',as_attachment=True,download_name=name,max_age=0)
        except mail_imap.MailError as err:abort(404 if str(err)=='mail_not_found' else 409 if str(err)=='mail_folder_changed' else 503,description=str(err))
    route('/api/admin/mail/<key>/message/<uid>','erp_mail_read',read,permission='mail.read')

    def flag(key,uid):
        box=target(key);uid=number(uid);d=request.get_json();validity=number(d.get('validity'))
        folder=d.get('folder');action=d.get('action')
        if not isinstance(folder,str) or not isinstance(action,str):abort(400)
        try:
            with mail_imap.session(box) as imap:mail_imap.update(imap,folder,uid,validity,action)
        except mail_imap.MailError as err:abort(409,description=str(err))
        return jsonify(ok=True)
    route('/api/admin/mail/<key>/message/<uid>/update','erp_mail_update',flag,('POST',),permission='mail.write')

    def drafts(key):
        target(key)
        with store.db() as c:
            rows=c.execute('SELECT id,revision,state,ciphertext,updated_at,started_epoch,copy_status FROM erp_mail_drafts WHERE mailbox=? ORDER BY updated_at DESC,id DESC LIMIT 80',(key,))
            return jsonify(items=[{'id':r['id'],'revision':r['revision'],'state':state(r),'subject':store.decrypt(r['ciphertext'])['subject'],
                                   'at':r['updated_at'],'copy_status':r['copy_status']} for r in rows])
    route('/api/admin/mail/<key>/drafts','erp_mail_drafts',drafts,permission='mail.read')

    def draft_read(key,di):
        target(key)
        with store.db() as c:
            r=c.execute('SELECT * FROM erp_mail_drafts WHERE mailbox=? AND id=?',(key,di)).fetchone()
            if not r:abort(404)
            out=store.decrypt(r['ciphertext'])
            return jsonify(id=di,state=state(r),revision=r['revision'],mail=out,message_id=r['message_id'],copy_status=r['copy_status'])
    route('/api/admin/mail/<key>/drafts/<di>','erp_mail_draft',draft_read,permission='mail.read')

    def draft_save(key):
        target(key)
        d=request.get_json();payload=draft_payload(d);di=d.get('id')
        actor=a.staff_access.actor()
        with store.db() as c:
            if di is None:
                di=secrets.token_hex(16)
                c.execute("""INSERT INTO erp_mail_drafts(id,mailbox,revision,state,ciphertext,created_by,updated_at)
                    VALUES(?,?,1,'draft',?,?,?)""",(di,key,store.encrypt(payload),actor,store.now()))
                revision=1
            else:
                if not isinstance(di,str) or type(d.get('revision')) is not int:abort(400)
                revision=d['revision']+1
                change=c.execute("""UPDATE erp_mail_drafts SET revision=?,ciphertext=?,updated_at=?
                    WHERE mailbox=? AND id=? AND revision=? AND state='draft'""",
                                  (revision,store.encrypt(payload),store.now(),key,di,d['revision']))
                if change.rowcount!=1:abort(409,description='mail_draft_changed')
            a.audit(c,'save','mail_draft',di,{'mailbox':key})
        return jsonify(id=di,revision=revision)
    route('/api/admin/mail/<key>/drafts','erp_mail_draft_save',draft_save,('POST',),permission='mail.write')

    def submit(key,di):
        box=target(key)
        if not send_enabled(store):abort(409,description='mail_send_disabled')
        if a.rate_limited('erp_mail_send',15):abort(429)
        d=request.get_json()
        if d.get('confirmed') is not True or type(d.get('revision')) is not int:abort(400,description='mail_confirmation_required')
        with store.db() as c:
            row=c.execute('SELECT * FROM erp_mail_drafts WHERE mailbox=? AND id=?',(key,di)).fetchone()
            if not row:abort(404)
            if row['state']!='draft':return jsonify(state=state(row),copy_status=row['copy_status'])
            if row['revision']!=d['revision']:abort(409,description='mail_draft_changed')
            payload=store.decrypt(row['ciphertext'])
            if not payload['to'] or not payload['subject'] or not (payload['text'].strip() or payload['files']):abort(400,description='mail_incomplete')
            message=mail_transport.build_message(box.smtp,payload['to'],payload['subject'],payload['text'])
            for f in payload['files']:
                message.add_attachment(base64.b64decode(f['base64']),maintype='application',subtype='octet-stream',filename=f['name'])
            ident=str(message['Message-ID'])
            changed=c.execute("""UPDATE erp_mail_drafts SET state='sending',message_id=?,started_epoch=?,updated_at=?
                WHERE id=? AND mailbox=? AND state='draft' AND revision=?""",(ident,int(time.time()),store.now(),di,key,d['revision']))
            if changed.rowcount!=1:abort(409,description='mail_draft_changed')
            a.audit(c,'submit','mail_draft',di,{'mailbox':key})
        stage,copy='uncertain',''
        try:
            if mail_transport.submit(box.smtp,message):raise ValueError('recipient_not_accepted')
        except (OSError,mail_transport.smtplib.SMTPException,ValueError,RuntimeError):
            pass
        else:
            stage='accepted'
            try:
                with mail_imap.session(box) as imap:mail_imap.archive_sent(imap,message)
                copy='saved'
            except mail_imap.MailError:copy='failed'
        with store.db() as c:
            c.execute("UPDATE erp_mail_drafts SET state=?,copy_status=?,updated_at=? WHERE id=? AND state='sending'",
                      (stage,copy,store.now(),di))
            a.audit(c,stage,'mail_draft',di,{'mailbox':key,'sent_copy':copy})
        return jsonify(state=stage,copy_status=copy)
    route('/api/admin/mail/<key>/drafts/<di>/send','erp_mail_send',submit,('POST',),permission='mail.write')
