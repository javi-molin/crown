/* CROWN · abre al instante y trae siempre datos frescos. */
const V = "crown-v29", FOTOS = "crown-fotos-1", AVISOS = "crown-avisos", TOPE = 1500;
const APP = ["./", "index.html", "assets/styles.css", "assets/app.js", "assets/atemporales.json", "assets/marca.js", "assets/coronas.js", "assets/miperfil.js", "assets/agenda.js", "assets/avisos.js", "assets/tomas.js", "assets/fonts/gloock.woff2", "assets/fonts/instrument-sans.woff2", "manifest.webmanifest", "assets/icons/icon-192.png"];
self.addEventListener("install", e => e.waitUntil(caches.open(V).then(c => c.addAll(APP)).then(() => self.skipWaiting())));
self.addEventListener("activate", e => e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V && k !== FOTOS && k !== AVISOS).map(k => caches.delete(k)))).then(() => self.clients.claim())));
const redPrimero = async (req, clave) => {
  const c = await caches.open(V);
  try { const r = await fetch(req); if (r.ok) c.put(clave, r.clone()); return r; }
  catch (e) { const g = await c.match(clave); if (g) return g; throw e; }
};
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET") return;
  const datos = u.pathname.endsWith(".json") && u.pathname.includes("/crown/media/") || u.pathname.includes("/crown/data/") || u.pathname.includes("/datos/");
  if (datos) return e.respondWith(redPrimero(e.request, u.origin + u.pathname));
  if (u.host === "raw.githubusercontent.com" && u.pathname.includes("/media/")) {   // las fotos archivadas nunca cambian
    return e.respondWith(caches.open(FOTOS).then(async c => {
      const g = await c.match(u.href); if (g && g.type !== "opaque") return g;
      const r = await fetch(u.href, { mode: "cors", credentials: "omit" });
      if (r.ok) { c.put(u.href, r.clone()); if (Math.random() < .02) c.keys().then(ks => ks.slice(0, Math.max(0, ks.length - TOPE)).forEach(k => c.delete(k))); }
      return r;
    }));
  }
  if (u.origin === location.origin) e.respondWith(redPrimero(e.request, e.request));
});

/* avisos: el robot los envía cifrados; aquí se muestran y, al tocarlos, se abre el panel donde corresponde */
self.addEventListener("push", e => {
  let x = {}; try { x = e.data.json(); } catch { /* sin contenido legible igual hay que mostrar algo */ }
  e.waitUntil(Promise.all([
    self.registration.showNotification(x.t || "CROWN", { body: x.b || "Hay novedades en el panel.", icon: "assets/icons/icon-192.png", tag: x.id, lang: "es", data: { u: !x.u ? "#/avisos" : x.u.startsWith("#") ? x.u : `#/avisos/${x.id}` } }),
    caches.open(AVISOS).then(c => c.put("ultimo", new Response(JSON.stringify({ id: x.id, cuando: Date.now() })))),
    self.navigator.setAppBadge?.().catch(() => {}),
    self.clients.matchAll({ type: "window" }).then(cs => cs.forEach(c => c.postMessage({ llego: x.id }))),
  ]));
});
self.addEventListener("notificationclick", e => {
  e.notification.close();
  const u = e.notification.data?.u || "#/avisos";
  e.waitUntil(self.clients.matchAll({ type: "window", includeUncontrolled: true }).then(async cs => {
    const c = cs.find(x => x.url.startsWith(self.registration.scope));
    if (!c) return self.clients.openWindow(self.registration.scope + "?app=1" + u);
    await c.focus(); c.postMessage({ ir: u });
  }));
});
