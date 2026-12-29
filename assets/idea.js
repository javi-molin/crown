/* Página de una propuesta: punteo, guion por partes y el lugar para dejar su video y su portada.
   Los archivos se guardan en este teléfono (IndexedDB) y, si conectas tu cuenta, en tu Google Drive (nube.js). Nunca en el repositorio, que es público. */
import * as N from "./nube.js";
const RITMO = 2.6, REEL = 180;   // palabras por segundo a cámara; un Reel dura como máximo tres minutos
export const TIPOS = { video: ["Video", "video/*"], portada: ["Portada", "image/*"] };

/* ------------------------------------------------------------ archivos */
let base;
const abrir = () => base ??= new Promise((ok, no) => {
  const r = indexedDB.open("crown-propuestas", 1);
  r.onupgradeneeded = () => ["datos", "blobs", "ideas"].forEach(n => r.result.createObjectStore(n));
  r.onsuccess = () => ok(r.result); r.onerror = () => { base = null; no(r.error); };
});
async function con(almacenes, modo, f) {
  const t = (await abrir()).transaction(almacenes, modo), r = f(...almacenes.map(a => t.objectStore(a)));
  return new Promise((ok, no) => { t.oncomplete = () => ok(r?.result); t.onabort = t.onerror = () => no(t.error); });
}
export async function archivos() {   // {id: {video: {nombre, mb, cuando}, portada: {…}}}
  try { const out = {}; for (const d of await con(["datos"], "readonly", s => s.getAll())) (out[d.id] ??= {})[d.tipo] = d; return out; }
  catch { return {}; }
}
export async function dejar(s, tipo, archivo, antes) {
  navigator.storage?.persist?.().catch(() => {});   // pide que el teléfono no lo borre para hacer espacio
  const d = { id: s.id, tipo, nombre: archivo.name, mime: archivo.type, mb: archivo.size / 1e6, cuando: Date.now(), crudo: true, local: true, ...(antes?.nube ? { nube: antes.nube, subir: true } : {}) };   // crudo: falta comprimirlo
  await con(["datos", "blobs", "ideas"], "readwrite", (a, b, c) => { a.put(d, `${s.id}|${tipo}`); b.put(archivo, `${s.id}|${tipo}`); c.put(limpia(s), s.id); });
  return d;
}
export const leer = async (id, tipo) => { const b = await con(["blobs"], "readonly", s => s.get(`${id}|${tipo}`)); return b; };
export const anotar = d => con(["datos"], "readwrite", a => { a.put(limpia(d), `${d.id}|${d.tipo}`); });
export const cambiar = (d, blob) => con(["datos", "blobs"], "readwrite", (a, b) => { a.put(limpia(d), `${d.id}|${d.tipo}`); b.put(blob, `${d.id}|${d.tipo}`); });
export const soltar = (id, tipo, todo) => con(["datos", "blobs"], "readwrite", (a, b) => { if (todo) a.delete(`${id}|${tipo}`); b.delete(`${id}|${tipo}`); });
const limpia = s => JSON.parse(JSON.stringify(s));
export const recordar = s => con(["ideas"], "readwrite", c => { c.put(limpia(s), s.id); }).catch(() => {});   // para que siga abriendo cuando el robot la retire
export const recordadas = () => con(["ideas"], "readonly", c => c.getAll()).catch(() => []);

/* ------------------------------------------------------------ guion */
export const esGuia = p => p.x.split("\n").every(l => /^\s*(\[[^\]]*\]\s*)*$/.test(l));   // solo notas para quien graba: no se dice
export function partesDe(s, a = {}) {
  if (a.partes) return a.partes;
  if (s.partes) return s.partes;
  const g = s.guion || "", x = (g.startsWith(s.ganchos[0]) ? g.slice(s.ganchos[0].length) : g).trim();   // ideas publicadas antes de que hubiera partes
  return x ? [{ t: "Guion", m: s.muestra || "", x }] : [];
}
export const gancho = (s, a = {}) => s.ganchos[a.g || 0] || s.ganchos[0];
const fuera = (p, a) => a.no ? a.no.includes(p.t) : !!p.no;
export const dichas = (s, a = {}) => partesDe(s, a).filter(p => !fuera(p, a) && !esGuia(p));
export const guionDe = (s, a) => [gancho(s, a), ...dichas(s, a).map(p => p.x)].join("\n\n");
export const segundos = (s, a) => (guionDe(s, a).match(/[\p{L}\p{N}]+/gu) || []).length / RITMO;
const reloj = s => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")}`;

