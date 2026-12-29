/* Google Drive: cada video y portada se comprime (comprimir.js) y se respalda en la carpeta CROWN de tu Drive.
   Permiso `drive.file`: el panel solo ve los archivos que él mismo creó. El identificador de cliente es público; no hay ninguna clave.
   Se entra redirigiendo la página completa y no con una ventana emergente, porque en el iPhone las apps guardadas en la pantalla de inicio las bloquean. El permiso dura una hora. */
import { leer, anotar, cambiar, soltar, recordar, recordadas } from "./idea.js";
const CLIENTE = "320147706975-c734bocotagj6u6bfs7kmp1nponvlpef.apps.googleusercontent.com";   // Google Cloud → Clientes → ID de cliente web
const API = "https://www.googleapis.com/drive/v3", SUBE = "https://www.googleapis.com/upload/drive/v3/files";
const CAMPOS = "id,name,size,mimeType,webViewLink,createdTime,trashed,appProperties";
const espera = ms => new Promise(r => setTimeout(r, ms));
let K, andando = null, otra = false, mapa = null;
export const vivo = {};   // {"id|tipo": {que: "Comprimiendo", p: 0.4}}

/* ------------------------------------------------------------ permiso */
const D = () => K.guardado("drive", {}), poner = x => K.guardar("drive", { ...D(), ...x });
export const cliente = () => CLIENTE || D().cliente || "";
export const conectado = () => !!D().token && D().vence > Date.now() + 60000;
export const usado = () => !!D().cuenta;
export const datos = D;
const huella = c => [...c || ""].reduce((h, x) => (h * 31 + x.charCodeAt()) | 0, 7);   // reconoce si cambiaste de cuenta sin dejar el correo guardado al desconectar
export function conectar(otraCuenta) {
  const estado = crypto.randomUUID(), d = D(); poner({ estado, vuelve: location.hash });
  location.assign("https://accounts.google.com/o/oauth2/v2/auth?" + new URLSearchParams({ client_id: cliente(), redirect_uri: location.origin + location.pathname.replace(/index\.html$/, ""), response_type: "token",
    scope: "https://www.googleapis.com/auth/drive.file", include_granted_scopes: "true", state: estado, ...(d.cuenta && !otraCuenta ? { login_hint: d.cuenta } : { prompt: "select_account" }) }));
}
export async function volver() {   // Google devuelve el permiso en la dirección: se guarda y se borra de ahí
  const p = new URLSearchParams(location.hash.slice(1)), d = D(), va = d.vuelve?.startsWith("#/") ? d.vuelve : "#/sugerencias/proceso";
  history.replaceState(null, "", location.pathname + va);
  const bien = d.estado && p.get("state") === d.estado; poner({ estado: null, vuelve: null });
  if (!bien) return;
  if (p.get("error") || !p.get("access_token")) return K.avisar(p.get("error") === "access_denied" ? "No diste el permiso: nada se conectó" : "Google no entregó el permiso. Inténtalo otra vez");
  if (!(p.get("scope") || "").includes("drive.file")) return K.avisar("Falta marcar el permiso de Google Drive. Inténtalo otra vez");
  poner({ token: p.get("access_token"), vence: Date.now() + (+p.get("expires_in") || 3600) * 1000 });
  try { await quien(); K.avisar(`Conectado a ${D().cuenta}`); } catch { K.avisar("Google respondió con un error. Inténtalo otra vez"); }
}
export async function desconectar() {
  const t = D().token; K.guardar("drive", { cliente: D().cliente, mirada: D().mirada }); mapa = null;
  if (t) fetch("https://oauth2.googleapis.com/revoke", { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" }, body: "token=" + encodeURIComponent(t) }).catch(() => {});
}

/* ------------------------------------------------------------ Drive */
class Falla extends Error { constructor(c, m) { super(m); this.codigo = c; } }
async function falla(estado, texto) {
  let m = ""; try { const e = JSON.parse(texto).error; m = e.errors?.[0]?.reason || e.status || ""; } catch { /* sin detalle */ }
  if (estado === 401) { poner({ token: null }); return new Falla("permiso", "permiso"); }
  return new Falla(/storageQuota/i.test(m) ? "lleno" : /accessNotConfigured|SERVICE_DISABLED/i.test(m) ? "api" : estado, m || String(estado));
}
async function api(ruta, o = {}) {
  for (let i = 0; ; i++) {
    let r; try { r = await fetch(ruta.startsWith("http") ? ruta : API + ruta, { ...o, headers: { Authorization: "Bearer " + D().token, ...(o.json ? { "Content-Type": "application/json" } : {}), ...o.cabeceras }, body: o.json ? JSON.stringify(o.json) : o.body }); }
    catch (e) { if (i < 3) { await espera(1500 * 2 ** i); continue; } throw new Falla("red", e.message); }
    if (r.ok) return o.crudo ? r : r.status === 204 ? null : r.json();
    if ((r.status >= 500 || r.status === 429) && i < 3) { await espera(1500 * 2 ** i); continue; }
    throw await falla(r.status, await r.text());
  }
}
async function quien() { const a = await api("/about?fields=user(emailAddress),storageQuota(limit,usage)"); poner({ cuenta: a.user.emailAddress, tope: +a.storageQuota.limit || 0, usado: +a.storageQuota.usage || 0 }); }

/* Lo que ya está en Drive: así aparece también en otro teléfono, y se nota si borraste algo allá. */
export async function mirar() {
  const xs = []; let pag = "";
  do { const r = await api(`/files?${new URLSearchParams({ q: "trashed=false and appProperties has { key='crown' and value='si' }", fields: `nextPageToken,files(${CAMPOS})`, pageSize: "1000", ...(pag ? { pageToken: pag } : {}) })}`); xs.push(...r.files); pag = r.nextPageToken || ""; } while (pag);
  const arch = K.arch();
  if (D().mirada && D().mirada !== huella(D().cuenta)) for (const f of Object.values(arch)) for (const [t, d] of Object.entries(f)) if (d.nube) {   // cambiaste de cuenta: todo se sube a la nueva
    if (d.local === false) { delete f[t]; await soltar(d.id, t, true); if (!Object.keys(f).length) delete arch[d.id]; } else { delete d.nube; delete d.subir; await anotar(d); }
  }
  poner({ mirada: huella(D().cuenta) });
  const m = { raiz: null, carpetas: {}, fichas: {} }, vistos = new Set(), conocidas = new Set((await recordadas()).map(s => s.id));
  for (const x of xs) {
    const { tipo, idea } = x.appProperties || {};
    if (tipo === "raiz") m.raiz ??= x.id;
    else if (tipo === "carpeta") m.carpetas[idea] ??= x.id;
    else if (tipo === "ficha") { m.fichas[idea] = x.id; if (!conocidas.has(idea)) try { await recordar(await api(`/files/${x.id}?alt=media`)); } catch { /* se intenta la próxima vez */ } }
    else if (tipo === "video" || tipo === "portada") {
      vistos.add(x.id);
      const nube = { id: x.id, link: x.webViewLink, bytes: +x.size, cuando: Date.parse(x.createdTime) }, d = arch[idea]?.[tipo];
      if (!d) await anotar((arch[idea] ??= {})[tipo] = { id: idea, tipo, nombre: x.name, mime: x.mimeType, mb: x.size / 1e6, cuando: nube.cuando, crudo: false, local: false, nube });
      else if (!d.nube) await anotar(Object.assign(d, { nube, subir: d.local !== false && d.subir !== false && Math.round(d.mb * 1e6) !== +x.size }));
    }
  }
  for (const f of Object.values(arch)) for (const [t, d] of Object.entries(f)) if (d.nube && !vistos.has(d.nube.id) && Date.now() - d.nube.cuando > 6e5) {   // lo borraste en Drive (o es tan nuevo que todavía no lo lista)
    if (d.local === false) { delete f[t]; await soltar(d.id, t, true); if (!Object.keys(f).length) delete arch[d.id]; }
    else { delete d.nube; d.subir = false; d.nota = "Lo borraste en Drive"; await anotar(d); }
  }
  if (m.raiz) poner({ raiz: m.raiz });
  mapa = m; return m;
}
const crear = (name, tipo, idea, parents) => api(`/files?fields=id`, { method: "POST", json: { name, mimeType: "application/vnd.google-apps.folder", ...(parents ? { parents } : {}), appProperties: { crown: "si", tipo, ...(idea ? { idea } : {}) } } }).then(x => x.id);
const limpio = t => t.replace(/[\\/:*?"<>|«»]/g, "").replace(/\s+/g, " ").trim().slice(0, 80);
async function carpeta(id, titulo) {
  mapa.raiz ??= await crear("CROWN", "raiz"); poner({ raiz: mapa.raiz });
  return mapa.carpetas[id] ??= await crear(limpio(titulo), "carpeta", id, [mapa.raiz]);
}
async function abrirSubida(meta, mime, bytes, id) {
  const r = await api(`${SUBE}${id ? "/" + id : ""}?uploadType=resumable&fields=${CAMPOS}`, { method: id ? "PATCH" : "POST", json: meta, crudo: true, cabeceras: { "X-Upload-Content-Type": mime, "X-Upload-Content-Length": bytes } });
  return r.headers.get("Location");
}
const enviar = (url, blob, desde, avance) => new Promise((ok, no) => {   // XHR: es la única forma de ver el avance de una subida
  const x = new XMLHttpRequest(); x.open("PUT", url); if (desde) x.setRequestHeader("Content-Range", `bytes ${desde}-${blob.size - 1}/${blob.size}`);
  x.upload.onprogress = e => avance((desde + e.loaded) / blob.size);
  x.onload = async () => x.status === 200 || x.status === 201 ? ok(JSON.parse(x.responseText)) : no(await falla(x.status, x.responseText));
  x.onerror = () => no(new Falla("red", "red")); x.send(desde ? blob.slice(desde) : blob);
});
async function cuanto(url, total) {   // después de un corte: ¿hasta dónde llegó?
  const r = await fetch(url, { method: "PUT", headers: { "Content-Range": `bytes */${total}` } });
  if (r.ok) return { fin: await r.json() };
  if (r.status !== 308) throw await falla(r.status, await r.text());
  const g = r.headers.get("Range"); return { desde: g ? +g.split("-")[1] + 1 : 0 };
}
async function subir(d, blob, s, avance) {
  const titulo = s?.titulo || d.nombre, ext = (d.nombre.match(/\.\w+$/) || [d.tipo === "video" ? ".mp4" : ".jpg"])[0], name = `${d.tipo === "video" ? "Video" : "Portada"} · ${limpio(titulo)}${ext}`;
  const padre = await carpeta(d.id, titulo);
  if (s && !mapa.fichas[d.id]) {   // para que la propuesta abra en otro teléfono aunque el robot ya la haya retirado
    const corte = "crown" + Date.now(), parte = x => `--${corte}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n${JSON.stringify(x)}\r\n`;
    mapa.fichas[d.id] = (await api(`${SUBE}?uploadType=multipart&fields=id`, { method: "POST", cabeceras: { "Content-Type": "multipart/related; boundary=" + corte },
      body: parte({ name: "datos del panel (no borrar).json", mimeType: "application/json", parents: [padre], appProperties: { crown: "si", tipo: "ficha", idea: d.id } }) + parte(s) + `--${corte}--` })).id;
  }
  const meta = { name, mimeType: d.mime || blob.type, appProperties: { crown: "si", tipo: d.tipo, idea: d.id } };
  let url; try { url = await abrirSubida(d.nube ? meta : { ...meta, parents: [padre] }, meta.mimeType, blob.size, d.nube?.id); }
  catch (e) { if (e.codigo !== 404 || !d.nube) throw e; delete d.nube; url = await abrirSubida({ ...meta, parents: [padre] }, meta.mimeType, blob.size); }
  for (let i = 0, desde = 0; ; i++) {
    try { return await enviar(url, blob, desde, avance); }
    catch (e) {
      if (e.codigo !== "red" && !(e.codigo >= 500) || i >= 5) throw e;
      await espera(1500 * 2 ** i); const q = await cuanto(url, blob.size).catch(() => ({ desde })); if (q.fin) return q.fin; desde = q.desde;
    }
  }
}

/* ------------------------------------------------------------ cola: comprimir y después subir */
const todos = () => Object.values(K.arch()).flatMap(f => Object.values(f));
export const porSubir = () => todos().filter(d => d.local !== false && d.subir !== false && (!d.nube || d.subir || D().mirada && D().mirada !== huella(D().cuenta)));
const decir = (d, que, p) => { vivo[`${d.id}|${d.tipo}`] = que ? { que, p } : undefined; K.avance(d); };
async function comprimirlo(d) {
  const b = await leer(d.id, d.tipo); if (!b) return;
  const f = b instanceof File ? b : new File([b], d.nombre || d.tipo, { type: d.mime || b.type }), marca = d.cuando;
  d.intentos = (d.intentos || 0) + 1; await anotar(d);   // si el teléfono cierra la app a mitad, a la tercera se guarda sin comprimir
  let r; decir(d, "Comprimiendo", 0);
  try { const m = await import("./comprimir.js"); r = d.intentos > 2 ? { archivo: f, nota: "Se guardó sin comprimir" } : d.tipo === "video" ? await m.video(f, p => decir(d, "Comprimiendo", p)) : await m.imagen(f); }
  catch { r = { archivo: f, nota: "No se pudo comprimir: se guarda el original" }; }
  if (K.arch()[d.id]?.[d.tipo] !== d || d.cuando !== marca) return;   // mientras tanto la cambiaste o la quitaste
  Object.assign(d, { crudo: false, nota: r.nota || "" });
  if (r.archivo !== f) Object.assign(d, { antes: d.mb, mb: r.archivo.size / 1e6, mime: r.archivo.type, nombre: r.archivo.name });
  await cambiar(d, r.archivo);
}
async function subirlo(d) {
  const b = await leer(d.id, d.tipo); if (!b) return;
  const s = await K.idea(d.id), x = await subir(d, b, s && JSON.parse(JSON.stringify({ ...s, g: undefined })), p => decir(d, "Subiendo a Drive", p));
  if (K.arch()[d.id]?.[d.tipo] !== d) { api(`/files/${x.id}`, { method: "PATCH", json: { trashed: true } }).catch(() => {}); return; }
  Object.assign(d, { nube: { id: x.id, link: x.webViewLink, bytes: +x.size, cuando: Date.now() }, subir: undefined, nota: d.nota === "Lo borraste en Drive" ? "" : d.nota }); await anotar(d);
  K.avisar(`${d.tipo === "video" ? "Video respaldado" : "Portada respaldada"} en tu Drive`);
}
const MOTIVO = { permiso: "Google pide confirmar el permiso otra vez", lleno: "Tu Drive está lleno: libera espacio o quita videos antiguos", api: "Falta activar Google Drive API en tu proyecto de Google", red: "Sin conexión: se sube cuando vuelva" };
async function vuelta() {
  let vela; try { vela = await navigator.wakeLock?.request("screen"); } catch { /* sin permiso para dejar la pantalla prendida */ }
  const fallo = new Set();
  try {
    if (conectado()) try { await quien(); await mirar(); poner({ error: null }); } catch (e) { poner({ error: MOTIVO[e.codigo] || "Google Drive no respondió" }); }
    for (;;) {
      const c = todos().filter(d => d.crudo !== false && d.local !== false && !fallo.has(d)).sort((a, b) => a.mb - b.mb)[0];
      const u = !c && mapa && conectado() && !D().error && porSubir().filter(d => !fallo.has(d)).sort((a, b) => a.mb - b.mb)[0], d = c || u;
      if (!d) break;
      try { await (c ? comprimirlo(d) : subirlo(d)); if (c && d.crudo !== false) fallo.add(d); }
      catch (e) { fallo.add(d); if (MOTIVO[e.codigo]) poner({ error: MOTIVO[e.codigo] }); else { d.nota = "No se pudo subir. Se reintenta al abrir el panel"; } }
      decir(d); K.cambio(d);
    }
    if (conectado()) await quien().catch(() => {});
  } finally { vela?.release?.().catch(() => {}); K.cambio(); }
}
export function trabajar() {   // una sola cola a la vez, también entre pestañas
  if (andando) { otra = true; return andando; }
  const f = async () => { do { otra = false; await vuelta(); } while (otra); };
  return andando = (navigator.locks ? navigator.locks.request("crown-nube", { ifAvailable: true }, l => l && f()) : f()).catch(() => {}).finally(() => { andando = null; });
}
export function iniciar(k) { K = k; }
addEventListener("online", () => { if (K && D().error === MOTIVO.red) { poner({ error: null }); trabajar(); } });

/* ------------------------------------------------------------ acciones sobre un archivo */
export async function traer(d) {
  decir(d, "Trayendo de Drive", 0);
  try { const b = await (await api(`/files/${d.nube.id}?alt=media`, { crudo: true })).blob(); d.local = true; await cambiar(d, new File([b], d.nombre, { type: d.mime })); }
  finally { decir(d); }
}
export async function liberar(d) {   // antes de borrar del teléfono se comprueba que la copia de Drive esté completa
  const x = await api(`/files/${d.nube.id}?fields=${CAMPOS}`), b = await leer(d.id, d.tipo);
  if (x.trashed || b && +x.size !== b.size) throw new Falla("distinto", "distinto");
  d.local = false; await soltar(d.id, d.tipo); await anotar(d);
}
export const papelera = d => api(`/files/${d.nube.id}`, { method: "PATCH", json: { trashed: true } }).catch(e => { if (e.codigo !== 404) throw e; });

/* ------------------------------------------------------------ cuadro de conexión */
const gb = b => `${(b / 2 ** 30).toLocaleString("es-CL", { maximumFractionDigits: 1 })} GB`;
export function cuadro() {
  const e = K.esc, d = D(), n = porSubir().length, pend = n ? `<p>${n > 1 ? `${n} archivos esperan` : "Un archivo espera"} para subir.</p>` : "";
  if (!cliente()) return `<section class="drive"><h2>Respalda en tu Google Drive</h2><p>Falta un paso que solo puedes hacer tú: crear el permiso en Google. Es gratis, se hace una vez y conviene hacerlo desde un computador.</p>
    <details><summary>Ver los pasos</summary><ol><li>Entra a <a href="https://console.cloud.google.com/projectcreate" target="_blank" rel="noopener">Google Cloud</a> con la cuenta donde quieres guardar todo y crea un proyecto llamado CROWN.</li>
    <li>Activa <a href="https://console.cloud.google.com/apis/library/drive.googleapis.com" target="_blank" rel="noopener">Google Drive API</a> en ese proyecto.</li>
    <li>En <a href="https://console.cloud.google.com/auth/overview" target="_blank" rel="noopener">Google Auth Platform</a> toca «Comenzar»: nombre CROWN, tu correo, y público «Externo».</li>
    <li>En <a href="https://console.cloud.google.com/auth/audience" target="_blank" rel="noopener">Público</a> toca «Publicar la app», para que el permiso no venza cada siete días.</li>
    <li>En <a href="https://console.cloud.google.com/auth/clients/create" target="_blank" rel="noopener">Clientes</a> crea uno de tipo «Aplicación web» con estos dos datos:<br><b>Orígenes autorizados de JavaScript</b><br><code>${e(location.origin)}</code> <button class="btn chico" data-copia="${e(location.origin)}">Copiar</button><br><b>URI de redireccionamiento autorizados</b><br><code>${e(location.origin + location.pathname)}</code> <button class="btn chico" data-copia="${e(location.origin + location.pathname)}">Copiar</button></li>
    <li>Copia el «ID de cliente» (termina en apps.googleusercontent.com) y pégalo aquí. No necesitas el «secreto».</li></ol>
    <div class="pega"><input id="drId" aria-label="ID de cliente" placeholder="ID de cliente" autocomplete="off" spellcheck="false"><button class="btn fuerte" data-dr="cliente">Guardar</button></div></details></section>`;
  if (!d.cuenta) return `<section class="drive"><h2>Respalda en tu Google Drive</h2><p>Todo lo que agregues se guardará en la carpeta CROWN de tu cuenta. El panel no puede ver ningún otro archivo tuyo.</p>${pend}<button class="btn fuerte" data-dr="conectar">Conectar con Google Drive</button><p class="nota" style="margin:12px 0 0"><a href="privacidad.html">Qué hace el panel con tus datos</a></p></section>`;
  const cta = `<p class="nota">Cuenta: <b>${e(d.cuenta)}</b>${d.tope ? `. Usas ${gb(d.usado)} de ${gb(d.tope)}` : ""}.</p>`, menos = `<div class="menores">${d.raiz ? `<a href="https://drive.google.com/drive/folders/${e(d.raiz)}" target="_blank" rel="noopener">Abrir la carpeta</a>` : ""}<button data-dr="otra">Usar otra cuenta</button><button data-dr="salir">Desconectar</button></div>`;
  if (!conectado()) return `<section class="drive"><h2>Google Drive en pausa</h2>${pend || "<p>No hay nada pendiente: todo está respaldado.</p>"}${cta}<button class="btn ${n ? "fuerte" : ""}" data-dr="conectar">Reconectar</button><p class="nota">Google cierra el permiso después de una hora. Reconectar es un toque.</p>${menos}</section>`;
  return `<section class="drive"><h2>Google Drive conectado</h2>${d.error ? `<p class="no"><b>${e(d.error)}.</b></p><button class="btn" data-dr="reintentar">Reintentar</button>` : n ? `<p>${n > 1 ? `Quedan ${n} archivos` : "Queda un archivo"} por subir. Deja el panel abierto.</p>` : '<p class="ok"><b>Todo está respaldado.</b></p>'}${cta}${menos}</section>`;
}
export async function accion(k) {
  if (k === "cliente") {
    const v = document.querySelector("#drId").value.trim();
    if (!/^[\w-]+\.apps\.googleusercontent\.com$/.test(v)) return K.avisar(/^GOCSPX/.test(v) ? "Ese es el secreto, no el ID. No lo compartas ni lo pegues aquí" : "El ID termina en .apps.googleusercontent.com");
    poner({ cliente: v }); return K.cambio();
  }
  if (k === "conectar") return conectar();
  if (k === "otra") { mapa = null; return conectar(true); }
  if (k === "salir") { if (confirm("El panel deja de respaldar. Lo que ya está en tu Drive se queda ahí. ¿Desconectar?")) { await desconectar(); K.cambio(); } return; }
  if (k === "reintentar") { poner({ error: null }); K.cambio(); return trabajar(); }
}
