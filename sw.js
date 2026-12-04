/* Service Worker: macht die App installierbar und zeigt ohne Netz die zuletzt geladene Version.
   Immer zuerst das Netz fragen, damit der tägliche Abgleich sofort sichtbar ist. */
const CACHE = "tgn-app-v2";
self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(["./", "./manifest.webmanifest", "./icons/icon-192.png"])).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET" || new URL(req.url).origin !== location.origin) return;
  e.respondWith(
    /* Seite selbst immer frisch beim Server nachfragen (sonst hält der Browser sie bis zu 10 Min. fest) */
    (req.mode === "navigate" ? fetch(req.url, {cache: "no-cache", credentials: "same-origin"}) : fetch(req)).then(res => {
      if (res.ok && (req.mode === "navigate" || req.url.endsWith("/"))) {
        const copy = res.clone();
        caches.open(CACHE).then(c => c.put("./", copy));
      }
      return res;
    }).catch(() => caches.match(req).then(r => r || caches.match("./")))
  );
});