const vacios = t => (t.match(/\[[^\]]+\]/g) || []).length;
let K, S, A, urls = [];
const marcar = t => K.esc(t).replace(/\[([^\]]+)\]/g, '<mark>$1</mark>');
const mega = mb => mb >= 1000 ? `${(mb / 1000).toFixed(1).replace(".", ",")} GB` : mb >= 10 ? `${Math.round(mb)} MB` : `${Math.max(.1, mb).toFixed(1).replace(".", ",")} MB`;
const boton = (a, t, c = "") => `<button class="btn ${c}" data-id="${a}">${t}</button>`;

function cuenta() {
  const s = segundos(S, A), n = dichas(S, A).reduce((t, p) => t + vacios(p.x), vacios(gancho(S, A)));
  return { s, n, tiempo: `${reloj(Math.round(s / 5) * 5)} min`, cabe: s <= REEL ? "Cabe en un Reel, que dura hasta 3 minutos." : `Para un Reel sobran unos ${Math.ceil((s - REEL) / 5) * 5} segundos: desmarca una parte o publícalo en dos videos. En TikTok entra completo.` };
}
function parte(p, i) {
  const guia = esGuia(p), no = fuera(p, A);
  return `<li class="${guia ? "guia" : no ? "fuera" : ""}" data-i="${i}"><div class="ipCab">${guia ? `<h3>${K.esc(p.t)}</h3><span class="niv">No se dice</span>` : `<label><input type="checkbox" data-parte="${i}" ${no ? "" : "checked"}><h3>${K.esc(p.t)}</h3></label>`}</div>
    ${p.m ? `<p class="muestra"><b>Muestra</b> ${K.esc(p.m)}</p>` : ""}<p class="guion">${marcar(p.x)}</p><button class="enlaceB" data-id="editar">Editar esta parte</button></li>`;
}
const guion = () => {
  const c = cuenta();
  return `<div class="hCab"><h2>Guion completo</h2>${A.partes ? '<button class="enlaceB" data-id="original">Volver al original</button>' : ""}</div>
    <p class="nota">${c.tiempo} hablado con lo que está marcado. ${c.cabe}${c.n ? ` Lo <mark>destacado</mark> lo completas tú: ${c.n > 1 ? `son ${c.n} datos` : "es un dato"}.` : ""}</p>
    <h3 class="ipH">Primeras palabras, elige una</h3><div class="ganchos">${S.ganchos.map((g, i) => `<button class="gancho" data-id="gancho" data-n="${i}" aria-pressed="${(A.g || 0) === i}">${marcar(g)}</button>`).join("")}</div>
    <ol class="ipPartes">${partesDe(S, A).map(parte).join("")}</ol>`;
};
function esta(d) {   // en qué va: comprimiendo, subiendo o dónde quedó
  const v = N.vivo[`${d.id}|${d.tipo}`]; if (v) return `<b>${v.que}${v.p ? ` ${Math.round(v.p * 100)}%` : ""}</b><i class="avance"><i style="width:${Math.round((v.p || 0) * 100)}%"></i></i>`;
  const c = d.crudo !== false ? "Falta comprimirlo" : d.antes ? `Bajó de ${mega(d.antes)}` : d.nota || "", n = d.nube && !d.subir ? '<span class="ok">✓ En tu Drive</span>' : d.subir === false ? "Solo en este teléfono" : N.usado() ? "Falta subirlo a Drive" : "Solo en este teléfono";
  return `${n}${c ? `<small>${K.esc(c)}</small>` : ""}`;
}
function hueco(t, d) {
  const [n] = TIPOS[t];
  if (!d) return `<div class="hueco"><button class="carga" data-t="${t}" data-id="elegir"><b>Agregar ${n.toLowerCase()}</b><small>${t === "video" ? "Desde tus fotos o archivos" : "Vertical, 1080 × 1920"}</small></button>${t === "portada" ? boton("crear", "Crear portada") : ""}</div>`;
  const T = x => x.replace("data-id", `data-t="${t}" data-id`), aqui = d.local !== false;
  return `<div class="hueco"><div class="ve ${aqui ? "" : "lejos"}" ${aqui ? `data-ve="${t}"` : ""}>${aqui ? "" : "Está en tu Drive"}</div><p><b>${n}</b><small data-dato="${t}">${mega(d.mb)}</small></p><p class="esta" data-esta="${t}">${esta(d)}</p>
    <div class="btns">${aqui ? T(boton("sacar", "Guardar o compartir", "fuerte")) + (d.nube && !d.subir ? T(boton("liberar", "Liberar espacio")) : d.subir === false ? T(boton("respaldar", "Subir a Drive")) : "") : T(boton("traer", "Traer al teléfono", "fuerte")) + `<a class="btn" href="${K.esc(d.nube.link)}" target="_blank" rel="noopener">Ver en Drive</a>`}${T(boton("elegir", "Cambiar"))}${T(boton("borrar", "Borrar"))}</div></div>`;
}
const PASOS = [["", "Por grabar"], ["grabado", "Grabado"], ["subido", "Subido"]];
function material() {
  const f = K.arch()[S.id] || {}, e = K.estado(S), listo = f.video && f.portada && e !== "subido", enTel = Object.values(f).reduce((t, d) => t + (d.local === false ? 0 : d.mb), 0);
  return `<h2>Tu video y tu portada</h2><div class="seg pasos" role="group" aria-label="Estado">${PASOS.map(([v, t]) => `<button data-id="paso" data-v="${v}" aria-pressed="${e === v}">${t}</button>`).join("")}</div>
    ${listo ? '<p class="ok"><b>Listo para subir.</b> Tienes el video y la portada.</p>' : e === "subido" && enTel ? `<p class="nota">Ya lo subiste a tus redes.${enTel ? ` Estos archivos ocupan ${mega(enTel)} en el teléfono.` : ""}</p>` : ""}
    <div class="huecos">${hueco("video", f.video)}${hueco("portada", f.portada)}</div>
    ${N.conectado() ? '<p class="nota">Se comprimen y se respaldan solos en tu Drive. Deja el panel abierto hasta que aparezca «En tu Drive».</p>' : `<div class="drAviso"><p>${N.usado() ? "Google Drive está en pausa: lo nuevo no se está respaldando." : "Por ahora se guardan solo en este teléfono. Conecta tu Drive para no perderlos."}</p>${N.cliente() ? `<button class="btn" data-dr="conectar">${N.usado() ? "Reconectar" : "Conectar con Google Drive"}</button>` : '<a class="btn" href="#/sugerencias/proceso">Conectar mi Drive</a>'}</div>`}
    <h3 class="ipH">Texto para publicar</h3><p class="guion pub">${K.esc(texto())}</p>${boton("texto", "Copiar texto")}`;
}
const texto = () => `${gancho(S, A).replace(/\[([^\]]+)\]/g, "$1")}\n\n${S.etiquetas || ""}`.trim();

