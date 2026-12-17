// 外殼快取：頁面離線也能開；資料每次都從網路抓，失敗才用上次的
const SHELL = 'kcs-shell-v1';
const FILES = ['./', './index.html', './manifest.webmanifest', './icon-192.png', './icon-512.png'];
self.addEventListener('install', e => { e.waitUntil(caches.open(SHELL).then(c => c.addAll(FILES))); self.skipWaiting(); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== SHELL && k !== 'kcs-data').map(k => caches.delete(k))))); self.clients.claim(); });
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (u.origin !== location.origin) return;
  if (u.pathname.endsWith('/data/latest.json')) {
    e.respondWith(fetch(e.request).then(r => { const c = r.clone(); caches.open('kcs-data').then(x => x.put('latest', c)); return r; })
      .catch(() => caches.open('kcs-data').then(x => x.match('latest'))));
    return;
  }
  e.respondWith(fetch(e.request).then(r => { if (r.ok && e.request.method === 'GET') { const c = r.clone(); caches.open(SHELL).then(x => x.put(e.request, c)); } return r; })
    .catch(() => caches.match(e.request)));
});
