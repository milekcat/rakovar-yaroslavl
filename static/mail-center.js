(() => {
  const el=id=>document.getElementById(id), box=el('mailbox');
  if(!box)return;
  const csrf=document.querySelector('meta[name=csrf-token]').content, write=document.body.dataset.write==='1';
  const folder=el('folder'), list=el('messageList'), draft=el('mailDraft'), reader=el('mailReader');
  let parent='',items=[],validity=null,selected=null,record=null,files=[],requestVersion=0;
  const states={draft:'Черновик',sending:'Передача',accepted:'SMTP принял письмо',uncertain:'Проверьте отправленные перед повтором'};
  const errors={imap_unavailable:'Не удалось подключиться к почтовому серверу.',mail_folder_changed:'Папка обновилась. Откройте письмо из нового списка.',
    mail_draft_changed:'Другой сотрудник изменил черновик.',mail_invalid_address:'Проверьте адрес получателя.',
    mail_attachment_limit:'Допустимо до пяти вложений общим объёмом до 1,4 МБ.',imap_move_unavailable:'Сервер не поддерживает перенос папок.',
    mail_incomplete:'Заполните поля «Кому», «Тема» и текст или вложение.',mail_send_disabled:'Отправка выключена в настройках сервера.',
    mail_too_large:'Письмо превышает лимит безопасного просмотра.'};
  function feedback(text){
    const out=el('mailFeedback');out.textContent=text;out.classList.toggle('visible',!!text);
  }
  async function api(path,body){
    const r=await fetch(parent+path,body?{method:'POST',headers:{'X-CSRF-Token':csrf,'Content-Type':'application/json'},body:JSON.stringify(body)}:{cache:'no-store'});
    const d=await r.json();
    if(!r.ok)throw new Error(errors[d.error]||'Операция недоступна. Проверьте подключение и права.');
    return d;
  }
  function button(label,action){
    const b=document.createElement('button');b.type='button';b.textContent=label;b.onclick=action;return b;
  }
  function pane(name){
    el('emptyMail').hidden=name!=='empty';reader.hidden=name!=='read';if(draft)draft.hidden=name!=='draft';
  }
  function card(item,local){
    const row=document.createElement('li'), b=button('',()=>local?edit(item.id):open(item.uid));
    b.className='mail-list-item'+(!local&&!item.seen?' is-unread':'');
    b.setAttribute('aria-current',String(selected===(local?item.id:item.uid)));
    const main=document.createElement('span'),sub=document.createElement('small');
    main.textContent=item.subject||'(Без темы)';sub.textContent=local?states[item.state]:item.from+' · '+item.date;
    b.append(main,sub);row.append(b);return row;
  }
  async function load(append=false){
    const version=++requestVersion, local=folder.value==='local';
    el('listState').textContent='Загружаем письма…';el('moreMail').hidden=true;
    const params=new URLSearchParams({folder:folder.value,q:el('searchText').value,unread:el('unread').checked?'1':'0'});
    if(append&&items.length)params.set('before',items[items.length-1].uid);
    try{
      const data=await api(local?'/drafts':'/list?'+params);
      if(version!==requestVersion)return;
      if(!local){
        if(append&&validity!==data.validity){items=[];load();return;}
        validity=data.validity;
      }
      const next=local?data.items:data.messages;
      items=append?items.concat(next):next;
      list.replaceChildren(...items.map(r=>card(r,local)));
      el('listState').textContent=items.length?'':'Писем пока нет.';
      el('moreMail').hidden=local||next.length<40;
    }catch(e){if(version===requestVersion){list.replaceChildren();el('listState').textContent=e.message;}}
  }
  function param(){return '/message/'+selected+'?'+new URLSearchParams({folder:folder.value,validity});}
  function showMail(data,local=false){
    pane('read');el('mailSubject').textContent=data.subject||'(Без темы)';
    const dl=el('mailEnvelope');dl.replaceChildren();
    for(const [name,value] of [['От',data.from],['Кому',data.to],['Дата',data.date],['Статус',data.state],['ID письма',data.message_id]])if(value){
      const k=document.createElement('dt'),v=document.createElement('dd');k.textContent=name;v.textContent=value;dl.append(k,v);
    }
    el('mailText').textContent=data.text;
    const attachments=el('mailAttachments');attachments.replaceChildren();
    for(const f of data.attachments||[]){
      const li=document.createElement('li'),a=document.createElement('a');a.className='mail-attach';a.textContent=f.name+' · '+Math.ceil(f.size/1024)+' КБ';
      a.href=parent+param()+'&file='+f.index;li.append(a);attachments.append(li);
    }
    const actions=el('mailActions');actions.replaceChildren();
    if(local||!write)return;
    actions.append(button('Ответить',()=>newDraft({to:address(data.reply_to||data.from),
      subject:(data.subject?.startsWith('Re:')?data.subject:'Re: '+data.subject).slice(0,180)})));
    for(const [cmd,label] of [['read','Прочитано'],['unread','Не прочитано'],['archive','В архив'],['trash','В корзину'],['restore','Во входящие']]){
      if(cmd==='archive'&&folder.value==='archive'||cmd==='trash'&&folder.value==='trash'||cmd==='restore'&&folder.value!=='trash')continue;
      actions.append(button(label,async()=>{
        try{await api('/message/'+selected+'/update',{validity,folder:folder.value,action:cmd});
          if(['archive','trash','restore'].includes(cmd)){pane('empty');selected=null;}await load();feedback('Готово.');
        }catch(e){feedback(e.message);}
      }));
    }
    if(matchMedia('(max-width:760px)').matches)reader.scrollIntoView({block:'start',behavior:'instant'});
  }
  const address=s=>((s||'').match(/<([^<>]+)>/)?.[1]||s||'').trim();
  async function open(uid){
    selected=uid;const version=requestVersion,link=param();
    try{const d=await api(link);if(selected===uid&&version===requestVersion)showMail(d);}
    catch(e){feedback(e.message);}
  }
  function newDraft(data={},existing=null){
    if(!draft)return;
    pane('draft');record=existing;files=[...(data.files||[])];
    for(const k of ['to','subject','text'])draft.elements[k].value=data[k]||'';
    draft.elements.files.value='';showFiles();draft.elements.to.focus();
  }
  function showFiles(){
    const ul=el('draftFiles');ul.replaceChildren();
    files.forEach((f,i)=>{const li=document.createElement('li');li.append(f.name,' ',button('Убрать',()=>{files.splice(i,1);showFiles();}));ul.append(li);});
  }
  async function edit(id){
    selected=id;const version=requestVersion;
    try{
      const d=await api('/drafts/'+id);if(version!==requestVersion||selected!==id)return;
      if(d.state==='draft'&&write)newDraft(d.mail,d);
      else showMail({...d.mail,state:states[d.state]+(d.copy_status==='failed'?' · копия в папку «Отправленные» не записалась':''),message_id:d.message_id},true);
    }catch(e){feedback(e.message);}
  }
  function file64(f){return new Promise((res,rej)=>{const r=new FileReader();r.onload=()=>res(String(r.result).split(',')[1]);r.onerror=rej;r.readAsDataURL(f);});}
  async function save(){
    const selectedFiles=Array.from(draft.elements.files.files);
    const size=files.reduce((n,f)=>n+Math.ceil(f.base64.length*.75),0)+selectedFiles.reduce((n,f)=>n+f.size,0);
    if(size>1400000||files.length+selectedFiles.length>5)throw Error(errors.mail_attachment_limit);
    const add=await Promise.all(selectedFiles.map(async f=>({name:f.name,base64:await file64(f)})));
    const body={id:record?.id,revision:record?.revision,to:draft.elements.to.value,subject:draft.elements.subject.value,
      text:draft.elements.text.value,files:[...files,...add]};
    record=await api('/drafts',body);files=body.files;draft.elements.files.value='';showFiles();return record;
  }
  if(draft){
    el('compose').onclick=()=>newDraft();
    draft.onsubmit=async e=>{
      e.preventDefault();const b=e.submitter;b.disabled=true;
      try{await save();feedback('Черновик сохранён.');if(folder.value==='local')await load();}
      catch(err){feedback(err.message);}
      finally{b.disabled=false;}
    };
    if(el('sendMail'))el('sendMail').onclick=async e=>{
      if(!draft.reportValidity()||!confirm('Передать письмо почтовому серверу?'))return;
      const b=e.currentTarget;b.disabled=true;box.disabled=true;
      try{
        const d=await save();const out=await api('/drafts/'+d.id+'/send',{revision:d.revision,confirmed:true});
        feedback((states[out.state]||out.state)+(out.copy_status==='failed'?'. Журнал сохраняет отправление.':'.'));
        folder.value='local';pane('empty');await load();await edit(d.id);
      }catch(err){feedback(err.message);}
      finally{b.disabled=false;box.disabled=false;}
    };
  }
  function resetBox(){parent='/api/admin/mail/'+encodeURIComponent(box.value);selected=null;record=null;items=[];pane('empty');load();}
  box.onchange=resetBox;folder.onchange=()=>{selected=null;pane('empty');load();};
  el('mailSearch').onsubmit=e=>{e.preventDefault();load();};el('unread').onchange=()=>load();
  el('refreshMail').onclick=()=>load();el('moreMail').onclick=()=>load(true);resetBox();
})();