export function avance(d) { const e = S?.id === d.id && $(`[data-esta=${d.tipo}]`); if (e) e.innerHTML = esta(d); }
export function cambio(d) { if ($("#ipMat") && (!d || S.id === d.id)) redMat(); }
export function vista(k, s) {
  K = k; S = s; A = k.ajuste(s.id);
  const fin = s.tarde || s.hasta, r = s.resumen || [], volver = s.grupo ? ["sugerencias/sin-fecha", "Sin fecha"] : ["sugerencias", "Sugerencias"];
  return `<article class="prop" id="prop" style="--c:${k.color}"><header><p class="ipV"><a class="enlace" href="#/${k.desde || volver[0]}">‹ ${k.desde ? "Volver" : volver[1]}</a></p>
      <div class="ideaT"><span class="tag">${k.esc(k.etiqueta)}</span>${fin ? `<b class="plazo" data-hasta="${fin}">${k.falta(fin)}</b>` : s.orden ? `<b class="plazo">${s.orden} de 9</b>` : ""}</div>
      <h1>${k.esc(s.titulo)}</h1><p class="limite">${k.esc([fin && k.limite(fin), s.formato || `${s.dur} · ${s.modo}`].filter(Boolean).join(". "))}.</p>
      ${s.tarde ? `<p class="giro"><b>La fecha ya pasó, pero todavía alcanzas.</b> ${k.esc(s.giro)}</p>` : ""}</header>
    <section class="punteo"><h2>En resumen</h2>${r.length ? `<ul>${r.map(x => `<li>${k.esc(x)}</li>`).join("")}</ul>` : `<p class="nota">El punteo aparece después de la próxima vuelta del robot.</p>`}</section>
    <section class="mat" id="ipMat">${material()}</section>
    <section class="gui" id="ipGui">${guion()}</section>
    <section class="ipMas">${k.posts.length ? `<h2>Publicaciones que puedes mostrar</h2><div class="tira">${k.posts.map(k.mini).join("")}</div>` : ""}
      ${s.por?.length ? `<h2>Por qué grabarlo</h2><ul>${s.por.map(x => `<li>${k.esc(x)}</li>`).join("")}</ul>` : ""}
      ${s.partes && s.muestra ? `<h2>Ten a mano</h2><p>${k.esc(s.muestra)}</p>` : ""}${s.maquillaje ? `<h2>Maquillaje</h2><p>${k.esc(s.maquillaje)}</p>` : ""}
      ${s.fuentes?.length ? `<h2>${s.grupo ? "Datos tomados de" : "Verifica en"}</h2><ul>${s.fuentes.map(([a, u]) => `<li><a href="${k.esc(u)}" target="_blank" rel="noopener">${k.esc(a)}</a></li>`).join("")}</ul>` : ""}</section>
    ${Object.entries(TIPOS).map(([t, [n, acepta]]) => `<input type="file" hidden accept="${acepta}" data-sube="${t}" aria-label="${n}">`).join("")}
    <div class="flota"><span id="ipT">${cuenta().tiempo}</span>${boton("tele", "Grabar con el guion", "fuerte")}</div></article>`;
}
const $ = s => document.querySelector(s);
let turno = 0;
async function previas() {
  const yo = ++turno; urls.forEach(URL.revokeObjectURL); urls = [];
  const id = S.id;
  for (const t of Object.keys(TIPOS)) {
    const v = $(`[data-ve=${t}]`), b = v && await leer(id, t).catch(() => null);
    if (yo !== turno) return;
    if (!v || S.id !== id) continue;
    if (!b) { v.textContent = "No se pudo abrir"; continue; }
    const u = URL.createObjectURL(b), e = document.createElement(t === "video" ? "video" : "img"); urls.push(u);
    if (t === "video") { e.controls = e.playsInline = true; e.preload = "metadata"; e.onloadedmetadata = () => { const d = $("[data-dato=video]"); if (d && isFinite(e.duration)) d.textContent = `${reloj(Math.round(e.duration))} min · ${mega(K.arch()[id].video.mb)}`; }; }
    else e.alt = "Tu portada";
    e.src = u; v.append(e);
  }
}
const redibujar = () => { $("#ipGui").innerHTML = guion(); $("#ipT").textContent = cuenta().tiempo; };
const redMat = () => { $("#ipMat").innerHTML = material(); return previas(); };
const guardar = () => { K.ajustar(S.id, A); recordar(S); };

