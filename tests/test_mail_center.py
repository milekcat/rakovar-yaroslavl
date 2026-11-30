"""Role, UID and payment-independent acceptance of ERP mail. External delivery is mocked."""
import base64
from contextlib import contextmanager
from email.message import EmailMessage
import smtplib

import pytest

from test_app import app_module, client, admin_login
from test_shop import shop

import mail_center
import mail_imap
import mail_transport


@pytest.fixture
def mail(shop,monkeypatch):
    c,a,h,g=shop
    for key,value in {
        'RAKOVAR_MAIL_ENABLED':'1','RAKOVAR_MAIL_HOST':'localhost','RAKOVAR_MAIL_IMAP_HOST':'localhost',
        'RAKOVAR_MAIL_USERNAME':'service@rakovar.test','RAKOVAR_MAIL_SENDER':'service@rakovar.test',
        'RAKOVAR_MAIL_PASSWORD':'fixture-mail-only','RAKOVAR_MAIL_ALLOW_SEND':'1',
        'RAKOVAR_MAIL_ALLOW_TEST_SEND':'1',
    }.items():
        monkeypatch.setenv(key,value)
    return c,a,{'X-CSRF-Token':admin_login(c)}


def outbound(c,h,draft, **kwargs):
    return c.post('/api/admin/mail/office/drafts',headers=h,json={**draft,**kwargs})


def transmit(c,h,row):
    return c.post('/api/admin/mail/office/drafts/'+row['id']+'/send',headers=h,json={'revision':row['revision'],'confirmed':True})


def make_message():
    m=EmailMessage()
    m['From']='Sender <source@rakovar.test>'
    m['To']='service@rakovar.test'
    m['Subject']='Входящий заказ'
    m['Reply-To']='replies@rakovar.test'
    m.set_content('<div>Добрый день</div><script>wrong()</script><img src="https://not-requested.invalid">',subtype='html')
    m.add_attachment(b'safe-fixture',maintype='application',subtype='octet-stream',filename='prices.txt')
    return m


class IMAPFixture:
    capabilities=(b'IMAP4rev1',b'MOVE')
    def __init__(self):
        self.message=make_message()
        self.transcript=[]
    def select(self,folder,readonly=True):
        self.transcript.append(('select',folder,readonly));return 'OK',[b'1']
    def response(self,key):
        return 'UIDVALIDITY',[b'101']
    def list(self):
        return 'OK',[b'(\\Archive) "/" "Older messages"',b'(\\Sent) "/" Sent',b'(\\Trash) "/" Trash']
    def fetch(self,*args):
        return 'OK',[(b'1 (UID 9 FLAGS () BODY[HEADER.FIELDS] {180}',self.message.as_bytes()),b')']
    def uid(self,cmd,*args):
        self.transcript.append((cmd,*args))
        if cmd=='FETCH' and 'SIZE' in args[1]:return 'OK',[b'1 (UID 9 RFC822.SIZE 570)']
        if cmd=='FETCH':return 'OK',[(b'1 (UID 9 BODY[] {570}',self.message.as_bytes()),b')']
        return 'OK',[b'']
    def append(self,*args):
        self.transcript.append(('APPEND',*args));return 'OK',[b'']


def fake_imap(monkeypatch):
    conn=IMAPFixture()
    @contextmanager
    def session(box):
        yield conn
    monkeypatch.setattr(mail_imap,'session',session)
    return conn


def test_inbox_attachment_safe_role_and_uidvalidity(mail,monkeypatch):
    c,a,h=mail
    conn=fake_imap(monkeypatch)
    anonymous=a.app.test_client()
    assert anonymous.get('/api/admin/mail/office/list').status_code==401
    assert c.get('/admin/mail').status_code==200
    assert 'fixture-mail-only' not in c.get('/admin/mail').text
    list_url='/api/admin/mail/office/list?unread=1&q=заказ'
    result=c.get(list_url)
    assert result.status_code==200,result.text
    assert result.json['validity']==101 and result.json['messages'][0]['uid']==9
    url='/api/admin/mail/office/message/9?validity=101'
    body=c.get(url).json
    assert 'Добрый день' in body['text'] and 'wrong()' not in body['text'] and 'not-requested' not in body['text']
    assert body['reply_to']=='replies@rakovar.test' and len(body['attachments'])==1
    file=c.get(url+'&file=0')
    assert file.data==b'safe-fixture' and file.headers['Content-Disposition'].startswith('attachment')
    assert c.get(url.replace('101','102')).status_code==409
    update='/api/admin/mail/office/message/9/update'
    payload={'validity':101,'folder':'inbox','action':'archive'}
    assert c.post(update,json=payload).status_code==400
    assert c.post(update,headers=h,json=payload).status_code==200
    assert ('MOVE','9','"Older messages"') in conn.transcript
    assert c.get('/api/admin/mail/private/list').status_code==404


def test_encrypted_draft_sent_only_once_and_keeps_sent_copy(mail,monkeypatch):
    c,a,h=mail
    conn=fake_imap(monkeypatch)
    sent=[]
    monkeypatch.setattr(mail_transport,'submit',lambda cfg,msg:sent.append(msg) or {})
    payload={'to':'buyer@rakovar.test','subject':'Доставка','text':'Закрытый текст заказа',
             'files':[{'name':'invoice.txt','base64':base64.b64encode(b'invoice').decode()}]}
    first=outbound(c,h,payload)
    assert first.status_code==200,first.text
    row=first.json
    with a.connect_db() as db:
        content=db.execute('SELECT ciphertext FROM erp_mail_drafts WHERE id=?',(row['id'],)).fetchone()[0]
        assert 'buyer@rakovar.test' not in content and 'Закрытый текст' not in content
    assert transmit(c,h,row).json=={'state':'accepted','copy_status':'saved'}
    assert transmit(c,h,row).json=={'state':'accepted','copy_status':'saved'}
    assert outbound(c,h,payload,**row).status_code==409
    assert len(sent)==1 and any(x[0]=='APPEND' for x in conn.transcript)
    assert len(list(sent[0].iter_attachments()))==1
    assert c.get('/api/admin/mail/office/drafts/'+row['id']).json['message_id']==str(sent[0]['Message-ID'])


def test_uncertain_submission_cannot_retry_and_no_self_approval(mail,monkeypatch):
    c,a,h=mail
    attempts=[]
    def timeout(cfg,msg):
        attempts.append(msg['Message-ID'])
        raise smtplib.SMTPServerDisconnected('fixture')
    monkeypatch.setattr(mail_transport,'submit',timeout)
    first=outbound(c,h,{'to':'recipient@rakovar.test','subject':'Вопрос','text':'Письмо'}).json
    assert c.post('/api/admin/mail/office/drafts/'+first['id']+'/send',headers=h,json={'revision':1}).status_code==400
    assert transmit(c,h,first).json['state']=='uncertain'
    assert transmit(c,h,first).json['state']=='uncertain'
    assert len(attempts)==1
    monkeypatch.delenv('RAKOVAR_MAIL_ALLOW_SEND')
    second=outbound(c,h,{'to':'recipient@rakovar.test','subject':'Заказ','text':'Детали'}).json
    assert transmit(c,h,second).status_code==409
    assert len(attempts)==1
