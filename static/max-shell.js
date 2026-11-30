(() => {
  const host=window.WebApp;
  if(!host||typeof host.initData!=='string'||!host.initData)return;
  document.documentElement.classList.add('platform-max');
  if(typeof host.ready==='function')host.ready();
  const back=document.querySelector('[data-host-back]');
  if(back&&host.BackButton?.show&&host.BackButton?.onClick){
    const onBack=()=>{location.assign(back.href);};
    host.BackButton.show();
    host.BackButton.onClick(onBack);
    window.addEventListener('pagehide',()=>{host.BackButton.offClick?.(onBack);host.BackButton.hide?.();},{once:true});
  }
})();
