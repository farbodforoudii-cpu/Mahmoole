const V='mahmoole-v63-superbi';
const FILES=['./','./index.html','./manifest.webmanifest','./icon-192.png','./icon-512.png','./icon-180.png'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(V).then(c=>c.addAll(FILES)).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==V&&k.startsWith('mahmoole-')).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
// Share from WhatsApp (Android): keep the shared text on this device only, never send it to the server.
self.addEventListener('fetch',e=>{const u=new URL(e.request.url);if(e.request.method!=='POST'||!u.pathname.endsWith('/share-target'))return;
e.respondWith((async()=>{let t='';try{const f=await e.request.formData();t=['title','text','url'].map(k=>f.get(k)).filter(Boolean).join('\n')}catch(_){}
try{const c=await caches.open('share-inbox');await c.put(new URL('share-text',self.registration.scope).href,new Response(t))}catch(_){}
return Response.redirect(new URL('./index.html?shared=1',self.registration.scope).href,303)})())});
self.addEventListener('fetch',e=>{if(e.request.method!=='GET')return;
const u=new URL(e.request.url);
if(u.pathname.includes('/catalog/'))return; // the buyer catalog is a separate site: never served from this app's cache
if(u.origin===location.origin&&u.pathname===new URL('core-market.json',self.registration.scope).pathname){e.respondWith(fetch(new Request(e.request,{cache:'no-store'})));return}
if(u.pathname.endsWith('rates.json')){e.respondWith(fetch(e.request).catch(()=>caches.match(e.request)));return}
if(u.origin===location.origin&&(e.request.mode==='navigate'||u.pathname.endsWith('.html'))){
// Fresh page when the network answers quickly; the saved copy after 2.5s, so a slow connection never hangs the app.
e.respondWith((async()=>{const net=fetch(new Request(e.request.url,{cache:'no-cache',credentials:'same-origin'})).then(r=>{if(r.ok){const c=r.clone();caches.open(V).then(x=>x.put(e.request,c))}return r});
const saved=(await caches.match(e.request))||(await caches.match('./index.html'));
if(!saved)return net;
return Promise.race([net.then(r=>r.ok?r:saved).catch(()=>saved),new Promise(ok=>setTimeout(()=>ok(saved),2500))])})());return}
e.respondWith(caches.match(e.request).then(r=>r||fetch(e.request).then(n=>{if(n.ok||n.type==='opaque'){const c=n.clone();caches.open(V).then(x=>x.put(e.request,c))}return n})))});

