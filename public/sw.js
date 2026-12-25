// One-time cleanup worker.
// Version 3.0 registered a cache-first service worker; this replaces it, wipes
// every previous cache, unregisters itself, then forces a fresh navigation so
// returning visitors immediately see 4.1 instead of a stale shell.
self.addEventListener('install', () => self.skipWaiting());

self.addEventListener('activate', (event) => {
  event.waitUntil(
    (async () => {
      const keys = await caches.keys();
      await Promise.all(keys.map((k) => caches.delete(k)));
      try {
        await self.registration.unregister();
      } catch (e) {
        /* ignore */
      }
      const clients = await self.clients.matchAll({ type: 'window' });
      clients.forEach((client) => {
        if ('navigate' in client) client.navigate(client.url).catch(() => {});
      });
    })(),
  );
});

self.addEventListener('fetch', () => {});
