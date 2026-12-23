// Never cache request data. A network failure must not look like a fresh observation.
const cacheName = 'civic-offline-v1';
const fallback = '/dashboard/offline.html';
const logo = '/dashboard/icons/icon-180.png';
self.addEventListener('install', event => {
  event.waitUntil(caches.open(cacheName).then(cache => cache.addAll([fallback, logo])));
});
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()));
self.addEventListener('fetch', event => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== 'GET' || url.origin !== location.origin) return;
  if (url.pathname === logo) {
    event.respondWith(caches.match(logo).then(hit => hit || fetch(request)));
  } else if (request.mode === 'navigate' && url.pathname.startsWith('/dashboard/')) {
    event.respondWith(fetch(request).catch(() => caches.match(fallback)));
  }
});
