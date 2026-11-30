(() => {
  const csrf=document.querySelector('meta[name=csrf-token]').content,status=document.getElementById('clubStatus');
  const names={purchase_required:'Пока не хватает завершённых оплаченных покупок.',campaign_exhausted:'Запас уже зарезервирован.',insufficient_pearls:'Не хватает жемчужин.',live_campaign_locked:'Программа выдачи ждёт утверждения.',duplicate_codes:'Есть повторяющиеся коды.',invalid_campaign_budget_or_schedule:'Проверьте сроки и два бюджета.',test_codes_required:'Используйте коды, начинающиеся с TEST-.',campaign_closed:'Период выдачи закончился.'};
  const show=text=>{status.textContent=text;status.classList.add('visible');};
  async function run(button,url,payload){
    const body=JSON.stringify(payload);
    const key=button.lastBody===body?button.requestKey:Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,'0')).join('');
    button.disabled=true;button.lastBody=body;button.requestKey=key;
    try{
      const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf,'Idempotency-Key':key},body});
      const result=await r.json();
      if(!r.ok){show(names[result.error]||'Действие не выполнено. Проверьте условия.');return;}
      if(result.code){button.parentElement.querySelector('output').textContent=' '+result.code;return;}
      location.reload();
    }catch{show('Связь прервалась. Повторите отправку.');}
    finally{button.disabled=false;}
  }
  document.querySelectorAll('[data-club]').forEach(b=>b.onclick=()=>{
    const command=b.dataset.club,id=b.dataset.id;
    if(command==='close'&&!confirm('Остановить приём новых резервов?'))return;
    run(b,command==='close'?'/api/admin/club/campaigns/'+id+'/close':'/api/club/'+command,{id});
  });
  const form=document.getElementById('campaignForm');
  if(form)form.onsubmit=e=>{
    e.preventDefault();const d=Object.fromEntries(new FormData(form));
    form.querySelectorAll('input[type=number]').forEach(input=>{d[input.name]=Number(input.value);});
    for(const k of ['starts_at','ends_at'])d[k]=new Date(d[k]).toISOString();
    d.codes=d.codes.split(/\r?\n/).map(v=>v.trim()).filter(Boolean);
    run(form.querySelector('button'),'/api/admin/club/campaigns',d);
  };
})();
