(() => {
  if(!('serviceWorker' in navigator)||!window.isSecureContext)return;
  let updateOffered=false;
  const offer=worker=>{
    if(updateOffered||!worker||!navigator.serviceWorker.controller)return;
    updateOffered=true;
    const button=document.createElement('button');
    button.className='site-update';button.textContent='Обновить страницу';
    button.onclick=()=>{
      // Defer reload until the buyer explicitly accepts it.
      navigator.serviceWorker.addEventListener('controllerchange',()=>location.reload(),{once:true});
      worker.postMessage('activate_update');button.disabled=true;
    };
    document.body.append(button);
  };
  navigator.serviceWorker.register('/sw.js').then(reg=>{
    offer(reg.waiting);
    reg.addEventListener('updatefound',()=>reg.installing?.addEventListener('statechange',()=>{
      if(reg.installing?.state==='installed'||reg.waiting)offer(reg.waiting);
    }));
  }).catch(()=>{});
})();
