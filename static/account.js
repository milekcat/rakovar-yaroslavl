(() => {
  const $=s=>document.querySelector(s),esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),money=n=>new Intl.NumberFormat('ru-RU').format(n)+' ₽';
  let state,products=[];
  const errors={invalid_credentials:'Проверьте email и пароль.',account_exists:'Учётная запись уже существует. Используйте вход.',invalid_registration:'Укажите email и пароль от 12 символов.',customer_blocked:'Обратитесь в поддержку магазина.',csrf_failed:'Сессия обновилась. Перезагрузите страницу.'};
  const feedback=text=>$('#customerFeedback').textContent=text;
  async function api(path,options={}){const res=await fetch(path,{credentials:'same-origin',...options,headers:{...(options.body?{'Content-Type':'application/json'}:{}),...(options.method?{'X-CSRF-Token':state?.csrf_token||''}:{}),...options.headers}});const d=await res.json();if(!res.ok)throw new Error(errors[d.error]||d.message||d.error||'Не удалось выполнить действие.');return d;}
  function cart(items){
    let values={};try{const raw=JSON.parse(localStorage.getItem('rakovar_demo_cart')||'{}');if(raw&&typeof raw==='object'&&!Array.isArray(raw))values=Object.assign(Object.create(null),raw);}catch{}
    let added=0,adjusted=0;
    for(const item of items.filter(x=>!x.gift)){
      const p=products.find(p=>p.id===item.id),quantity=Number(item.quantity);
      if(!p||!Number.isFinite(quantity)||quantity<=0){adjusted++;continue;}
      const stock=Number(p.available_quantity??p.stock),step=Number(p.quantity_step||1);
      if(!Number.isFinite(stock)||stock<=0||!Number.isFinite(step)||step<=0){adjusted++;continue;}
      const previous=Number(values[p.id]);const base=Number.isFinite(previous)&&previous>0?previous:0;
      const next=Math.round(Math.floor((Math.min(stock,base+quantity)+1e-9)/step)*step*1000)/1000;
      if(next<=base){adjusted++;continue;}values[p.id]=next;added++;if(next+1e-9<base+quantity)adjusted++;
    }
    if(!added){feedback('Доступных товаров для добавления нет. Проверьте актуальное меню.');return;}
    if(adjusted&&!window.confirm('Некоторые позиции недоступны или их количество изменилось. Добавить доступные товары по актуальным ценам?'))return;
    try{localStorage.setItem('rakovar_demo_cart',JSON.stringify(values));}catch{feedback('Не удалось сохранить корзину. Проверьте настройки браузера.');return;}
    location.href='/?cart=open#catalog';
  }
  function savedSets(){try{const sets=JSON.parse(localStorage.getItem('rakovar_saved_sets')||'[]');return Array.isArray(sets)?sets.slice(0,10).filter(s=>s&&typeof s.id==='string'&&Array.isArray(s.items)).map(s=>({...s,items:s.items.filter(i=>i&&typeof i.id==='string'&&Number.isFinite(i.quantity)&&i.quantity>0)})):[];}catch{return [];}}
  function renderSets(){const sets=savedSets();$('#customerSavedSets').innerHTML=sets.length?sets.map(s=>{const items=s.items.filter(i=>products.some(p=>p.id===i.id));return `<article class="customer-notice"><h3>${esc(s.title||'Мой набор')}</h3><p>${items.map(i=>`${esc(products.find(p=>p.id===i.id).title)} × ${i.quantity}`).join(' · ')}</p><p>${items.length<s.items.length?'Некоторые блюда больше недоступны. Состав и стоимость обновятся в корзине.':'Стоимость пересчитается по действующему меню.'}</p><button class="btn btn-primary" data-set-buy="${esc(s.id)}" ${items.length?'':'disabled'}>Добавить набор в корзину</button> <button class="text-button" data-set-remove="${esc(s.id)}">Удалить набор</button></article>`;}).join(''):'<p class="customer-empty">Сохраните свой состав в конструкторе сетов — он появится здесь.</p>';$('#customerSavedSets').querySelectorAll('[data-set-buy]').forEach(b=>b.onclick=()=>cart(sets.find(s=>s.id===b.dataset.setBuy).items));$('#customerSavedSets').querySelectorAll('[data-set-remove]').forEach(b=>b.onclick=()=>{try{localStorage.setItem('rakovar_saved_sets',JSON.stringify(sets.filter(s=>s.id!==b.dataset.setRemove)));renderSets();}catch{feedback('Браузер не разрешил изменить сохранённые наборы.');}});}
  function render(){
    $('#accountBonus').textContent=state.balance;$('#accountPearls').textContent=state.club.balance;$('#accountTickets').textContent=state.tickets;$('#accountOrderCount').textContent=state.orders.length;$('#accountIdentity').textContent=state.authenticated?'Вы вошли в свой кабинет':'Кабинет текущего устройства';
    $('#customerAccessForms').hidden=state.authenticated;$('#linkMax').hidden=!(state.authenticated&&window.WebApp?.initData);$('#customerLogout').hidden=!state.authenticated;
    $('#customerOrders').innerHTML=state.orders.length?state.orders.map(o=>`<article class="customer-order"><div class="order-card-heading"><div><small>${esc(new Date(o.created_at).toLocaleString('ru-RU'))}</small><h3>${esc(o.id)}</h3></div><span class="order-status status-${esc(o.status)}">${esc(o.status_label)}</span></div><div class="order-journey">${['received','confirmed','preparing','ready','completed'].map(s=>`<span class="${o.history.some(h=>h.new_status===s)||o.status===s?'done':''}">${({received:'Получен',confirmed:'Подтверждён',preparing:'Готовится',ready:'Готов',completed:'Завершён'})[s]}</span>`).join('')}</div><div class="customer-order-lines">${o.items.map(i=>`<p><span>${esc(i.title)} × ${i.quantity}</span><b>${money(i.line_total)}</b></p>`).join('')}</div><p>${o.delivery_mode==='pickup'?'Самовывоз':'Доставка'} · ${esc(o.customer?.address||'Комсомольская, 14')}</p><p>${esc(o.customer?.comment||'')}</p><div class="order-card-heading"><strong>${money(o.total_rub)}</strong><a class="btn btn-outline" href="/account/orders/${encodeURIComponent(o.id)}">Карточка и чат</a><button class="btn btn-outline" data-repeat="${esc(o.id)}">Повторить заказ</button></div><details><summary>История статусов</summary>${o.history.map(h=>`<p>${esc(new Date(h.created_at).toLocaleString('ru-RU'))} · ${esc(({received:'Получен',confirmed:'Подтверждён',paid:'Оплачен',preparing:'Готовится',ready:'Готов',completed:'Завершён',cancelled:'Отменён'})[h.new_status]||h.new_status)}</p>`).join('')}</details></article>`).join(''):'<div class="customer-empty"><h3>Первый вечер ещё впереди</h3><p>Выберите любимые блюда — здесь появятся заказ и его статус.</p><a class="btn btn-primary" href="/#catalog">Выбрать в меню</a></div>';
    $('#customerOrders').querySelectorAll('[data-repeat]').forEach(b=>b.onclick=()=>cart(state.orders.find(o=>o.id===b.dataset.repeat).items));
    const favorites=products.filter(p=>state.favorites.includes(p.id));$('#customerFavorites').innerHTML=favorites.length?favorites.map(p=>`<article class="favorite-card"><img src="${esc(p.image_url||'/static/images/'+p.image)}" alt="${esc(p.title)}"><h3>${esc(p.title)}</h3><p>${money(p.price)} · ${esc(p.unit)}</p><button class="btn btn-primary" data-favorite-buy="${esc(p.id)}">В корзину</button><button class="text-button" data-unfavorite="${esc(p.id)}">Убрать из избранного</button></article>`).join(''):'<p class="customer-empty">Нажимайте ♡ на блюдах в меню, чтобы сохранить любимое.</p>';
    $('#customerFavorites').querySelectorAll('[data-favorite-buy]').forEach(b=>b.onclick=()=>cart([{id:b.dataset.favoriteBuy,quantity:Number(products.find(p=>p.id===b.dataset.favoriteBuy)?.quantity_step||1)}]));
    $('#customerFavorites').querySelectorAll('[data-unfavorite]').forEach(b=>b.onclick=async()=>{try{await api('/api/store/profile',{method:'PUT',body:JSON.stringify({favorites:state.favorites.filter(id=>id!==b.dataset.unfavorite)})});await load();}catch(e){feedback(e.message);}});
    renderSets();
    $('#bonusRules').textContent=`Возвращаем ${state.settings.cashback_percent}% бонусами после подтверждения оплаты. Можно оплатить баллами до ${state.settings.bonus_spend_percent}% стоимости блюд. При отмене начисления и списания возвращаются автоматически.`;
    $('#customerBonusLedger').innerHTML=state.ledger.length?state.ledger.map(r=>`<div class="bonus-entry"><span>${esc(r.reason)}<small>${esc(new Date(r.created_at).toLocaleDateString('ru-RU'))}</small></span><b class="${r.delta>0?'positive':''}">${r.delta>0?'+':''}${r.delta}</b></div>`).join(''):'<p class="customer-empty">Здесь появятся начисления и списания за ваши покупки.</p>';
    $('#customerPrizes').innerHTML=state.prizes?.length?state.prizes.map(p=>`<article class="customer-notice"><h3>${esc(p.prize_title)}</h3><p>${esc(({unclaimed:'Доступен',reserved:'Применён к заказу',claimed:'Получен'})[p.status]||p.status)}</p>${p.redemption_code?`<b>${esc(p.redemption_code)}</b><p class="fine-print">Введите код в поле промокода корзины. Код привязан к вашему профилю.</p>`:''}</article>`).join(''):'<p class="customer-empty">Подарки клуба появятся после участия в игровой зоне.</p>';
    $('#customerNotices').innerHTML=state.notifications.length?state.notifications.map(n=>`<article class="customer-notice"><small>${esc(new Date(n.created_at).toLocaleString('ru-RU'))}</small><h3>${esc(n.title)}</h3><p>${esc(n.body)}</p></article>`).join(''):'<p class="customer-empty">Обновления статусов заказов появятся здесь.</p>';
    $('#customerProfileForm [name=email]').readOnly=state.authenticated;
    for(const [k,v] of Object.entries(state.profile)){const field=$('#customerProfileForm').elements.namedItem(k);if(field)field.value=v;}
  }
  async function load(){state=await api('/api/store/profile');const catalog=await api('/api/store/catalog');products=catalog.products;try{localStorage.setItem('rakovar_demo_guest',state.guest_id);}catch{}render();}
  document.querySelectorAll('[data-account-tab]').forEach(b=>b.onclick=()=>{document.querySelectorAll('.account-nav button').forEach(x=>x.classList.toggle('active',x===b));document.querySelectorAll('.account-view').forEach(x=>x.classList.toggle('active',x.id==='account-'+b.dataset.accountTab));feedback('');});
  $('#customerProfileForm').onsubmit=async e=>{e.preventDefault();try{await api('/api/store/profile',{method:'PUT',body:JSON.stringify(Object.fromEntries(new FormData(e.currentTarget)))});feedback('Профиль сохранён.');}catch(error){feedback(error.message);}};
  for(const [id,action] of [['#customerLoginForm','login'],['#customerRegisterForm','register']])$(id).onsubmit=async e=>{e.preventDefault();const button=e.currentTarget.querySelector('button');button.disabled=true;try{await api('/api/store/auth/'+action,{method:'POST',body:JSON.stringify(Object.fromEntries(new FormData(e.currentTarget)))});e.currentTarget.reset();await load();feedback('Вы вошли в свой кабинет.');}catch(error){feedback(error.message);}finally{e.currentTarget.querySelector('[name=password]').value='';button.disabled=false;}};
  $('#customerLogout').onclick=async()=>{try{await api('/api/store/auth/logout',{method:'POST',body:'{}'});await load();feedback('Вы вышли из учётной записи.');}catch(e){feedback(e.message);}};
  $('#linkMax').onclick=async e=>{
    if(!confirm('Использовать ваш аккаунт Раковаръ при дальнейшем входе через MAX?'))return;
    const b=e.currentTarget;b.disabled=true;
    try{
      await api('/api/store/auth/link-max',{method:'POST',body:JSON.stringify({init_data:window.WebApp.initData,confirm:true})});
      feedback('Аккаунт MAX привязан.');
    }catch(err){feedback(err.message==='max_legacy_profile_requires_review'?'У профиля MAX уже есть история. Обратитесь в магазин для объединения.':err.message);}
    finally{b.disabled=false;}
  };
  load().catch(e=>feedback(e.message));
  setInterval(()=>{if(!document.hidden&&!document.activeElement?.matches('input,textarea,select'))load().catch(()=>{});},30000);
})();
