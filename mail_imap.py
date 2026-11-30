"""Narrow IMAP adapter, with TLS, UID validity and plain-text display."""
import email
import email.policy
import imaplib
import re
import ssl
from contextlib import contextmanager
from email.header import decode_header, make_header
from html.parser import HTMLParser

MAX_BYTES = 8_000_000
FOLDERS = {'inbox':('INBOX','INBOX'), 'sent':('Sent','Sent'), 'archive':('Archive','Archive'),
           'trash':('Trash','Trash'), 'drafts':('Drafts','Drafts')}


class MailError(ValueError):
    pass


def checked(status, data):
    if status!='OK':raise MailError('mail_command_rejected')
    return data


def quoted(name):
    return '"'+name.replace('\\','\\\\').replace('"','\\"')+'"'


@contextmanager
def session(config):
    conn=None
    try:
        conn=imaplib.IMAP4_SSL(config.imap_host,config.imap_port,ssl_context=ssl.create_default_context(),timeout=7)
        checked(*conn.login(config.username,config.password))
        yield conn
    except (imaplib.IMAP4.error, OSError, TimeoutError):
        raise MailError('imap_unavailable') from None
    finally:
        if conn:
            try:conn.logout()
            except (imaplib.IMAP4.error,OSError,TimeoutError):pass


def mailbox(conn,key):
    if key not in FOLDERS:raise MailError('mail_invalid_folder')
    if key=='inbox':return 'INBOX'
    flag,fallback=FOLDERS[key]
    lines=checked(*conn.list()) or []
    for line in lines:
        if not isinstance(line,bytes):continue
        m=re.fullmatch(rb'\(([^)]*)\) (?:"(?:[^"\\]|\\.)*"|NIL) (.*)',line)
        if not m or (b'\\'+flag.casefold().encode()) not in m[1].lower().split():continue
        name=m[2].decode('ascii','strict')
        if name.startswith('"') and name.endswith('"'):name=re.sub(r'\\(.)',r'\1',name[1:-1])
        if len(name)>150 or any(ch in name for ch in '\r\n\x00'):continue
        return name
    return fallback


def selected(conn,key,readonly=True):
    folder=mailbox(conn,key)
    count=checked(*conn.select(quoted(folder),readonly=readonly))[0]
    response=conn.response('UIDVALIDITY')[1]
    value=(response or [None])[0]
    if not isinstance(value,bytes) or not value.isdigit():raise MailError('mail_folder_identity_unavailable')
    return int(count or b'0'),int(value)


def identifiers(meta):
    uid=re.search(rb'\bUID (\d+)',meta)
    flags=re.search(rb'\bFLAGS \(([^)]*)\)',meta)
    return (int(uid[1]) if uid else None,flags[1].lower().split() if flags else [])


def header(value):
    if not value:return ''
    try:return str(make_header(decode_header(str(value))))[:512]
    except (LookupError,UnicodeError,ValueError):return str(value)[:512]


def metadata(msg):
    return {k.lower().replace('-','_'):header(msg.get(k)) for k in ('From','To','Reply-To','Subject','Date','Message-ID')}


def list_messages(conn, folder, query='', unread=False, before=None):
    count,validity=selected(conn,folder)
    if not count:return {'validity':validity,'messages':[],'has_more':False}
    heads=[]
    end=count
    for _ in range(5):
        start=max(1,end-39)
        data=checked(*conn.fetch(f'{start}:{end}','(UID FLAGS BODY.PEEK[HEADER.FIELDS (FROM TO REPLY-TO SUBJECT DATE MESSAGE-ID)])'))
        if not data:break
        for row in data:
            if not isinstance(row,tuple) or len(row)!=2:continue
            uid,flags=identifiers(row[0])
            if uid is None or (before is not None and uid>=before):continue
            seen=b'\\seen' in flags
            if unread and seen:continue
            parsed=metadata(email.message_from_bytes(row[1],policy=email.policy.default))
            if query and query.casefold() not in ' '.join(parsed.values()).casefold():continue
            heads.append(dict(uid=uid,seen=seen,**parsed))
        if len(heads)>=40 or start==1:break
        end=start-1
    heads.sort(key=lambda x:x['uid'],reverse=True)
    return {'validity':validity,'messages':heads[:40],'history_window':200}


