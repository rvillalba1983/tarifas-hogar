// Primero la red, para ver siempre los últimos precios; sin conexión, la copia guardada.
const CACHE = 'tarifas-hogar';
const BASICOS = ['./', 'estilo.css', 'app.js', 'fuentes/onest.woff2', 'iconos/icono.svg', 'iconos/icono-192.png', 'manifest.webmanifest'];
self.addEventListener('install', e => e.waitUntil(caches.open(CACHE).then(c => c.addAll(BASICOS)).then(() => self.skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', e => {
  const r = e.request;
  if (r.method !== 'GET' || new URL(r.url).origin !== location.origin) return;
  e.respondWith((async () => {
    const cache = await caches.open(CACHE);
    try {
      const resp = await fetch(r, r.mode === 'navigate' ? {} : {cache: 'no-cache'});
      if (resp.ok) await cache.put(r.mode === 'navigate' ? './' : r, resp.clone());
      return resp;
    } catch (error) {
      const copia = await cache.match(r.mode === 'navigate' ? './' : r, {ignoreSearch: true});
      if (copia) return copia;
      throw error;
    }
  })());
});