export function montar() {
  const r = $("#prop"); if (!r) return;
  previas();
  r.addEventListener("change", async e => {
    const x = e.target.dataset;
    if (x.parte) {
      const p = partesDe(S, A), no = new Set(A.no || p.filter(y => y.no).map(y => y.t)), t = p[x.parte].t;
      e.target.checked ? no.delete(t) : no.add(t); A.no = [...no]; guardar();
      const y = scrollY; redibujar(); scrollTo(0, y); return $(`[data-parte="${x.parte}"]`)?.focus({ preventScroll: true });
    }
    if (x.sube && e.target.files[0]) {
      const f = e.target.files[0], t = x.sube, s = S; e.target.value = "";   // los selectores no se redibujan: se puede elegir la portada mientras se guarda el video
      if (!f.type.startsWith(TIPOS[t][1].slice(0, -1))) return K.avisar(t === "video" ? "Ese archivo no es un video" : "Ese archivo no es una imagen");
      K.avisar(`Guardando ${t === "video" ? "el video" : "la portada"}`);
      try { (K.arch()[s.id] ??= {})[t] = await dejar(s, t, f, K.arch()[s.id]?.[t]); }
      catch (y) { if (!Object.keys(K.arch()[s.id] || {}).length) delete K.arch()[s.id]; return K.avisar(/quota/i.test(y?.name) ? "No queda espacio en el teléfono para guardarlo" : "Este navegador no deja guardar archivos"); }
      if (t === "video" && !K.estado(s, true)) K.paso(s, "grabado");
      K.avisar(t === "video" ? "Video guardado" : "Portada guardada");
      if (S === s && $("#ipMat")) redMat();
      N.trabajar();
    }
  });
  r.addEventListener("input", e => {
    if (!e.target.matches(".edita")) return;
    const i = +e.target.closest("li").dataset.i;
    A.partes ??= limpia(partesDe(S, A)); A.partes[i].x = e.target.value; guardar(); alto(e.target); $("#ipT").textContent = cuenta().tiempo;
  });
  r.addEventListener("click", async e => {
    const b = e.target.closest("[data-id]"); if (!b) return;
    const k = b.dataset.id, t = b.dataset.t, li = b.closest("li");
    if (k === "gancho") { A.g = +b.dataset.n; guardar(); redibujar(); $("#ipMat .pub").textContent = texto(); return; }
    if (k === "editar") {
      const i = +li.dataset.i, abierto = li.querySelector(".edita");
      if (abierto) return redibujar();
      const a = document.createElement("textarea"); a.className = "edita"; a.value = partesDe(S, A)[i].x; a.setAttribute("aria-label", `Texto de «${partesDe(S, A)[i].t}»`);
      li.querySelector(".guion").replaceWith(a); b.textContent = "Listo"; alto(a); return a.focus({ preventScroll: true });
    }
    if (k === "original") { if (!confirm("Se borran los cambios que hiciste en este guion. ¿Volver al original?")) return; delete A.partes; guardar(); return redibujar(); }
    if (k === "tele") return K.tele(S, guionDe(S, A));
    if (k === "texto") return K.copiar(texto(), "Texto copiado");
    if (k === "crear") { recordar(S); return K.portada(S); }
    if (k === "paso") { K.paso(S, b.dataset.v); recordar(S); K.avisar(b.dataset.v === "subido" ? "Bien. Uno más en tu perfil" : b.dataset.v ? "Marcado como grabado" : "Vuelve a la lista"); return redMat(); }
    if (k === "elegir") return $(`[data-sube=${t}]`).click();
    if (k === "sacar") {
      const f = await leer(S.id, t).catch(() => null), d = K.arch()[S.id][t]; if (!f) return K.avisar("No se pudo abrir el archivo");
      return K.entregar([new File([f], d.nombre || `${t}.${t === "video" ? "mp4" : "png"}`, { type: d.mime })], "Descargado");
    }
    const d = t && K.arch()[S.id]?.[t], s = S; if (!d) return;
    const esto = t === "video" ? "El video" : "La portada", sinRed = e => K.avisar(e.codigo === "permiso" || !N.conectado() ? "Reconecta Google Drive primero" : e.codigo === "distinto" ? "La copia de Drive no coincide: no se borró nada" : "Google Drive no respondió. Inténtalo otra vez");
    if (k === "respaldar") { d.subir = undefined; d.nota = ""; await anotar(d); redMat(); return N.trabajar(); }
    if (k === "traer") { b.disabled = true; try { await N.traer(d); K.avisar(`${esto} ya está en este teléfono`); } catch (e) { sinRed(e); } return S === s && redMat(); }
    if (k === "liberar") { b.disabled = true; try { await N.liberar(d); K.avisar(`${esto} queda solo en tu Drive`); } catch (e) { sinRed(e); } return S === s && redMat(); }
    if (k === "borrar") {
      if (!confirm(d.nube ? `${esto} se borra de este teléfono y pasa a la papelera de tu Drive, donde dura 30 días. ¿Borrar?` : `${esto} se borra del panel, y no hay otra copia en tu Drive. El original de tu galería no se toca. ¿Borrar?`)) return;
      if (d.nube) try { await N.papelera(d); } catch (e) { return sinRed(e); }
      delete K.arch()[s.id][t]; if (!Object.keys(K.arch()[s.id]).length) delete K.arch()[s.id]; await soltar(s.id, t, true); K.avisar("Borrado"); return S === s && redMat();
    }
  });
}
const alto = a => { a.style.height = "auto"; a.style.height = a.scrollHeight + 2 + "px"; };

