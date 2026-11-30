(() => {
  const csrf=document.querySelector('meta[name=csrf-token]').content,status=document.getElementById('courierStatus');
  const explain={delivery_changed:'Доставка изменилась. Обновите страницу.',order_not_ready:'Кухня ещё не отметила заказ готовым.',payment_evidence_required:'Ожидается подтверждение оплаты по заказу.',handover_code_incorrect:'Код не совпал. Сверьте его с покупателем.',handover_code_locked:'Предел попыток достигнут. Свяжитесь с диспетчером.',courier_unavailable:'Курьер недоступен.',order_not_assignable:'Этот заказ сейчас нельзя назначить.'};
  const show=text=>{status.textContent=text;status.classList.add('visible');};
  const key=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('');
  async function api(button,url,payload){
    const body=JSON.stringify(payload);
    if(body!==button.pendingBody||!button.key){button.pendingBody=body;button.key=key();}
    button.disabled=true;
    try{
      const res=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf,'Idempotency-Key':button.key},body});
      const data=await res.json();
      if(!res.ok){show(explain[data.error]||'Операция недоступна. Проверьте данные.');if(res.status<500)button.key='';return;}
      if(data.seq){button.dataset.seq=data.seq;show('Позиция обновлена.');return;}
      location.reload();
    }catch{show('Связь прервалась. Повторите действие.');}
    finally{button.disabled=false;}
  }
  for(const form of document.querySelectorAll('form[data-url]'))form.onsubmit=e=>{
    e.preventDefault();const data=Object.fromEntries(new FormData(form));
    if(form.dataset.revision)data.revision=Number(form.dataset.revision);
    api(form.querySelector('button'),form.dataset.url,data);
  };
  for(const button of document.querySelectorAll('[data-location]'))button.onclick=()=>{
    if(!navigator.geolocation){show('Браузер не предоставил геолокацию.');return;}
    navigator.geolocation.getCurrentPosition(pos=>api(button,button.dataset.location,{
      consent:true,revision:Number(button.dataset.revision),seq:Number(button.dataset.seq)+1,latitude:pos.coords.latitude,
      longitude:pos.coords.longitude,accuracy_m:pos.coords.accuracy,captured_at:pos.timestamp/1000,
    }),()=>show('Позиция недоступна. Проверьте разрешение геолокации.'),{maximumAge:0,timeout:8000});
  };
})();
