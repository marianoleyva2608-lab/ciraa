// Service worker del checador (/checar): permite instalar la app. No cachea nada;
// solo muestra un aviso si se abre sin internet.
self.addEventListener('install', function () { self.skipWaiting(); });
self.addEventListener('activate', function (e) { e.waitUntil(self.clients.claim()); });
self.addEventListener('fetch', function (e) {
  if (e.request.mode !== 'navigate') return;
  e.respondWith(fetch(e.request).catch(function () {
    return new Response('<!DOCTYPE html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Checador CIRA</title><body style="font-family:sans-serif;text-align:center;padding:60px 20px;color:#162f4e"><h2>Sin internet</h2><p>Revisa tu conexión para poder checar.</p><button onclick="location.reload()" style="padding:14px 24px;font-size:16px">Reintentar</button></body></html>',
      { headers: { 'Content-Type': 'text/html; charset=utf-8' } });
  }));
});
