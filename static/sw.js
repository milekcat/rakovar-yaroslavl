/* global RAKOVAR_VERSION */
const prefix='rakovar-shop-shell-';
const cacheName=prefix+RAKOVAR_VERSION;
const assets=['/offline','/static/pwa/offline.css','/static/pwa/icon-192.png','/static/pwa/icon-512.png','/static/pwa/icon-mask.png'];

self.addEventListener('install',event=>event.waitUntil(caches.open(cacheName).then(cache=>cache.addAll(assets))));
self.addEventListener('activate',event=>event.waitUntil(
  caches.keys().then(keys=>Promise.all(keys.filter(key=>key.startsWith(prefix)&&key!==cacheName).map(key=>caches.delete(key))))
  .then(()=>self.clients.claim())));
self.addEventListener('message',event=>{if(event.data==='activate_update')self.skipWaiting();});

self.addEventListener('fetch',event=>{
  const req=event.request,url=new URL(req.url);
  if(req.method!=='GET'||url.origin!==self.location.origin)return;
  if(req.mode==='navigate'){
    event.respondWith(fetch(req).catch(()=>caches.open(cacheName).then(cache=>cache.match('/offline'))));
    return;
  }
  if(assets.includes(url.pathname)&&!url.search)event.respondWith(
    caches.open(cacheName).then(async cache=>await cache.match(req)||fetch(req)));
});