def message(conn,folder,uid,validity):
    _,current=selected(conn,folder)
    if current!=validity:raise MailError('mail_folder_changed')
    limits=checked(*conn.uid('FETCH',str(uid),'(UID RFC822.SIZE)'))
    found=re.search(rb'\bRFC822.SIZE (\d+)',next((x for x in limits if isinstance(x,bytes)),b''))
    if not found:raise MailError('mail_not_found')
    if int(found[1])>MAX_BYTES:raise MailError('mail_too_large')
    rows=checked(*conn.uid('FETCH',str(uid),'(UID BODY.PEEK[])'))
    for row in rows:
        if isinstance(row,tuple) and identifiers(row[0])[0]==uid and isinstance(row[1],bytes) and len(row[1])<=MAX_BYTES:
            return email.message_from_bytes(row[1],policy=email.policy.default)
    raise MailError('mail_not_found')


class PlainHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ignore=[]
        self.p=[]
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style','template','noscript','svg'):self.ignore.append(tag)
        elif tag in ('p','div','li','br','tr','blockquote') and not self.ignore:self.p.append('\n')
    def handle_endtag(self,tag):
        if self.ignore and tag==self.ignore[-1]:self.ignore.pop()
        elif tag in ('p','div','li','tr','blockquote') and not self.ignore:self.p.append('\n')
    def handle_data(self,data):
        if not self.ignore:self.p.append(data)


def part_text(part):
    raw=part.get_payload(decode=True)
    if not raw:return ''
    try:return raw.decode(part.get_content_charset() or 'utf-8','replace')
    except LookupError:return raw.decode('utf-8','replace')


def display(msg):
    body=msg.get_body(preferencelist=('plain','html'))
    text=part_text(body)[:180000] if body else ''
    if body and body.get_content_type()=='text/html':
        parser=PlainHTML()
        try:parser.feed(text);text=''.join(parser.p)
        except ValueError:text='Не удалось прочитать формат письма.'
    attachments=[]
    for i,part in enumerate(msg.iter_attachments()):
        raw=part.get_payload(decode=True)
        if isinstance(raw,bytes):
            attachments.append({'index':i,'name':filename(part.get_filename()),'size':len(raw)})
    return dict(**metadata(msg),text=text,attachments=attachments)


def filename(value):
    return re.sub(r'[\\/:<>|"*?\x00-\x1f\x7f]','_',str(value or 'attachment'))[:110]


def downloaded(msg,index):
    for i,part in enumerate(msg.iter_attachments()):
        if i==index:
            raw=part.get_payload(decode=True)
            if isinstance(raw,bytes):return raw,filename(part.get_filename())
    raise MailError('mail_not_found')


def update(conn,folder,uid,validity,action):
    _,current=selected(conn,folder,readonly=False)
    if current!=validity:raise MailError('mail_folder_changed')
    if action in ('read','unread'):
        return checked(*conn.uid('STORE',str(uid),'+FLAGS.SILENT' if action=='read' else '-FLAGS.SILENT',r'(\Seen)'))
    target={'archive':'archive','trash':'trash','restore':'inbox'}.get(action)
    if not target or target==folder:raise MailError('mail_invalid_action')
    if b'MOVE' not in conn.capabilities and 'MOVE' not in conn.capabilities:raise MailError('imap_move_unavailable')
    # imaplib accepts extension commands only once it knows their valid state.
    if 'MOVE' not in imaplib.Commands:imaplib.Commands['MOVE']=('SELECTED',)
    return checked(*conn.uid('MOVE',str(uid),quoted(mailbox(conn,target))))


def archive_sent(conn, message):
    checked(*conn.append(quoted(mailbox(conn,'sent')),r'(\Seen)',None,message.as_bytes()))
