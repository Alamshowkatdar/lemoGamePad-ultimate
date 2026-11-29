/* Offline shell for the lemoGamePad browser pad. Registered only over HTTPS,
   because iOS Safari refuses Service Workers on plain LAN http://. */
const VERSION = "v2.2.10-web";
const KEY = new URLSearchParams(self.location.search).get("k") || "";
const CACHED_PAGE = `./?k=${encodeURIComponent(KEY)}`;
const ASSETS = [
  "./app.js",
  "./style.css",
  "./favicon.svg",
  "./icon.png",
  "./manifest.webmanifest",
];

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(VERSION);
    await cache.addAll(ASSETS);
    // The shell page may be rejected with 401 if the key is stale. Do not fail
    // the whole install for that; only cache a page the server accepted.
    for (const url of [CACHED_PAGE, "./"]) {
      const response = await fetch(url, { cache: "no-store" }).catch(() => null);
      if (response && response.status === 200) {
        await cache.put(CACHED_PAGE, response);
        break;
      }
    }
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((names) => Promise.all(names.filter((name) => name !== VERSION).map((name) => caches.delete(name))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname === "/ws" || url.pathname === "/screen") return;
  if (request.headers.get("x-lmgb-probe") === "1") {
    // The pad's stale-key probe must see the live 401/200, never the cache.
    event.respondWith(fetch(request));
    return;
  }

  if (request.mode === "navigate") {
    // Network first: a running PC can update the shell. If it is off, serve the
    // cached page so the Home Screen icon still opens the pad.
    event.respondWith(
      fetch(request)
        .then((response) => {
          if (response && response.status === 200) {
            const copy = response.clone();
            caches.open(VERSION).then((cache) => cache.put(CACHED_PAGE, copy));
            return response;
          }
          // The Home Screen start_url has no key, so a running PC answers 401.
          // The cached page can still reconstruct the key from localStorage.
          return caches.match(CACHED_PAGE).then((cached) => cached || response);
        })
        .catch(() => caches.match(CACHED_PAGE))
    );
    return;
  }

  event.respondWith(
    caches.match(request, { ignoreSearch: true }).then((cached) => {
      if (cached) return cached;
      return fetch(request).then((response) => {
        if (response && response.status === 200 && response.type === "basic") {
          const copy = response.clone();
          caches.open(VERSION).then((cache) => cache.put(request, copy));
        }
        return response;
      });
    })
  );
});
