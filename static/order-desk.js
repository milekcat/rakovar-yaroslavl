(() => {
  const status=document.getElementById('operationStatus');
  const csrf=document.querySelector('meta[name=csrf-token]').content;
  const notify=text=>{status.textContent=text;status.classList.toggle('visible',!!text);};
  const problems={
    stale_revision:'Расчёт изменился. Обновите страницу.',
    insufficient_stock:'Остатка не хватает для указанного веса.',
    payment_evidence_required:'Подтвердите получение средств и укажите документ.',
    amount_mismatch:'Сумма отличается от согласованной.',
    payment_not_open:'Этот счёт сейчас закрыт для оплаты.',
    payment_method_mismatch:'Выбранный способ отличается от способа в заказе.',
    settlement_already_recorded:'Эта операция уже записана. Обновите страницу.',
    invalid_receipt:'Выберите фотографию JPG, PNG или PDF до 1,5 МБ.',
    gift_balance_insufficient:'Подарочного баланса не хватает. Проверьте доступную сумму.',
    gift_invalid_amount:'Укажите сумму в пределах счёта и подарочного баланса.',
    gift_payment_not_open:'Эта оплата больше недоступна. Обновите карточку заказа.',
    refund_not_open:'Для этой оплаты возврат сейчас недоступен.'
  };
  function readFile(file){
    return new Promise((resolve,reject)=>{
      const reader=new FileReader();
      reader.onload=()=>resolve(String(reader.result).split(',')[1]);
      reader.onerror=()=>reject(new Error('Не удалось прочитать документ.'));
      reader.readAsDataURL(file);
    });
  }
  async function payload(form){
    const data=Object.fromEntries(new FormData(form));
    if(form.dataset.revision!==undefined)data.revision=Number(form.dataset.revision);
    if(form.dataset.amount!==undefined){
      data.amount_minor=Number(form.dataset.amount);data.confirmed=data.confirmed==='on';
    }
    if(form.dataset.action==='gift')data.confirmed=data.confirmed==='on';
    if(form.dataset.action==='revise'){
      data.quantities_milli={};
      for(const weight of form.querySelectorAll('[data-weight]')){
        data.quantities_milli[weight.name]=Number(weight.value);delete data[weight.name];
      }
    }
    if(form.dataset.action==='file'){
      const file=data.upload;
      if(!file?.size||file.size>1500000)throw new Error(problems.invalid_receipt);
      return {mime:file.type,base64:await readFile(file)};
    }
    return data;
  }
  for(const button of document.querySelectorAll('[data-online]'))button.onclick=async()=>{
    button.disabled=true;
    try{
      const r=await fetch(document.body.dataset.desk+'/online/'+button.dataset.online,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:'{}'});
      const out=await r.json();
      if(!r.ok){notify('Статус пока не подтверждён. Повторите проверку.');return;}
      if(out.url){location.assign(out.url);return;}
      if(out.status==='succeeded')location.reload();
      else notify(out.status==='canceled'?'Проверочная оплата отменена.':'Платёж ещё проверяется.');
    }catch{notify('Не удалось проверить оплату.');}
    finally{button.disabled=false;}
  };
  for(const form of document.querySelectorAll('[data-action]')){
    let last='',key='';
    async function run(preview=false){
      const buttons=Array.from(form.querySelectorAll('button'));buttons.forEach(b=>b.disabled=true);notify('Сохраняем…');
      try{
        const body=JSON.stringify(await payload(form));
        const action=preview?'weight-preview':form.dataset.action;
        if(body!==last||!key){last=body;key=Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,'0')).join('');}
        const r=await fetch(document.body.dataset.desk+'/'+action,{method:'POST',
          headers:{'Content-Type':'application/json','X-CSRF-Token':csrf,'Idempotency-Key':key},body});
        const result=await r.json();
        if(!r.ok){notify(problems[result.error]||'Действие недоступно. Проверьте данные.');return;}
        if(preview){notify('Расчёт составит '+new Intl.NumberFormat('ru-RU',{style:'currency',currency:'RUB'}).format(result.total_minor/100)+'.');return;}
        location.reload();
      }catch(e){notify(e.message||'Связь прервалась. Повторите отправку.');}
      finally{buttons.forEach(b=>b.disabled=false);}
    }
    form.onsubmit=e=>{e.preventDefault();run();};
    const preview=form.querySelector('[data-preview]');
    if(preview)preview.onclick=()=>{if(form.reportValidity())run(true);};
  }
})();