/* todo lo que ya empezó: qué falta para poder subir cada video */
export function proceso(k, ideas) {
  const ar = k.arch(), xs = ideas.map(s => ({ s, f: ar[s.id] || {}, e: k.estado(s) })), mb = Object.values(ar).flatMap(f => Object.values(f)).reduce((t, d) => t + (d.local === false ? 0 : d.mb), 0);
  const viva = xs.filter(x => x.e !== "subido"), G = [
    ["Listos para subir", "Tienen video y portada.", viva.filter(x => x.f.video && x.f.portada)],
    ["Falta la portada", "El video ya está guardado.", viva.filter(x => x.f.video && !x.f.portada)],
    ["Falta guardar el video", "Los marcaste como grabados o ya tienen portada.", viva.filter(x => !x.f.video)],
    ["Subidos que todavía ocupan espacio", "Cuando estén en tu Drive, abre cada uno y toca «Liberar espacio».", xs.filter(x => x.e === "subido" && Object.values(x.f).some(d => d.local !== false))]];
  const nube = f => { const x = Object.values(f); return !x.length ? "" : x.every(d => d.nube && !d.subir) ? "En tu Drive" : N.usado() ? "Falta respaldar" : ""; };
  const fila = ({ s, f }) => `<a class="linea" href="#/idea/${k.esc(s.id)}"><span class="mPor" ${f.portada && f.portada.local !== false ? `data-mpor="${k.esc(s.id)}"` : ""}></span><div><b>${k.esc(s.titulo)}</b><small>${[f.video && `Video, ${mega(f.video.mb)}`, f.portada && "Portada", nube(f)].filter(Boolean).join(" · ") || "Sin archivos"}</small>${s.hasta && new Date(s.tarde || s.hasta) > Date.now() ? `<small><b>${k.falta(s.tarde || s.hasta)}</b></small>` : ""}</div></a>`;
  const hay = G.some(g => g[2].length);
  return `${N.cuadro()}${G.map(([t, n, g]) => g.length ? `<h2 class="bloque">${t} (${g.length})</h2><p class="nota">${n}</p><div class="lineas proc">${g.map(fila).join("")}</div>` : "").join("")}
    ${hay ? `<p class="nota" style="margin-top:20px">${mb ? `Tus archivos ocupan ${mega(mb)} en este teléfono.` : "No ocupan espacio en este teléfono."}</p>` : '<p class="vacio">Todavía no hay nada en proceso. Abre una propuesta, grábala y agrega ahí su video: aparecerá aquí con lo que le falta.</p>'}`;
}
export async function montarProceso() {
  urls.forEach(URL.revokeObjectURL); urls = [];
  for (const e of document.querySelectorAll("[data-mpor]")) { const b = await leer(e.dataset.mpor, "portada").catch(() => null); if (b) { const i = new Image(); i.alt = ""; i.src = URL.createObjectURL(b); urls.push(i.src); e.append(i); } }
}
