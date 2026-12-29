/* CROWN · panel. Lee los archivos que arma el robot (rama `data`) y guarda en el teléfono tu lista y tus marcas. */
const REPO = "javi-molin/crown";
const ORIGENES = [`https://raw.githubusercontent.com/${REPO}/data/`, "datos/"];
const POR_PAGINA = 48;
const TZ = "America/Santiago";

const $ = (s, e = document) => e.querySelector(s);
const $$ = (s, e = document) => [...e.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt()};`);
const norm = s => String(s ?? "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const num = n => n == null ? "" : n >= 1e6 ? (n / 1e6).toFixed(1).replace(/\.0$/, "").replace(".", ",") + " M" : n >= 1e4 ? Math.round(n / 1e3) + " mil" : n.toLocaleString("es-CL");
const guardado = (k, d) => { try { return JSON.parse(localStorage.getItem("crown2:" + k)) ?? d; } catch { return d; } };
const guardar = (k, v) => { try { localStorage.setItem("crown2:" + k, JSON.stringify(v)); } catch { avisar("El teléfono no tiene espacio para guardar"); } };
const NOM_RED = { instagram: "Instagram", tiktok: "TikTok", youtube: "YouTube", x: "X" };
const URL_RED = { instagram: u => `https://www.instagram.com/${u}/`, tiktok: u => `https://www.tiktok.com/@${u}`, youtube: u => `https://www.youtube.com/channel/${u}`, x: u => `https://x.com/${u}` };
const ETAPAS = [["editar", "Por editar"], ["listo", "Listo para subir"], ["publicado", "Publicado"]];

const D = { idx: null, rec: [], prensa: null, base: null, cand: {}, ed: {}, conc: {}, post: {}, ficha: {}, looks: {}, det: {}, hist: {} };
let lista = guardado("lista", {});       // {id: {p: publicación, etapa, cuando}}
let vistos = new Set(guardado("vistos", []));   // descartadas
const F = { conc: "", tipo: "", cat: "", rol: "", orden: "nuevo", edicion: "", region: "", ordenC: "pais", usadas: false, ordenL: "pais", ...guardado("filtros", {}) };
let ronda = guardado("ronda", {});         // {usuario de Instagram: cuándo abriste sus historias}
let pruebaMia = guardado("pruebas", {});  // {id de publicación: prueba que tú le asignaste, "" = ninguna}
const abiertos = new Set();               // bloques desplegados en Novedades
let pagina = 1;

/* ------------------------------------------------------------ datos */
async function traer(nombre) {
  for (const b of D.base ? [D.base] : ORIGENES) {
    try {
      const r = await fetch(`${b}${nombre}?t=${Math.floor(Date.now() / 60000)}`);
      if (r.ok) { const j = await r.json(); D.base = b; return j; }
    } catch { /* sin señal: se prueba el siguiente origen */ }
  }
  return null;
}
async function cargar() {
  const [idx, rec] = [await traer("indice.json"), await traer("recientes.json")];
  if (!idx) return false;
  const nuevo = !D.idx || D.idx.actualizado !== idx.actualizado;
  D.idx = idx; D.rec = rec?.posts ?? D.rec;
  D.cand = Object.fromEntries(idx.candidatas.map(c => [c.id, c]));
  D.ed = Object.fromEntries(idx.ediciones.map(e => [e.id, e]));
  D.conc = Object.fromEntries(idx.concursos.map(c => [c.id, c]));
  for (const p of D.rec) D.post[p.id] = p;
  if (nuevo) D.ficha = {}, D.looks = {}, D.det = {}, D.hist = {}, D.formatos = null, D.sug = null, D.venc = null, D.cal = null, D.colaT = null, D.avs = null, D.chile = null;
  pulso();
  return nuevo;
}
async function ficha(id) {
  if (!D.ficha[id]) {
    const f = await traer(`c/${id}.json`);
    if (f) { D.ficha[id] = f; for (const p of f.posts) D.post[p.id] ??= p; }
  }
  return D.ficha[id];
}
async function looksDe(ed) {
  if (!D.looks[ed]) {
    const l = await traer(`looks/${ed}.json`);
    if (l) { D.looks[ed] = l; for (const p of l.items) D.post[p.id] ??= p; }
  }
  return D.looks[ed];
}
const detalleDe = async ed => D.det[ed] ??= await traer(`concursos/${ed}.json`);   // calendario del concurso
async function historiasDe(ed, d) {
  if (!D.idx.historias?.dias[ed]?.[d]) return [];
  D.hist[ed + d] ??= (await traer(`historias/${ed}/${d}.json`))?.items;
  for (const p of D.hist[ed + d] || []) D.post[p.id] ??= p;
  return D.hist[ed + d] || [];
}
function pulso() {
  const m = (Date.now() - new Date(D.idx.actualizado)) / 60000, el = $("#pulso");
  el.innerHTML = `<span>Actualizado </span>${hace(D.idx.actualizado)}`;
  el.classList.toggle("viejo", m > 90);
}

/* ------------------------------------------------------------ ayudas */
function hace(iso) {
  const s = (Date.now() - new Date(iso)) / 1000;
  return s < 90 ? "recién" : s < 3600 ? `hace ${Math.round(s / 60)} min` : s < 86400 ? `hace ${Math.round(s / 3600)} h` : s < 86400 * 14 ? `hace ${Math.round(s / 86400)} d` : fecha(iso);
}
const fecha = (iso, o = { day: "numeric", month: "short", year: "numeric" }) => new Intl.DateTimeFormat("es-CL", { timeZone: iso.length > 10 ? TZ : "UTC", ...o }).format(new Date(iso));
function bandera(c) {
  if (/^gb[a-z]{3}$/.test(c?.iso || "")) return String.fromCodePoint(0x1F3F4, ...[...c.iso].map(x => 0xE0000 + x.charCodeAt()), 0xE007F);
  return /^[A-Z]{2}$/.test(c?.iso || "") ? String.fromCodePoint(...[...c.iso].map(x => 127397 + x.charCodeAt())) : "👑";
}
const color = ed => D.conc[D.ed[ed]?.concurso]?.color || "var(--linea)";
const foto = (x, g) => x?.web || x?.mini_web || (x?.m || g && x?.f ? D.idx.base_foto + (g && x.f || x.m) : "");   // en alta si todavía está; si ya pasó al zip, la miniatura
const conVideo = p => p.media.some(m => m.v);
const esVideo = p => p.media.some(m => m.t === "video");
const cubierta = p => foto(p.media.find(m => m.m || m.mini_web));
const duena = p => D.cand[p.quien?.[0]];
const slug = s => norm(s).replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
function dias(ed) { return ed.final ? Math.round((Date.parse(ed.final) - Date.parse(new Date().toLocaleDateString("en-CA", { timeZone: TZ }))) / 864e5) : null; }
function img(src, alt = "", carga = "lazy") { return src ? `<img src="${esc(src)}" alt="${esc(alt)}" loading="${carga}" decoding="async" onerror="this.remove()">` : ""; }
function avisar(t) { const a = $("#aviso"); a.textContent = t; a.hidden = false; clearTimeout(avisar.t); avisar.t = setTimeout(() => a.hidden = true, 2600); }
async function copiar(t, ok = "Copiado") { try { await navigator.clipboard.writeText(t); avisar(ok); } catch { prompt("Copia el texto:", t); } }
const etiqueta = s => "#" + s.normalize("NFKD").replace(/[^A-Za-z0-9]/g, "");
function credito(p) {
  const cs = (p.quien || []).map(i => D.cand[i]).filter(Boolean), e = D.ed[p.ed], k = D.conc[e?.concurso];
  const quien = cs.length === 1 ? `${bandera(cs[0])} ${cs[0].nombre}, ${k?.nombre} ${cs[0].es}` : cs.length ? cs.map(c => `${bandera(c)} ${c.nombre}`).join(" · ") : e?.nombre || "";
  const via = p.red === "youtube" ? `${p.de} (YouTube)` : "@" + p.de;
  const tags = [k && etiqueta(k.nombre), e && etiqueta(e.nombre), ...cs.slice(0, 2).map(c => etiqueta(c.es))].filter(Boolean);
  return `${quien}\n\n${esVideo(p) ? "🎥" : "📸"} ${via}\n\n${[...new Set(tags)].join(" ")}`;
}

/* ------------------------------------------------------------ mi lista */
function enLista(p, etapa) {
  if (etapa === null) delete lista[p.id];
  else lista[p.id] = { p: lista[p.id]?.p || p, etapa: etapa || "editar", cuando: new Date().toISOString() };
  guardar("lista", lista); contarLista();
}
const pendientes = () => Object.values(lista).filter(x => x.etapa !== "publicado").length;
function contarLista() { const n = $("#nLista"); if (n) n.textContent = pendientes() || ""; }
function descartar(id) { vistos.add(id); guardar("vistos", [...vistos].slice(-3000)); }

/* ------------------------------------------------------------ descargas */
function nombreArchivo(p, i, ext) {
  const c = duena(p);
  return `${c ? `${c.edicion}_${c.slug}_${slug(c.nombre)}` : `${p.ed || "general"}_${slug(p.de)}`}_${p.fecha.slice(0, 10)}_${p.id.split("_").slice(1).join("_")}_${i + 1}.${ext}`;
}
async function bajarFotos(lote) {   // [{url, nombre}]
  avisar(lote.length > 1 ? `Preparando ${lote.length} fotos` : "Preparando la foto");
  const archivos = [];
  for (const x of lote) {
    try { const r = await fetch(x.url); if (!r.ok) throw 0; archivos.push(new File([await r.blob()], x.nombre, { type: "image/jpeg" })); }
    catch { window.open(x.url, "_blank", "noopener"); }
  }
  if (archivos.length) return entregar(archivos, archivos.length > 1 ? `${archivos.length} fotos descargadas` : "Foto descargada");
}
async function entregar(archivos, listo) {
  // en el teléfono, la hoja de compartir permite guardarlas directo en Fotos
  if (matchMedia("(pointer:coarse)").matches && navigator.canShare?.({ files: archivos })) {
    try { return await navigator.share({ files: archivos }); } catch (e) { if (e.name === "AbortError") return; }
  }
  for (const f of archivos) { const a = document.createElement("a"); a.href = URL.createObjectURL(f); a.download = f.name; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 9000); }
  avisar(listo);
}
const fotosDe = p => p.media.flatMap((m, i) => m.t === "foto" && m.f ? [{ url: foto(m, true), nombre: nombreArchivo(p, i, "jpg") }] : []);

/* ------------------------------------------------------------ piezas */
function carta(p) {
  const c = duena(p), s = [];
  if (conVideo(p)) s.push('<span class="listo">▶ para descargar</span>'); else if (esVideo(p)) s.push("<span>▶ video</span>"); else if (p.media.length > 1) s.push(`<span>${p.media.length} fotos</span>`);
  if (p.imp) s.push(`<span class="sube" title="Veces que supera los me gusta habituales de la cuenta">×${String(p.imp).replace(".", ",")}</span>`);
  if (p.tipo === "historia") s.unshift("<span>Historia</span>");
  const titulo = c ? `${bandera(c)} ${c.nombre}` : p.red === "youtube" ? p.de : "@" + p.de;
  return `<article class="carta ${lista[p.id]?.etapa === "publicado" || vistos.has(p.id) ? "usada" : ""}">
    <a class="carta" href="#/p/${esc(p.id)}" data-p="${esc(p.id)}"><div class="img" style="--c:${color(p.ed)}">${c ? bandera(c) : "👑"}${img(cubierta(p))}<div class="sello">${s.join("")}</div></div>
    <b>${esc(titulo)}</b><small>${esc([NOM_RED[p.red], hace(p.fecha), p.likes && num(p.likes) + " ♥", p.vistas && num(p.vistas) + " vistas"].filter(Boolean).join(" · "))}</small></a>
    <button class="estrella" data-guardar="${esc(p.id)}" aria-pressed="${!!lista[p.id]}" aria-label="Guardar en mi lista">${lista[p.id] ? "★" : "☆"}</button></article>`;
}
function grillaPosts(ps) {
  const n = POR_PAGINA * pagina;
  return ps.length ? `<div class="grilla">${ps.slice(0, n).map(carta).join("")}</div>${ps.length > n ? '<button class="btn mas" data-mas>Ver más</button>' : ""}`
    : '<p class="vacio">No hay publicaciones con estos filtros.</p>';
}
const chip = (k, v, t, c) => `<button class="chip" data-f="${k}" data-v="${esc(v)}" aria-pressed="${F[k] === v}">${c ? `<i style="--c:${c}"></i>` : ""}${esc(t)}</button>`;
const opciones = (k, pares) => `<select data-sel="${k}" aria-label="${esc(pares[0][1])}">${pares.map(([v, t]) => `<option value="${esc(v)}" ${F[k] === v ? "selected" : ""}>${esc(t)}</option>`).join("")}</select>`;
const vigentes = () => D.idx.ediciones.filter(e => e.sigue).sort((a, b) => orden(a) - orden(b));
const orden = e => { const d = dias(e); return d == null ? 5000 : d >= 0 ? d : 1000 - d; };   // próximas primero, luego las recién pasadas
const concursosVivos = () => [...new Set(vigentes().map(e => e.concurso))].map(i => D.conc[i]);
const consulta = () => norm($("#q").value.trim());
const buscarEn = (q, ...xs) => q.split(/\s+/).every(w => norm(xs.join(" ")).includes(w));

/* ------------------------------------------------------------ vistas */
const V = {};
const TIPOS = [["", "Todo"], ["descarga", "Videos para bajar"], ["video", "Videos"], ["foto", "Fotos"]];
const hoyEn = c => new Date(Date.now() - c.madrugada * 36e5).toLocaleDateString("en-CA", { timeZone: c.zona });
const sumaDias = (iso, n) => new Date(Date.parse(iso) + n * 864e5).toISOString().slice(0, 10);
const entre = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / 864e5);
const enCurso = e => e.conc && hoyEn(e.conc) >= e.conc.inicio && hoyEn(e.conc) <= e.conc.fin;
const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;
const diaDe = iso => new Date(iso).toLocaleDateString("en-CA", { timeZone: TZ });
const mayus = t => t[0].toUpperCase() + t.slice(1);
function tituloDia(d) {
  const n = entre(d, diaDe(new Date())), largo = fecha(d, { weekday: "long", day: "numeric", month: "long" });
  return n === 0 ? `Hoy, ${largo}` : n === 1 ? `Ayer, ${largo}` : mayus(largo);
}
function deQueVa(p) {   // una línea que diga qué es: la prueba, el tema o el comienzo del texto
  const cat = D.idx.categorias.find(c => p.cats?.includes(c.id))?.nombre;
  return p.prueba || cat || (p.texto || "").replace(/[#@][^\s]+|\S*_\S*|\bmiss[a-z_.]{5,}\b|\/\/.*?\/\//gi, "").replace(/\s+/g, " ").trim().slice(0, 60) || (esVideo(p) ? "Video" : "Foto");
}
const marca = p => p.tipo === "historia" ? `<span class="${conVideo(p) ? "listo" : ""}">Historia${conVideo(p) ? " ▶ Bajar" : ""}</span>` : conVideo(p) ? '<span class="listo">▶ Bajar</span>' : esVideo(p) ? "<span>▶ Video</span>" : p.media.length > 1 ? `<span>${p.media.length} fotos</span>` : "<span>Foto</span>";
const estrella = p => `<button class="estrella" data-guardar="${esc(p.id)}" aria-pressed="${!!lista[p.id]}" aria-label="Guardar en mi lista">${lista[p.id] ? "★" : "☆"}</button>`;
const abre = p => `href="#/p/${esc(p.id)}" data-p="${esc(p.id)}"`;
function mini(p) {
  const hora = fecha(p.fecha, { hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
  return `<article class="mini ${vistos.has(p.id) || lista[p.id]?.etapa === "publicado" ? "usada" : ""}"><a ${abre(p)}><div class="img">${esVideo(p) ? "▶" : "📷"}${img(cubierta(p))}<div class="sello">${marca(p)}</div></div>
    <b>${esc(deQueVa(p))}</b><small>${esc([hora, p.likes ? num(p.likes) + " ♥" : p.vistas ? num(p.vistas) + " vistas" : ""].filter(Boolean).join(" · "))}</small></a>${estrella(p)}</article>`;
}
function persona(ps) {
  const p = ps[0], c = p.quien?.length === 1 ? duena(p) : null, vids = ps.filter(conVideo).length;
  const cuantas = plural(ps.length, "publicación", "publicaciones") + (vids ? ` · ${plural(vids, "video", "videos")} para bajar` : "");
  const cab = c ? `<a class="cab" href="#/c/${c.id}"><span class="ava">${bandera(c)}${img(foto(c.foto))}</span><span><b>${bandera(c)} ${esc(c.es)}</b><small>${esc(c.nombre)}</small><small>${cuantas}</small></span></a>`
    : `<div class="cab"><span class="ava">👑</span><span><b>${esc(p.red === "youtube" ? p.de : "@" + p.de)}</b><small>${p.rol === "candidata" ? "Varias candidatas" : p.rol === "organizacion" ? "Organización nacional" : "Cuenta oficial"} · ${NOM_RED[p.red]}</small><small>${cuantas}</small></span></div>`;
  return `<section class="persona">${cab}<div class="tira">${ps.map(mini).join("")}</div></section>`;
}
const agrupar = (xs, f) => { const m = new Map(); for (const x of xs) { const k = f(x); m.has(k) ? m.get(k).push(x) : m.set(k, [x]); } return m; };
const TOPE_PERSONAS = 3;
function porDias(ps) {
  const dias = [...agrupar(ps, p => diaDe(p.fecha))], lugar = i => !D.ed[i] ? 9999 : enCurso(D.ed[i]) ? -1 : orden(D.ed[i]);
  let n = pagina, m = 0;   // de a un día; si el día viene flojo, se suma el anterior
  while (n < dias.length && (m = dias.slice(0, n).reduce((a, x) => a + x[1].length, 0)) < 12) n++;
  return dias.slice(0, n).map(([d, xs]) => `<section class="dia"><h2 class="diaT">${esc(tituloDia(d))}</h2>${[...agrupar(xs, p => p.ed || "")].sort((a, b) => lugar(a[0]) - lugar(b[0])).map(([ed, ys]) => {
    const e = D.ed[ed], k = `${d}|${ed}`;
    // primero ellas y después las cuentas oficiales; quien publicó más recién, arriba
    const gs = [...agrupar(ys, p => p.quien?.length === 1 ? p.quien[0] : "@" + p.de)].map(x => x[1]).sort((a, b) => (a[0].quien?.length === 1 ? 0 : 1) - (b[0].quien?.length === 1 ? 0 : 1));
    const tope = TOPE_PERSONAS * (e && enCurso(e) ? 2 : 1), ver = abiertos.has(k) || gs.length === tope + 1 ? gs : gs.slice(0, tope);
    return `<section class="concurso" style="--c:${color(ed)}"><h3>${esc(e?.nombre || "Otras cuentas")}<small>${plural(ys.length, "publicación", "publicaciones")}</small></h3><div class="personas">${ver.map(persona).join("")}</div>${gs.length > ver.length ? `<button class="btn" data-abrir="${esc(k)}">Ver ${gs.length - ver.length} más de ${esc(D.conc[e?.concurso]?.corto || "otras cuentas")}</button>` : ""}</section>`;
  }).join("")}</section>`).join("") + (dias.length > n ? '<button class="btn mas" data-mas>Ver el día anterior</button>' : "");
}
function avisoConcentracion(todas) {
  return vigentes().filter(enCurso).filter(e => todas || !F.conc || e.concurso === F.conc).map(e => {
    const c = e.conc, hoy = hoyEn(c), f = dias(e), ag = (e.prox || []).filter(x => x.h >= hoy), ya = ag.filter(x => x.d <= hoy), sig = ag.find(x => x.d > hoy);
    return `<section class="encurso" style="--c:${color(e.id)}"><div><b>${esc(e.nombre)}: día ${entre(c.inicio, hoy) + 1} de la concentración</b><small>${f > 1 ? `Faltan ${f} días para la final` : f === 1 ? "La final es mañana" : "La final es hoy"}</small>
      ${!todas && ya.length ? `<p><b>Hoy:</b> ${esc(ya.map(x => x.titulo).join(", "))}</p>` : ""}${!todas && sig ? `<p><b>${entre(hoy, sig.d) === 1 ? "Mañana" : mayus(diaCorto(sig.d))}:</b> ${esc(sig.titulo)}</p>` : ""}</div>
      <div class="btns"><a class="btn fuerte" href="#/looks/${e.id}">Looks por día</a><a class="btn" href="#/historias/${e.id}">Historias</a>${todas ? "" : `<a class="btn" href="#/concursos/${e.id}">Calendario</a>`}</div></section>`;
  }).join("");
}
V.novedades = que => {
  if (que === "bajar") { F.tipo = "descarga"; F.conc = F.cat = F.rol = ""; location.replace("#/novedades"); return ""; }
  const q = consulta(), extra = [F.cat, F.rol, F.usadas, F.orden !== "nuevo"].filter(Boolean).length;
  let ps = D.rec.filter(p => (!F.conc || D.ed[p.ed]?.concurso === F.conc) && (!F.tipo || (F.tipo === "video" ? esVideo(p) : F.tipo === "descarga" ? conVideo(p) : !esVideo(p)))
    && (!F.cat || p.cats?.includes(F.cat)) && (!F.rol || (F.rol === "candidata" ? p.rol === "candidata" : p.rol !== "candidata"))
    && (F.usadas || !vistos.has(p.id) && lista[p.id]?.etapa !== "publicado")
    && (!q || buscarEn(q, p.texto, p.de, ...(p.quien || []).flatMap(i => [D.cand[i]?.nombre, D.cand[i]?.es, D.cand[i]?.pais]))));
  if (F.orden === "impulso") ps = ps.filter(p => Date.now() - new Date(p.fecha) < 14 * 864e5).sort((a, b) => (b.imp || 0) - (a.imp || 0));
  return `<h1 class="sr">Novedades</h1>${q ? "" : avisoConcentracion()}<div class="filtros">
    <div class="fila">${chip("conc", "", "Todos")}${concursosVivos().map(c => chip("conc", c.id, c.corto, c.color)).join("")}</div>
    <div class="fila"><div class="seg">${TIPOS.map(([v, t]) => chip("tipo", v, t)).join("")}</div></div>
    <details class="masf" ${extra ? "open" : ""}><summary>Más filtros${extra ? ` (${extra})` : ""}</summary><div class="filtros">${opciones("rol", [["", "De todas las cuentas"], ["candidata", "Solo de candidatas"], ["oficial", "Solo oficiales"]])}
    ${opciones("cat", [["", "Cualquier tema"], ...D.idx.categorias.map(c => [c.id, c.nombre])])}
    ${opciones("orden", [["nuevo", "Ordenar por día"], ["impulso", "Lo que más reacción genera"]])}
    <button class="chip" data-usadas aria-pressed="${F.usadas}">Mostrar usadas</button></div></details></div>${!ps.length ? '<p class="vacio">No hay publicaciones con estos filtros.</p>' : F.orden === "impulso" ? grillaPosts(ps) : porDias(ps)}`;
};

/* ------------------------------------------------------------ looks de la concentración */
const pruebasDe = p => p.id in pruebaMia ? [pruebaMia[p.id]].filter(Boolean) : p.ev || [];
const sola = p => p.quien?.length === 1 && D.cand[p.quien[0]] && !p.promo;
const diaCorto = d => fecha(d, { weekday: "short", day: "numeric", month: "short" }).replace(/\./g, "");
const rangoDias = ds => ds.length > 1 && ds[0].slice(0, 7) === ds[1].slice(0, 7) ? `${+ds[0].slice(8)} y ${diaMes(ds[1])}` : ds.map(diaMes).join(" y ");
const diaMes = d => fecha(d, { day: "numeric", month: "long" });
// la mejor imagen para representar el look: foto antes que video, y la más específica y con más reacción
const mejores = ps => [...ps].sort((a, b) => esVideo(a) - esVideo(b) || pruebasDe(a).length - pruebasDe(b).length || (b.likes || 0) - (a.likes || 0));
function look(ps, o = {}) {
  const [p, ...otros] = mejores(ps), c = duena(p), fotos = ps.reduce((n, x) => n + x.media.filter(m => m.t === "foto").length, 0), vids = ps.filter(esVideo).length;
  const L = D.looks[p.ed], evs = o.dia ? [...new Set(ps.flatMap(pruebasDe))].map(i => L.pruebas.find(x => x.id === i)?.nombre).filter(Boolean) : [];
  return `<article class="look"><a ${abre(p)}><div class="img" style="--c:${color(p.ed)}">${bandera(c)}${img(cubierta(p), `${c.nombre}, ${c.es}`)}<div class="sello">${esVideo(p) ? marca(p) : ""}</div></div>
    <b>${bandera(c)} ${esc(c.es)}</b><small>${esc(c.nombre)}</small></a>${estrella(p)}
    ${evs.length ? `<small class="cual">${esc(evs.slice(0, 2).join(", "))}</small>` : ""}
    <small>${[fotos && plural(fotos, "foto", "fotos"), vids && plural(vids, "video", "videos")].filter(Boolean).join(" · ")}</small>
    ${otros.length ? `<div class="otros">${otros.slice(0, 4).map(x => `<a ${abre(x)} aria-label="Otra publicación de ${esc(c.nombre)}">${esVideo(x) ? "▶" : "📷"}${img(cubierta(x))}</a>`).join("")}${otros.length > 4 ? `<a href="#/c/${c.id}">+${otros.length - 4}</a>` : ""}</div>` : ""}
    ${o.confirmar ? `<button class="btn chico" data-asignar="${esc(o.confirmar)}" data-ids="${esc(ps.map(x => x.id).join(" "))}">Sí, es de aquí</button>` : ""}</article>`;
}
function grillaLooks(ps, o = {}) {   // una tarjeta por candidata
  const g = [...agrupar(ps, p => p.quien[0]).values()], gusta = x => Math.max(...x.map(p => p.likes || 0));
  g.sort(F.ordenL === "likes" ? (a, b) => gusta(b) - gusta(a) : (a, b) => duena(a[0]).es.localeCompare(duena(b[0]).es, "es"));
  return { html: `<div class="grilla">${g.map(x => look(x, o)).join("")}</div>`, n: g.length, ids: new Set(g.map(x => x[0].quien[0])),
    lote: g.flatMap(x => mejores(x).flatMap(fotosDe).slice(0, 1)) };
}
const LOTE = 20;
function bajarLooks(l) {
  D.lote = l;
  return l.length ? `<div class="btns">${Array.from({ length: Math.ceil(l.length / LOTE) }, (_, i) => `<button class="btn" data-lote="${i}">Bajar ${l.length <= LOTE ? plural(l.length, "foto", "fotos") : `fotos ${i * LOTE + 1} a ${Math.min(l.length, (i + 1) * LOTE)}`}</button>`).join("")}</div>` : "";
}
V.looks = async ruta => {
  let [ed, modo, val] = ruta.split("/");
  const eds = vigentes().filter(e => e.conc && (e.conc.n || enCurso(e)));
  if (!eds.length) return '<h1>Looks</h1><p class="vacio">Cuando empiece una concentración, aquí verás los looks de cada candidata por día y por prueba.</p>';
  const e = eds.find(x => x.id === ed) || eds.find(enCurso) || eds[0], c = e.conc, L = await looksDe(e.id);
  modo = modo === "prueba" ? "prueba" : "dia";
  if (!L) return '<p class="vacio">No se pudieron cargar los looks. Revisa tu conexión e inténtalo de nuevo.</p>';
  const q = consulta(), its = L.items.filter(p => !q || buscarEn(q, p.texto, ...(p.quien || []).flatMap(i => [D.cand[i]?.nombre, D.cand[i]?.es]))), total = D.idx.candidatas.filter(x => x.edicion === e.id);
  const hoy = hoyEn(c), base = `#/looks/${e.id}`;
  const cab = `<h1 class="sr">Looks</h1><div class="fila eleg">${eds.map(x => `<a class="chip" href="#/looks/${x.id}${modo === "prueba" ? "/prueba" : ""}" ${x === e ? 'aria-current="true"' : ""}><i style="--c:${color(x.id)}"></i>${esc(D.conc[x.concurso].corto)} ${x.anio}</a>`).join("")}</div>
    <header class="lcab" style="--c:${color(e.id)}"><div><h2>${esc(e.nombre)}</h2><p>${enCurso(e) ? `Día ${entre(c.inicio, hoy) + 1} de ${entre(c.inicio, c.fin) + 1}. ` : ""}Del ${diaMes(c.inicio)} al ${diaMes(c.fin)}${c.como === "estimado" ? " (inicio estimado)" : ""}</p></div>
    <div class="seg"><a class="chip" href="${base}" ${modo === "dia" ? 'aria-current="true"' : ""}>Por día</a><a class="chip" href="${base}/prueba" ${modo === "prueba" ? 'aria-current="true"' : ""}>Por prueba</a></div></header>`;
  const ordenar = opciones("ordenL", [["pais", "Por país"], ["likes", "Más me gusta primero"]]);
  const faltan = ids => {
    const f = total.filter(x => !ids.has(x.id)).sort((a, b) => a.es.localeCompare(b.es, "es")), sin = f.filter(x => !x.redes.instagram), con = f.filter(x => x.redes.instagram);
    const enl = xs => `<p>${xs.map(x => `<a class="chip" href="#/c/${x.id}">${bandera(x)} ${esc(x.es)}</a>`).join(" ")}</p>`;
    return f.length ? `<details class="faltan"><summary>Sin look aquí: ${plural(f.length, "candidata", "candidatas")}</summary>${con.length ? `<h3>No se encontró un look en lo que publicaron</h3>${enl(con)}` : ""}${sin.length ? `<h3>Aún no tenemos su Instagram</h3><p class="nota">Si lo sabes, entra a su ficha y toca Agregar Instagram.</p>${enl(sin)}` : ""}</details>` : "";
  };
  const grupales = ps => ps.length ? `<h2 class="bloque">Del concurso y grupales</h2><div class="tira ancha">${ps.slice(0, 40).map(mini).join("")}</div>` : "";

  if (modo === "dia") {
    const fin = [hoy, sumaDias(c.fin, 1)].sort()[0], ds = Array.from({ length: Math.max(1, entre(c.inicio, fin) + 1) }, (_, i) => sumaDias(c.inicio, i));
    const cuantas = d => new Set(its.filter(p => p.dia === d && sola(p)).map(p => p.quien[0])).size;
    const d = ds.includes(val) ? val : [...ds].reverse().find(cuantas) || ds.at(-1), i = ds.indexOf(d), deHoy = its.filter(p => p.dia === d),
      xs = deHoy.concat((await historiasDe(e.id, d)).filter(p => !deHoy.some(x => x.id === p.id) && (!q || buscarEn(q, p.texto, ...(p.quien || []).flatMap(i => [D.cand[i]?.nombre, D.cand[i]?.es]))))), g = grillaLooks(xs.filter(sola), { dia: 1 });
    const oficial = ((await detalleDe(e.id))?.agenda || []).filter(x => x.tipo === "evento" && x.via !== "visto" && x.d <= d && d <= x.h).map(x => x.titulo);
    const evs = L.pruebas.map(x => [x, xs.filter(p => pruebasDe(p).includes(x.id)).length]).filter(([x, n]) => n || x.dia === d);
    return `${cab}<nav class="dias" aria-label="Días">${ds.map((x, k) => `<a href="${base}/dia/${x}" ${x === d ? 'aria-current="true"' : ""}><small>Día ${k + 1}</small><b>${esc(diaCorto(x))}</b><small>${plural(cuantas(x), "look", "looks")}</small></a>`).join("")}</nav>
      <div class="lbarra"><div><h2>${esc(mayus(fecha(d, { weekday: "long", day: "numeric", month: "long" })))}</h2>${oficial.length ? `<p class="delDia">${esc(oficial.join(" · "))}</p>` : ""}<p class="nota">${g.n} de ${total.length} candidatas con look</p></div>${ordenar}</div>
      ${evs.length ? `<div class="fila evs"><span>Ver solo:</span>${evs.map(([x, n]) => `<a class="chip" href="${base}/prueba/${x.id}">${esc(x.nombre)}${n ? ` · ${n}` : ""}</a>`).join("")}</div>` : ""}
      ${g.n ? bajarLooks(g.lote) + g.html : '<p class="vacio">Todavía no hay looks de este día.</p>'}${grupales(xs.filter(p => !sola(p)))}${faltan(g.ids)}
      <div class="btns antsig">${i > 0 ? `<a class="btn" href="${base}/dia/${ds[i - 1]}">← ${esc(diaCorto(ds[i - 1]))}</a>` : "<span></span>"}${i < ds.length - 1 ? `<a class="btn" href="${base}/dia/${ds[i + 1]}">${esc(diaCorto(ds[i + 1]))} →</a>` : ""}</div>`;
  }
  const de = x => its.filter(p => pruebasDe(p).includes(x.id)), cuando = x => x.dias[0] ? rangoDias(x.dias.slice().sort()) : x.dia ? diaMes(x.dia) : "";
  const x = L.pruebas.find(y => y.id === val);
  if (!x) {
    const con = L.pruebas.map(y => [y, de(y)]).filter(([, ps]) => ps.length).sort((a, b) => (a[0].dias[0] || "9").localeCompare(b[0].dias[0] || "9")), sin = L.pruebas.filter(y => !con.some(([z]) => z === y));
    return `${cab}${con.length ? `<div class="pruebas">${con.map(([y, ps]) => {
      const n = new Set(ps.filter(sola).map(p => p.quien[0])).size, cs = [...agrupar(ps.filter(sola), p => p.quien[0]).values()].map(z => mejores(z)[0]), fs = [...cs, ...ps.filter(p => !sola(p))].map(cubierta).filter(Boolean).slice(0, 4), k = fs.length === 3 ? 2 : fs.length;
      return `<a class="prueba" href="${base}/prueba/${y.id}"><div class="mosaico n${k}">${k ? fs.slice(0, k).map(f => `<span>${img(f)}</span>`).join("") : "📷"}</div><b>${esc(y.nombre)}</b><small>${esc(cuando(y))}</small><small>${n ? `${n} de ${total.length} candidatas` : "Solo fotos grupales"}</small></a>`;
    }).join("")}</div>` : '<p class="vacio">Todavía no hay publicaciones de ninguna prueba.</p>'}
      ${sin.length ? `<h2 class="bloque">${enCurso(e) ? "Por venir o sin publicaciones" : "Sin publicaciones encontradas"}</h2><p class="fila envuelve">${sin.map(y => `<span class="chip quieta">${esc(y.nombre)}${y.dia ? `, ${esc(diaMes(y.dia))}` : ""}</span>`).join("")}</p>` : ""}`;
  }
  const ps = de(x), g = grillaLooks(ps.filter(sola)), fuertes = new Set(x.dias.length ? x.dias.slice(0, 1) : [x.dia]);
  // mismas fechas, sin nada en el texto que diga qué prueba era: se muestran aparte para que tú confirmes
  const quizas = its.filter(p => sola(p) && fuertes.has(p.dia) && !(p.id in pruebaMia) && !p.ev?.length && !g.ids.has(p.quien[0])), h = quizas.length ? grillaLooks(quizas, { confirmar: x.id }) : null;
  return `${cab}<a class="volver" href="${base}/prueba">← Todas las pruebas</a><div class="lbarra"><div><h2>${esc(x.nombre)}</h2><p class="nota">${esc([cuando(x), `${g.n} de ${total.length} candidatas`].filter(Boolean).join(" · "))}</p></div>${ordenar}</div>
    ${g.n ? bajarLooks(g.lote) + g.html : '<p class="vacio">Todavía no hay un look individual de esta prueba.</p>'}
    ${h ? `<h2 class="bloque">Publicado ese mismo día, sin confirmar (${h.n})</h2><p class="nota">El texto no dice de qué prueba es. Si lo reconoces, confírmalo y pasará arriba.</p>${h.html}` : ""}${grupales(ps.filter(p => !sola(p)))}${faltan(new Set([...g.ids, ...(h?.ids || [])]))}`;
};
V.candidatas = () => {
  const q = consulta(), eds = vigentes();
  // sin elegir nada se abre el concurso que está en curso; al buscar, se busca en todos
  if (F.edicion !== "todas" && !eds.some(e => e.id === F.edicion)) F.edicion = "";
  const cual = F.edicion || (q ? "todas" : (eds.find(enCurso) || eds.find(e => e.n) || eds[0])?.id);
  let cs = D.idx.candidatas.filter(c => (cual === "todas" || c.edicion === cual) && (!F.region || c.region === F.region) && (!q || buscarEn(q, c.nombre, c.es, c.pais, c.ciudad, c.redes.instagram?.u)));
  const por = { pais: (a, b) => a.es.localeCompare(b.es, "es"), seg: (a, b) => (b.redes.instagram?.seg || 0) - (a.redes.instagram?.seg || 0), puesto: (a, b) => (a.puesto || 99) - (b.puesto || 99), ultimo: (a, b) => (b.ultimo || "").localeCompare(a.ultimo || "") };
  cs.sort((a, b) => !a.foto - !b.foto || (por[F.ordenC] || por.pais)(a, b));
  const n = POR_PAGINA * pagina;
  return `<h1 class="sr">Candidatas</h1><div class="filtros"><div class="fila">${[...eds.filter(e => e.n).map(e => [e.id, `${D.conc[e.concurso].corto} ${e.anio}`, D.conc[e.concurso].color]), ["todas", "Todas"]].map(([v, t, c]) => `<button class="chip" data-f="edicion" data-v="${v}" aria-pressed="${v === cual}">${c ? `<i style="--c:${c}"></i>` : ""}${esc(t)}</button>`).join("")}</div>
    <div class="fila">${opciones("region", [["", "Todas las regiones"], ...[...new Set(D.idx.candidatas.map(c => c.region).filter(Boolean))].sort().map(r => [r, r])])}
    ${opciones("ordenC", [["pais", "Por país"], ["puesto", "Por resultado"], ["seg", "Por seguidores"], ["ultimo", "Publicó más recién"]])}</div></div>
    <p class="nota">${cs.length} candidatas</p><div class="grilla">${cs.slice(0, n).map(c => `<a class="carta" href="#/c/${c.id}"><div class="img" style="--c:${color(c.edicion)}">${bandera(c)}${img(foto(c.foto), c.nombre)}<div class="sello">${c.lugar ? `<span class="sube">${esc(c.lugar)}</span>` : ""}</div></div>
    <b>${bandera(c)} ${esc(c.es)}</b><small>${esc(c.nombre)}</small><small>${esc([c.redes.instagram && "@" + c.redes.instagram.u, num(c.redes.instagram?.seg)].filter(Boolean).join(" · "))}</small></a>`).join("")}</div>${cs.length > n ? '<button class="btn mas" data-mas>Ver más</button>' : ""}${cs.length ? "" : '<p class="vacio">Ninguna candidata coincide con la búsqueda.</p>'}`;
};
V.c = async id => {
  const c = await ficha(id);
  if (!c) return '<p class="vacio">No se pudo cargar esta ficha. Revisa tu conexión e inténtalo de nuevo.</p>';
  D.colaT ??= await traer("tomas.json") || {};
  const e = D.ed[c.edicion], ig = c.redes.instagram, cats = D.idx.categorias.filter(k => c.posts.some(p => p.cats?.includes(k.id)));
  const ps = c.posts.filter(p => (!F.cat || p.cats?.includes(F.cat)) && (!F.tipo || (F.tipo === "video" ? esVideo(p) : F.tipo === "descarga" ? conVideo(p) : !esVideo(p))));
  const datos = [["Concurso", e.nombre], ["Edad", c.edad && c.edad + " años"], ["Ciudad", c.ciudad], ["Estatura", c.alto && c.alto + " cm"], ["Ocupación", c.ocupacion], ["Idiomas", c.idiomas], ["Seguidores", num(ig?.seg)], ["Organización", c.org && `<a href="${URL_RED.instagram(c.org)}" target="_blank" rel="noopener">@${esc(c.org)}</a>`, 1]].filter(x => x[1]);
  const otras = D.idx.candidatas.filter(x => x.slug === c.slug && x.id !== c.id);
  return `<a class="volver" href="#/candidatas">← Candidatas</a><section class="perfil"><div class="lado"><div class="img" style="--c:${color(c.edicion)}">${bandera(c)}${img(foto(c.foto, true), c.nombre, "eager")}</div></div><div>
    <h1>${bandera(c)} ${esc(c.nombre)}</h1><p class="nota">${esc(c.es)}${c.lugar ? ` <span class="lugar">${esc(c.lugar)}</span>` : ""}</p>
    <dl class="datos">${datos.map(([k, v, h]) => `<dt>${k}</dt><dd>${h ? v : esc(v)}</dd>`).join("")}</dl>
    <div class="btns">${Object.entries(c.redes).map(([k, r]) => `<a class="btn" href="${esc(URL_RED[k](r.u))}" target="_blank" rel="noopener">${NOM_RED[k]}${k === "youtube" ? "" : " @" + esc(r.u)}</a>`).join("")}
      ${ig ? `<a class="btn" data-historia="${esc(ig.u)}" href="${urlHistoria(ig.u)}" target="_blank" rel="noopener">Ver historias</a>` : ""}
      ${c.foto ? `<button class="btn fuerte" data-retrato="${c.id}">Descargar foto ${c.foto.tipo === "oficial" ? "oficial" : ""}</button>` : ""}
      ${D.colaT.eds?.[c.edicion] ? `<a class="btn" href="#/tomas/${c.id}">Tomas de video</a>` : ""}<button class="btn" data-copiarficha="${c.id}">Copiar ficha</button>${c.pagina_oficial ? `<a class="btn" href="${esc(c.pagina_oficial)}" target="_blank" rel="noopener">Página oficial</a>` : ""}
      <button class="btn" data-corregir="${c.id}">${ig ? "Corregir Instagram" : "Agregar Instagram"}</button></div>
    ${ig?.oculta ? '<p class="nota" style="margin-top:12px">Su cuenta es personal: Instagram solo permite archivar cuentas de creador o empresa. Ábrela desde el botón.</p>' : ""}
    ${c.foto?.tipo === "wikimedia" ? '<p class="nota" style="margin-top:12px">Foto de Wikimedia Commons: al publicarla, cita a su autor.</p>' : ""}
    ${c.bio ? `<details style="margin-top:14px"><summary>Biografía oficial</summary><p>${esc(c.bio)}</p></details>` : ""}
    ${otras.length ? `<p class="nota" style="margin-top:14px">${esc(c.es)} en otros concursos: ${otras.map(o => `<a href="#/c/${o.id}">${esc(o.nombre)} (${esc(D.conc[D.ed[o.edicion].concurso].corto)} ${D.ed[o.edicion].anio})</a>`).join(", ")}</p>` : ""}</div></section>
    <h2 class="bloque">Publicaciones (${c.posts.length})</h2><div class="filtros"><div class="fila">${chip("tipo", "", "Todo")}${chip("tipo", "video", "Videos")}${chip("tipo", "descarga", "Para descargar")}${chip("tipo", "foto", "Fotos")}</div>
    ${cats.length ? `<div class="fila">${chip("cat", "", "Todos los temas")}${cats.map(k => chip("cat", k.id, k.nombre)).join("")}</div>` : ""}</div>${grillaPosts(ps)}`;
};
/* ------------------------------------------------------------ historias */
const urlHistoria = u => `https://www.instagram.com/stories/${encodeURIComponent(u)}/`;
const vistaHoy = u => ronda[u] && diaDe(ronda[u]) === diaDe(new Date());
V.historias = async ruta => {
  const [ed, dia] = ruta.split("/"), H = D.idx.historias || { dias: {} };
  const de = e => D.idx.candidatas.filter(c => c.edicion === e.id && c.redes.instagram), eds = vigentes().filter(e => de(e).length);
  if (!eds.length) return '<h1>Historias</h1><p class="vacio">Todavía no hay candidatas con Instagram conectado.</p>';
  const e = eds.find(x => x.id === ed) || eds.find(enCurso) || eds[0], k = D.conc[e.concurso], q = consulta();
  const todas = [{ u: k.ig, t: "Cuenta oficial", s: k.nombre, ava: "👑" }, ...de(e).sort((a, b) => a.es.localeCompare(b.es, "es")).map(c => ({ u: c.redes.instagram.u, t: `${bandera(c)} ${c.es}`, s: c.nombre, ava: bandera(c), f: foto(c.foto), c }))].filter(x => !q || buscarEn(q, x.u, x.t, x.s));
  const faltan = todas.filter(x => !vistaHoy(x.u)), hechas = todas.filter(x => vistaHoy(x.u)).sort((a, b) => ronda[b.u].localeCompare(ronda[a.u])), sig = faltan[0], sin = D.idx.candidatas.filter(c => c.edicion === e.id && !c.redes.instagram).length;
  const enl = (x, cls, t) => `<a class="${cls}" data-historia="${esc(x.u)}" href="${esc(urlHistoria(x.u))}" target="_blank" rel="noopener">${t}</a>`;
  const caja = x => enl(x, `hist ${vistaHoy(x.u) ? "vista" : ""}`, `<span class="ava">${x.ava}${img(x.f)}</span><span><b>${esc(x.t)}</b><small>${esc(x.s)}</small>${vistaHoy(x.u) ? `<small>Vista ${hace(ronda[x.u])}</small>` : ""}</span>`);
  const ds = Object.keys(H.dias[e.id] || {}).sort().reverse(), d = ds.includes(dia) ? dia : ds[0];
  let guardadas = "";
  if (d) {
    const ps = (await historiasDe(e.id, d)).filter(p => !q || buscarEn(q, p.texto, p.de, ...(p.quien || []).flatMap(i => [D.cand[i]?.nombre, D.cand[i]?.es])));
    const gs = [...agrupar([...ps].sort((a, b) => b.fecha.localeCompare(a.fecha)), p => p.quien?.length === 1 ? p.quien[0] : "@" + p.de).values()];
    guardadas = `<h2 class="bloque">Guardadas por el robot</h2><nav class="dias" aria-label="Días">${ds.map(x => `<a href="#/historias/${e.id}/${x}" ${x === d ? 'aria-current="true"' : ""}><b>${esc(diaCorto(x))}</b><small>${plural(H.dias[e.id][x], "historia", "historias")}</small></a>`).join("")}</nav><div class="personas">${gs.map(persona).join("")}</div>`;
  }
  return `<h1 class="sr">Historias</h1><div class="fila eleg">${eds.map(x => `<a class="chip" href="#/historias/${x.id}" ${x === e ? 'aria-current="true"' : ""}><i style="--c:${color(x.id)}"></i>${esc(D.conc[x.concurso].corto)} ${x.anio}</a>`).join("")}</div>
    <section class="encurso" style="--c:${color(e.id)}"><div><b>${sig ? `Ronda de hoy: ${hechas.length} de ${todas.length}` : "Ronda de hoy completa"}</b><small>${sig ? "Abre la siguiente en Instagram, vuelve aquí y sigue. Queda marcada sola." : "Las historias duran 24 horas: con una ronda al día no se te pasa ninguna."}</small></div>
      <div class="btns">${sig ? enl(sig, "btn fuerte", `Ver ${esc(sig.t)}`) : ""}${hechas.length ? `<button class="btn" data-ronda="${e.id}">Empezar otra ronda</button>` : ""}</div></section>
    ${H.activas || d ? guardadas || '<p class="nota">El guardado automático está activo. Las historias aparecerán aquí después de la próxima lectura.</p>' : ""}
    ${faltan.length ? `<h2 class="bloque">Por ver (${faltan.length})</h2><div class="hists">${faltan.map(caja).join("")}</div>` : ""}${hechas.length ? `<h2 class="bloque">Vistas hoy (${hechas.length})</h2><div class="hists">${hechas.map(caja).join("")}</div>` : ""}
    ${sin ? `<p class="nota" style="margin-top:20px">Faltan ${sin} candidatas sin Instagram conectado. El robot las sigue buscando; también puedes agregarlas en <a href="#/estado">Estado</a>.</p>` : ""}
    ${H.activas ? "" : `<details style="margin-top:20px"><summary>Que el robot las guarde solo</summary><p>Instagram no entrega por su vía oficial las historias de otras cuentas. El robot puede leerlas con HikerAPI, un servicio externo que se paga por uso y que Instagram no autoriza. No usa tu cuenta ni tu contraseña, y solo lee cuentas públicas.</p>
      <ol><li>Crea una cuenta en <a href="https://hikerapi.com" target="_blank" rel="noopener">hikerapi.com</a> y copia tu clave de acceso.</li><li><a href="https://github.com/${REPO}/settings/secrets/actions/new" target="_blank" rel="noopener">Abre los secretos del repositorio</a>, escribe <b>HIKER_KEY</b> como nombre y pega la clave como valor.</li></ol><p>Desde la siguiente vuelta larga del robot (unas 6 horas como máximo), las historias quedan aquí por día y también en Looks. Las copias son públicas, como el resto del archivo.</p></details>`}`;
};

/* ------------------------------------------------------------ concursos */
const VIAS = { mano: "", oficial: "Anunciado por la cuenta oficial", afiche: "Fecha del afiche oficial", wikipedia: "Según Wikipedia", visto: "Según lo que publicaron ellas" };
function horas(x, e) {
  if (!x.cuando) return "";
  const h = z => new Date(x.cuando).toLocaleTimeString("es-CL", { timeZone: z, hour: "2-digit", minute: "2-digit", hourCycle: "h23" }), otro = diaDe(x.cuando) !== x.d;
  return `${h(TZ)} en Chile${otro ? ` (${diaCorto(diaDe(x.cuando))})` : ""}${e.conc ? ` · ${h(e.conc.zona)} en la sede` : ""}`;
}
function calendario(e, det) {
  const hoy = e.conc ? hoyEn(e.conc) : diaDe(new Date()), g = [...agrupar(det.agenda, x => x.d + x.h).values()], prox = g.findIndex(xs => xs[0].h >= hoy);
  return `<ol class="agenda" style="--c:${color(e.id)}">${g.map((xs, i) => {
    const { d, h } = xs[0], ahora = d <= hoy && hoy <= h, pasado = h < hoy, otroMes = d.slice(0, 7) !== h.slice(0, 7);
    return `<li class="${pasado ? "paso" : ""} ${ahora ? "ahora" : ""}"><div class="cuando"><small>${d === h ? esc(fecha(d, { weekday: "short" }).replace(".", "")) : "Del"}</small><b>${+d.slice(8)}${d === h ? "" : otroMes ? "" : ` al ${+h.slice(8)}`}</b><small>${esc(fecha(d, { month: "short" }).replace(".", ""))}${otroMes ? ` al ${esc(fecha(h, { day: "numeric", month: "short" }).replace(".", ""))}` : ""}</small></div>
      <div>${ahora ? '<span class="lugar">Hoy</span>' : i === prox ? '<span class="lugar">Lo próximo</span>' : ""}${xs.map(x => `<div class="evento ${x.tipo}"><b>${esc(x.titulo)}</b>${[horas(x, e), x.nota].filter(Boolean).map(t => `<small>${esc(t)}</small>`).join("")}${VIAS[x.via] || x.url ? `<small>${esc(VIAS[x.via])}${x.url ? ` <a href="${esc(x.url)}" target="_blank" rel="noopener">Ver publicación</a>` : ""}</small>` : ""}</div>`).join("")}
      ${e.conc?.n && d <= hoy && d >= e.conc.inicio ? `<a class="btn chico" href="#/looks/${e.id}/dia/${d}">Ver looks${d === h ? "" : " desde ese día"}</a>` : ""}</div></li>`;
  }).join("")}</ol>`;
}
async function concurso(id) {
  const e = D.ed[id], k = D.conc[e.concurso], det = await detalleDe(id); D.formatos ??= await traer("formatos.json");
  if (!det) return '<p class="vacio">No se pudo cargar este concurso. Revisa tu conexión e inténtalo de nuevo.</p>';
  const f = D.formatos?.[e.concurso], d = dias(e), podio = D.idx.candidatas.filter(c => c.edicion === id && c.puesto).sort((a, b) => a.puesto - b.puesto).slice(0, 6);
  return `<a class="volver" href="#/concursos">← Concursos</a><header class="lcab" style="--c:${k.color}"><div><h1>${esc(e.nombre)}</h1><p>${esc([e.final && "Final: " + fecha(e.final, { weekday: "long", day: "numeric", month: "long", year: "numeric" }), e.sede].filter(Boolean).join(" · ")) || "Sin fecha ni sede anunciadas"}</p></div>
    <div class="cuenta">${d == null ? "" : d > 1 ? `Faltan ${d} días` : d === 1 ? "Mañana" : d === 0 ? "Es hoy" : "Terminado"}</div></header>
    <div class="btns">${e.conc?.n ? `<a class="btn fuerte" href="#/looks/${id}">Looks</a>` : ""}${e.sigue && e.n ? `<button class="btn" data-ver="${id}">Candidatas</button><a class="btn" href="#/historias/${id}">Historias</a>` : ""}<a class="btn" href="${URL_RED.instagram(k.ig)}" target="_blank" rel="noopener">Instagram</a><a class="btn" href="${esc(k.web)}" target="_blank" rel="noopener">Web</a></div>
    ${f ? `<p class="resumen">${esc(f.resumen)}</p>` : ""}<div class="dosCol"><section><h2 class="bloque">Calendario</h2>${det.agenda.length ? calendario(e, det) : '<p class="nota">Aún no se anuncian fechas. Aparecerán aquí cuando el concurso las publique.</p>'}
      ${det.sin_fecha.length ? `<h3>Anunciado, sin fecha todavía</h3><p class="fila envuelve" style="margin-top:8px">${det.sin_fecha.map(x => `<span class="chip quieta">${esc(x)}</span>`).join("")}</p>` : ""}</section>
    ${f ? `<section><h2 class="bloque">Etapas</h2>${f.edicion !== e.anio ? `<p class="nota">Así fue en ${f.edicion}. El formato de ${e.anio} puede cambiar.</p>` : ""}<ol class="etapas" style="--c:${k.color}">${f.etapas.map(x => `<li><span>${esc(x.n)}</span><div><b>${esc(x.nombre)}</b>${x.que ? `<small>${esc(x.que)}</small>` : ""}</div></li>`).join("")}</ol>
      <h2 class="bloque">Pases directos</h2><dl class="pases">${f.pases.map(x => `<div><dt>${esc(x.nombre)}<span>${esc(x.a)}</span></dt><dd>${esc(x.como)}</dd></div>`).join("")}</dl>
      <h2 class="bloque">Puntajes</h2><p>${esc(f.criterios.texto)}</p>${f.criterios.lista.length ? `<ul>${f.criterios.lista.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
      ${podio.length ? `<h2 class="bloque">Resultado</h2><ol class="podio">${podio.map(c => `<li>${bandera(c)} <a href="#/c/${c.id}">${esc(c.nombre)}</a>, ${esc(c.lugar)}</li>`).join("")}</ol>` : ""}
      <details style="margin-top:24px"><summary>Fuentes</summary><ul>${f.fuentes.map(([t, u]) => `<li><a href="${esc(u)}" target="_blank" rel="noopener">${esc(t)}</a></li>`).join("")}</ul></details></section>` : ""}</div>`;
}
V.concursos = async ruta => {
  if (D.ed[ruta]) return concurso(ruta);
  const una = e => {
    const k = D.conc[e.concurso], cs = D.idx.candidatas.filter(c => c.edicion === e.id), d = dias(e), con = f => cs.filter(f).length;
    const podio = cs.filter(c => c.puesto).sort((a, b) => a.puesto - b.puesto).slice(0, 5);
    return `<article class="ed" style="--c:${k.color}"><h2>${esc(e.nombre)}</h2>
      <div class="cuenta ${d == null ? "sinf" : ""}">${d == null ? "Fecha por confirmar" : d > 1 ? `Faltan ${d} días` : d === 1 ? "Mañana" : d === 0 ? "Es hoy" : `Terminó hace ${-d} días`}</div>
      <div>${esc([e.final && fecha(e.final, { weekday: "long", day: "numeric", month: "long", year: "numeric" }), e.sede].filter(Boolean).join(" · "))}</div>
      ${podio.length ? `<ol class="podio">${podio.map(c => `<li>${bandera(c)} <a href="#/c/${c.id}">${esc(c.nombre)}</a>, ${esc(c.lugar)}</li>`).join("")}</ol>` : ""}
      ${d >= 0 && e.prox?.length > 1 ? `<ul class="podio">${e.prox.filter(x => !e.conc || x.h >= hoyEn(e.conc)).slice(0, 3).map(x => `<li><b>${esc(mayus(diaCorto(x.d)))}</b> ${esc(x.titulo)}</li>`).join("")}</ul>` : ""}
      ${cs.length ? `<small class="nota">${plural(cs.length, "candidata", "candidatas")} · ${con(c => c.foto)} con foto · ${con(c => c.redes.instagram)} con Instagram</small>` : ""}
      <div class="btns"><a class="btn fuerte" href="#/concursos/${e.id}">Fechas y formato</a>${e.n ? `<button class="btn" data-ver="${e.id}">Candidatas</button>` : ""}</div></article>`;
  };
  const v = vigentes(), prox = v.filter(e => (dias(e) ?? 1) >= 0), pas = v.filter(e => (dias(e) ?? 1) < 0);
  // los que no están en temporada: su última edición, para consultar el formato
  const otros = Object.keys(D.conc).filter(k => !v.some(e => e.concurso === k)).map(k => D.idx.ediciones.filter(e => e.concurso === k).at(-1)).filter(Boolean);
  return `<h1 class="sr">Concursos</h1><h2 class="bloque" style="margin-top:0">Próximos</h2><div class="eds">${prox.map(una).join("")}</div><h2 class="bloque">Recién terminados</h2><div class="eds">${pas.map(una).join("")}</div>
    ${otros.length ? `<h2 class="bloque">Fuera de temporada</h2><div class="lineas">${otros.map(e => `<a class="linea" href="#/concursos/${e.id}"><div><b>${esc(e.nombre)}</b><small>${esc([e.final && fecha(e.final, { day: "numeric", month: "long", year: "numeric" }), e.sede].filter(Boolean).join(" · "))}</small></div><span>Fechas y formato</span></a>`).join("")}</div>` : ""}`;
};
V.lista = () => {
  const xs = Object.values(lista).sort((a, b) => b.cuando.localeCompare(a.cuando));
  if (!xs.length) return '<h1>Mi lista</h1><p class="vacio">Toca la estrella de una publicación para guardarla aquí y seguirla hasta que la subas.</p>';
  return `<h1>Mi lista</h1><p class="nota">Se guarda solo en este dispositivo.</p>` + ETAPAS.map(([k, t]) => {
    const l = xs.filter(x => x.etapa === k);
    return `<h2 class="bloque">${t} (${l.length})</h2>${l.length ? `<div class="lineas">${l.map(({ p: g }) => {
      const p = D.post[g.id] || g, c = duena(p);
      return `<div class="linea">${img(cubierta(p))}<div><a href="#/p/${esc(p.id)}"><b>${esc(c ? `${bandera(c)} ${c.nombre}` : "@" + p.de)}</b></a><small>${esc(p.texto.slice(0, 90))}</small></div>
        <div class="btns" style="flex:0 1 auto">${descarga(p)}<button class="btn" data-credito="${esc(p.id)}">Copiar texto</button>
        <select data-etapa="${esc(p.id)}" aria-label="Etapa">${ETAPAS.map(([a, b]) => `<option value="${a}" ${a === k ? "selected" : ""}>${b}</option>`).join("")}<option value="">Quitar de la lista</option></select></div></div>`;
    }).join("")}</div>` : '<p class="nota">Nada en esta etapa.</p>'}`;
  }).join("");
};
V.noticias = async () => {
  D.prensa ??= await traer("prensa.json");
  const q = consulta(), T = [["", "Todas"], ["polemica", "Polémicas"], ["looks", "Looks"], ["resultados", "Resultados"]];
  const xs = (D.prensa?.noticias || []).filter(x => (!F.tema || x.temas.includes(F.tema)) && (!F.conc || D.ed[x.ed]?.concurso === F.conc) && (!q || buscarEn(q, x.titulo, x.medio)));
  return `<h1 class="sr">Noticias</h1><div class="filtros"><div class="fila">${chip("conc", "", "Todos")}${concursosVivos().map(c => chip("conc", c.id, c.corto, c.color)).join("")}</div>
    <div class="fila">${T.map(([v, t]) => `<button class="chip" data-f="tema" data-v="${v}" aria-pressed="${(F.tema || "") === v}">${t}</button>`).join("")}</div></div>
    ${xs.length ? `<div class="lineas">${xs.slice(0, 25 * pagina).map(x => `<a class="linea" href="${esc(x.url)}" target="_blank" rel="noopener"><div><b>${esc(x.titulo)}</b><small>${esc([x.medio, hace(x.fecha), D.ed[x.ed]?.nombre].filter(Boolean).join(" · "))}</small></div></a>`).join("")}</div>${xs.length > 25 * pagina ? '<button class="btn mas" data-mas>Ver más</button>' : ""}` : '<p class="vacio">No hay noticias con estos filtros.</p>'}`;
};
const gb = n => `${n.toLocaleString("es-CL", { maximumFractionDigits: n < 10 ? 1 : 0 })} GB`;
function espacio(x) {   // cuánto ocupa el archivo y qué tan lejos está del límite de GitHub
  if (!x) return "";
  const r = x.releases, pct = Math.min(100, x.media_gb / x.tope * 100), mal = pct >= 80;
  return `<section class="espacio"><h2>Almacenamiento</h2><p><b>${gb(x.media_gb)}</b> de ${gb(x.tope)} en fotos a la vista. <span class="${mal ? "no" : "ok"}">${x.media_gb > x.tope ? "Sobre el límite recomendado, y bajando: el robot está pasando fotos a zip" : mal ? "Cerca del límite: el robot está pasando fotos a zip" : "Hay espacio"}</span></p>
    <div class="barra"><i style="width:${pct}%"></i></div><p class="nota">Las fotos en alta de más de dos semanas pasan a un zip por candidata, que se baja desde cada publicación. Los zips y los videos van aparte y no ocupan este espacio: ${[["videos", "videos"], ["tomas", "tomas"], ["fotos", "zips de fotos"]].filter(([k]) => r[k]).map(([k, t]) => `${gb(r[k].gb)} en ${t}`).join(", ")}.</p></section>`;
}
V.estado = () => {
  const falta = vigentes().flatMap(e => D.idx.candidatas.filter(c => c.edicion === e.id && (!c.redes.instagram)));
  const mal = D.idx.informe.filter(x => !x.ok), bien = D.idx.informe.filter(x => x.ok), fuente = x => `<div class="linea"><div><b class="${x.ok ? "ok" : "no"}">${x.ok ? "Funciona" : "Falla"}</b> ${esc(x.fuente)}<small>${esc([x.detalle, x.cuando && hace(x.cuando)].filter(Boolean).join(" · "))}</small></div><b>${x.n}</b></div>`;
  return `<h1>Estado del robot</h1><p class="resumen"><b class="${mal.length ? "no" : "ok"}">${mal.length ? `${plural(mal.length, "fuente", "fuentes")} con problemas` : "Todo funciona"}</b></p><p class="nota">Última vuelta: ${fecha(D.idx.actualizado, { dateStyle: "medium", timeStyle: "short" }).replace(/\.$/, "")}. ${D.base === "datos/" ? "Mostrando los datos iniciales: el robot nuevo todavía no ha publicado." : ""}</p>
    ${mal.length ? `<div class="lineas">${mal.map(fuente).join("")}</div>` : ""}${espacio(D.idx.espacio)}
    <details><summary>Fuentes que funcionan (${bien.length})</summary><div class="lineas">${bien.map(fuente).join("")}</div></details>
    <h2 class="bloque">Sin Instagram (${falta.length})</h2><p class="nota">El robot sigue probando solo. Si ya sabes la cuenta, agrégala y la leerá en la próxima vuelta.</p>
    <div class="lineas">${falta.slice(0, 12 * pagina).map(c => `<div class="linea"><div><a href="#/c/${c.id}">${bandera(c)} ${esc(c.nombre)}</a><small>${esc(D.ed[c.edicion].nombre)} · ${esc(c.es)}</small></div><div class="btns" style="flex:0 1 auto"><a class="btn" href="https://www.google.com/search?q=${encodeURIComponent(`${c.nombre} ${D.ed[c.edicion].nombre} ${c.pais} instagram`)}" target="_blank" rel="noopener">Buscar</a><button class="btn" data-corregir="${c.id}">Agregar</button></div></div>`).join("")}</div>${falta.length > 12 * pagina ? '<button class="btn mas" data-mas>Ver más</button>' : ""}`;
};

/* ------------------------------------------------------------ sugerencias: qué grabar y hasta cuándo sirve */
const PUESTOS = { looks: ["Looks", "#5ad1e6"], calendario: ["Calendario", "#f0c75e"], tendencias: ["Tendencias", "#ff6b8b"], chile: ["Chile", "#ff8b7e"], referentes: ["Referentes", "#c7a2ff"], banco: ["Banco de ideas", "#8ed15a"] };
let hechas = guardado("hechas", {});   // {id de sugerencia: "subi" | "no"}
async function sugerencias() {
  if (!D.sug) { D.sug = await traer("sugerencias.json"); for (const p of D.sug?.posts || []) D.post[p.id] ??= p; }
  return D.sug;
}
function falta(iso) {
  const m = Math.round((new Date(iso) - Date.now()) / 6e4), h = Math.floor(m / 60);
  return m <= 0 ? "Venció" : m < 60 ? `Quedan ${m} min` : h < 24 ? `Quedan ${h} h${h < 6 && m % 60 ? ` ${m % 60} min` : ""}` : h < 48 ? "Queda 1 día" : `Quedan ${Math.floor(h / 24)} días`;
}
const apuro = iso => { const h = (new Date(iso) - Date.now()) / 36e5; return h <= 6 ? "ya" : h <= 26 ? "hoy" : ""; };
function limite(iso) {
  const n = entre(diaDe(new Date()), diaDe(iso)), hora = fecha(iso, { hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
  return `Súbelo ${n === 0 ? "hoy" : n === 1 ? "a más tardar mañana" : "a más tardar el " + fecha(iso, { weekday: "long", day: "numeric", month: "long" })}, antes de las ${hora}`;
}
/* propuestas: cada tarjeta abre su página (idea.js), con el guion, el video y la portada */
let ajustes = guardado("ideas", {});   // {id: {g: comienzo elegido, no: partes que quitaste, partes: guion que editaste}}
async function propuestas() { D.mIdea ??= await import("./idea.js"); D.arch ??= await D.mIdea.archivos(); await nube(); return D.mIdea; }
async function nube() {   // Google Drive: comprime y respalda en segundo plano (nube.js)
  if (D.nube) return D.nube;
  D.nube = await import("./nube.js");
  D.nube.iniciar({ esc, avisar, guardado, guardar, arch: () => D.arch, avance: d => D.mIdea?.avance(d), cambio: d => { if (fondo === "#/sugerencias/proceso") pintar(); else if (fondo.startsWith("#/idea/")) D.mIdea.cambio(d); },
    idea: async id => { await Promise.all([sugerencias(), atemporales(), vencidas()]); return todas().find(x => x.id === id) || (await D.mIdea.recordadas()).find(x => x.id === id); } });
  return D.nube;
}
const estado = (s, solo) => hechas[s.id] === "subi" || tanda[s.id] === "subido" ? "subido" : tanda[s.id] === "grabado" || !solo && D.arch?.[s.id]?.video ? "grabado" : "";
function paso(s, v) {
  if (v) tanda[s.id] = v; else delete tanda[s.id];
  if (s.hasta) { if (v === "subido") hechas[s.id] = "subi"; else delete hechas[s.id]; guardar("hechas", hechas); }
  guardar("tanda", tanda);
}
function insignias(s) {
  const f = D.arch?.[s.id] || {}, e = estado(s);
  return e || f.portada ? `<p class="insig">${e === "subido" ? "<b>Subido</b>" : f.video && f.portada ? "<b>Listo para subir</b>" : e ? `<b>Grabado</b>${f.portada ? "" : "<span>Falta la portada</span>"}` : "<b>Portada lista</b>"}</p>` : "";
}
const titular = s => `<a class="cubre" href="#/idea/${s.id}">${esc(s.titulo)}</a>`, primera = s => `<p class="abre">«${esc(D.mIdea.gancho(s, ajustes[s.id]))}»</p>`;
function idea(s) {
  const [t, c] = PUESTOS[s.puesto], fin = s.tarde || s.hasta, p = s.posts.map(i => D.post[i]).find(x => x && cubierta(x));
  return `<article class="idea ${apuro(fin)}" style="--c:${c}"><div class="ideaT"><span class="tag">${t}</span><b class="plazo" data-hasta="${fin}">${falta(fin)}</b></div>
    <div class="ideaC"><div><h3>${titular(s)}</h3><p class="limite">${limite(fin)}</p><p class="nota">${esc(s.formato)}</p></div>${p ? img(cubierta(p)) : ""}</div>
    ${s.tarde ? `<p class="giro"><b>Venció ${hace(s.hasta)}.</b> ${esc(s.giro)}</p>` : primera(s)}${insignias(s)}
    <div class="menores"><span class="ver" aria-hidden="true">Ver guion</span><button data-hecha="${s.id}" data-v="subi">Ya lo subí</button><button data-hecha="${s.id}" data-v="no">No me sirve</button></div></article>`;
}
const guionDe = s => D.mIdea.guionDe(s, ajustes[s.id]);
const todas = () => [...D.sug?.sugerencias || [], ...D.venc?.ideas || [], ...D.atemp?.videos || []];
V.idea = async id => {
  const [m] = await Promise.all([propuestas(), sugerencias(), atemporales(), vencidas()]), s = todas().find(x => x.id === id) || (await m.recordadas()).find(x => x.id === id);
  if (!s) return '<h1>Esta propuesta ya no está</h1><p class="vacio">El robot la retiró porque venció. <a href="#/sugerencias">Ver las de hoy</a></p>';
  const [t, c] = s.g ? [s.g.nombre, s.g.color] : PUESTOS[s.puesto];
  return m.vista({ esc, falta, limite, mini, copiar, avisar, entregar, estado, paso, etiqueta: t, color: c, desde: D.desde, arch: () => D.arch, posts: (s.posts || []).map(i => D.post[i]).filter(Boolean),
    ajuste: i => ({ ...ajustes[i] }), ajustar: (i, a) => { ajustes[i] = a; guardar("ideas", ajustes); },
    tele: (s, g) => { guardar("guion", g); guardar("guionDe", { id: s.id, titulo: s.titulo }); location.hash = "#/grabar"; },
    portada: async s => { (await import("./marca.js")).preparar(guardar, guardado, s); location.hash = "#/marca"; } }, s);
};

/* videos que no dependen de la fecha: se graban en tanda y se guardan */
let tanda = guardado("tanda", {});     // {id: "grabado" | "subido"}
async function atemporales() {
  if (!D.atemp) {
    const d = await (await fetch("assets/atemporales.json")).json(), g = Object.fromEntries(d.grupos.map(x => [x.id, x]));
    d.videos = d.videos.map(x => ({ ...x, id: "sf-" + x.id, g: g[x.grupo], etiquetas: g[x.grupo].etiquetas }));
    D.atemp = d;
  }
  return D.atemp;
}
const pestañas = (cual, n) => `<nav class="fila pest" aria-label="Tipo de sugerencia">${[["", "Grabar hoy"], ["tiempo", "Con más tiempo"], ["expirados", "Expirados"], ["sin-fecha", "Sin fecha"], ["proceso", "En proceso"]].map(([r, t], i) => `<a class="chip" href="#/sugerencias${r && "/" + r}" ${(cual || "") === r ? 'aria-current="page"' : ""}>${t} (${n[i]})</a>`).join("")}</nav>`;
function video(s) {
  return `<article class="idea" style="--c:${s.g.color}"><div class="ideaT"><span class="tag">${esc(s.g.nombre)}</span>${s.orden ? `<b class="plazo">${s.orden} de 9</b>` : ""}</div>
    <h3>${titular(s)}</h3><p class="nota">${esc(s.dur)} · ${esc(s.modo)}</p>${primera(s)}${insignias(s)}
    <div class="menores"><span class="ver" aria-hidden="true">Ver guion</span><button data-tanda="${s.id}" data-v="grabado">Ya lo grabé</button></div></article>`;
}
async function sinFecha() {
  const d = await atemporales(), de = e => d.videos.filter(s => tanda[s.id] === e), libres = d.videos.filter(s => !tanda[s.id]), grabados = de("grabado"), subidos = de("subido");
  const base = d.videos.filter(s => s.orden).sort((a, b) => a.orden - b.orden), faltan = base.filter(s => !tanda[s.id]), hay = base.length - faltan.length;
  const grupos = d.grupos.map(g => [g, libres.filter(s => s.grupo === g.id && !s.orden)]).filter(x => x[1].length);
  return `<header class="cabS"><div><h1>Videos sin fecha</h1><p>Sirven cualquier día. Grábalos en tanda para llenar el perfil antes de comentar looks. Toca uno para ver su guion completo.</p></div></header>
    ${grabados.length ? `<h2 class="bloque" style="margin-top:0">Grabados, listos para subir (${grabados.length})</h2><div class="lineas">${grabados.map(s => `<div class="linea"><div><a href="#/idea/${s.id}"><b>${esc(s.titulo)}</b></a><small>${esc(s.g.nombre)}</small></div><div class="btns" style="flex:0 1 auto"><button class="btn fuerte" data-tanda="${s.id}" data-v="subido">Ya lo subí</button><button class="btn" data-tanda="${s.id}" data-v="">Volver a grabar</button></div></div>`).join("")}</div>` : ""}
    ${faltan.length ? `<h2 class="bloque">Empieza por estos nueve</h2><p class="nota">Llenan la primera pantalla de tu perfil y mezclan todos los temas. ${hay ? `Llevas ${hay} de 9.` : "Súbelos en este orden y deja fijado el primero."}</p><p><button class="btn" data-tele-tanda>Llevar ${faltan.length > 1 ? `los ${faltan.length} guiones` : "el que falta"} al teleprompter</button></p><div class="ideas">${faltan.map(video).join("")}</div>` : ""}
    ${grupos.length > 1 ? `<h2 class="bloque">Todos los demás, por tema</h2><nav class="fila envuelve" aria-label="Ir a un tema">${grupos.map(([g, xs]) => `<button class="chip" data-ir="sf-g-${g.id}"><i style="--c:${g.color}"></i>${esc(g.nombre)} (${xs.length})</button>`).join("")}</nav>` : ""}
    ${grupos.map(([g, xs]) => `<h2 class="bloque ancla" id="sf-g-${g.id}">${esc(g.nombre)} (${xs.length})</h2><div class="ideas">${xs.map(video).join("")}</div>`).join("")}
    ${libres.length ? "" : '<p class="vacio">Grabaste todos. Pídeme más cuando quieras.</p>'}
    <p class="nota" style="margin-top:24px">Datos revisados el ${fecha(d.revisado, { day: "numeric", month: "long", year: "numeric" })}. Los conteos de coronas y las reglas cambian con cada edición: si grabas mucho después, confírmalos en las fuentes de cada guion.</p>
    ${subidos.length ? `<details><summary>Ya subidos (${subidos.length})</summary><div class="lineas">${subidos.map(s => `<div class="linea"><div><b>${esc(s.titulo)}</b></div><button class="btn" data-tanda="${s.id}" data-v="">Mostrar de nuevo</button></div>`).join("")}</div></details>` : ""}`;
}
const vivasDe = d => (d?.sugerencias || []).filter(s => new Date(s.hasta) - Date.now() > 6e4 && !hechas[s.id]);
/* Hoy: las tres más importantes y todo lo que vence antes de mañana a esta hora. El resto tiene más tiempo. */
function repartir(d) {
  const vivas = vivasDe(d), top = [];
  for (const s of vivas) if (top.length < 3 && !top.some(x => x.puesto === s.puesto)) top.push(s);
  const resto = vivas.filter(s => !top.includes(s));
  return { top, pronto: resto.filter(s => apuro(s.hasta)), luego: resto.filter(s => !apuro(s.hasta)).sort((a, b) => a.hasta.localeCompare(b.hasta)) };
}
async function vencidas() {
  if (!D.venc) { D.venc = await traer("vencidas.json") || { ideas: [], posts: [] }; for (const p of D.venc.posts) D.post[p.id] ??= p; }
  const xs = D.venc.ideas.filter(s => !hechas[s.id]), a = s => s.tarde && new Date(s.tarde) - Date.now() > 6e4;
  return { aun: xs.filter(a).sort((x, y) => x.tarde.localeCompare(y.tarde)), no: xs.filter(s => !a(s)) };
}
V.sugerencias = async cual => {
  const [d, at, ve, m] = await Promise.all([sugerencias(), atemporales(), vencidas(), propuestas()]), { top, pronto, luego } = repartir(d), libres = at.videos.filter(s => !tanda[s.id]).length;
  const aca = new Set([...Object.keys(D.arch), ...Object.keys(tanda).filter(i => tanda[i] === "grabado")]), guard = await m.recordadas(), curso = [...aca].map(i => todas().find(s => s.id === i) || guard.find(s => s.id === i)).filter(Boolean);
  const pest = pestañas(cual, [top.length + pronto.length, luego.length, ve.aun.length, libres, curso.filter(s => estado(s) !== "subido").length]);
  if (cual === "proceso") return `${pest}<header class="cabS"><div><h1>En proceso</h1><p>Lo que ya grabaste o empezaste, con lo que le falta para subirlo.</p></div></header>${m.proceso({ esc, falta, estado, arch: () => D.arch }, curso)}`;
  if (cual === "sin-fecha") return pest + await sinFecha();
  if (!d) return pest + '<h1>Sugerencias</h1><p class="vacio">El robot todavía no publica sugerencias. Aparecen después de su próxima vuelta.</p>';
  const grupo = (t, xs) => xs.length ? `<h2 class="bloque">${t} (${xs.length})</h2><div class="ideas">${xs.map(s => idea(s)).join("")}</div>` : "", n = Object.values(hechas).length;
  const marcadas = n ? `<p style="margin-top:24px"><button class="btn" data-hecha="todas">Volver a mostrar las ${n} que marqué</button></p>` : "";
  const cab = (t, p) => `${pest}<header class="cabS"><div><h1>${t}</h1><p>${p}</p></div></header>`;
  if (cual === "expirados") return `${cab("Se te pasó la fecha", "Lo de los últimos siete días que no marcaste como subido. Algunas ideas todavía sirven si las cuentas de otra forma.")}
    ${ve.aun.length ? `<h2 class="bloque" style="margin-top:0">Todavía alcanzas (${ve.aun.length})</h2><div class="ideas">${ve.aun.map(s => idea(s)).join("")}</div>` : `<p class="vacio">${ve.no.length ? "No queda nada que rescatar." : "No se te ha pasado nada."}</p>`}
    ${ve.no.length ? `<h2 class="bloque">Ya no conviene (${ve.no.length})</h2><div class="lineas">${ve.no.map(s => `<div class="linea"><div><b>${esc(s.titulo)}</b><small>Venció ${hace(s.hasta)}. ${esc(s.tarde ? "Ya pasó demasiado tiempo." : s.giro)}</small></div><button class="btn" data-hecha="${s.id}" data-v="subi">Sí lo subí</button></div>`).join("")}</div>` : ""}${marcadas}`;
  const F_ = d.formato, dur = Object.entries(F_.duracion).sort((a, b) => b[1].x - a[1].x), redes = (d.redes || []).map(i => D.post[i]).filter(Boolean);
  if (cual === "tiempo") return `${cab("Con más tiempo", "Vencen después de mañana. Sirven para adelantar trabajo.")}
    ${luego.length ? `<div class="ideas">${luego.map(s => idea(s)).join("")}</div>` : '<p class="vacio">Nada con plazo más largo por ahora.</p>'}
    <h2 class="bloque">Lo que funciona en cuentas parecidas</h2>
    ${dur.length ? `<p class="resumen">Medido en ${F_.n} videos de TikTok de concursos y farándula chilena. Rinden mejor los de <b>${dur[0][0]}</b>: ${coma(dur[0][1].x)} veces lo habitual de cada cuenta. Los de ${dur.at(-1)[0]} quedan en ${coma(dur.at(-1)[1].x)}.${F_.horas.length ? ` Los que despegan se suben sobre todo entre las ${F_.horas[0].desde} y las ${F_.horas[0].hasta} h de Chile.` : ""}</p>` : ""}
    <div class="tabla"><table><tr><th>Cuenta</th><th>Seguidores</th><th>Video típico</th><th>Ritmo</th><th>Qué tomar</th><th>Lo mejor de ahora</th></tr>${d.referentes.map(r => `<tr><td><a href="${URL_RED[r.red](r.u)}" target="_blank" rel="noopener">${esc(r.nombre)}</a><br><small>${NOM_RED[r.red]}</small></td><td>${num(r.seg)}</td><td>${num(Math.round(r.mediana))} ${r.mide === "vistas" ? "vistas" : "me gusta"}</td><td>${coma(r.semana)} por semana</td><td>${esc(r.copiar)}</td><td>${r.videos.slice(0, 2).map(v => `<a href="${esc(v.url)}" target="_blank" rel="noopener">${esc(v.t.replace(/#\S+/g, "").trim().slice(0, 60) || "Ver video")}</a> <small>(${coma(v.x)}×)</small>`).join("<br>")}</td></tr>`).join("")}</table></div>${marcadas}`;
  return `${cab("Qué grabar hoy", "Primero lo más importante, después lo que vence antes de mañana a esta hora.")}
    ${top.length ? `<div class="ideas hoy">${top.map(s => idea(s)).join("")}</div>` : '<p class="vacio">No queda nada pendiente. El robot revisa cada diez minutos.</p>'}
    ${grupo("También vencen pronto", pronto)}
    ${ve.aun.length || libres ? `<div class="lineas" style="margin-top:20px">${ve.aun.length ? `<a class="linea" href="#/sugerencias/expirados"><div><b>${ve.aun.length > 1 ? `Se te pasaron ${ve.aun.length} ideas que todavía sirven` : "Se te pasó una idea que todavía sirve"}</b><small>Con otro ángulo aún puedes subirlas</small></div><span>Rescatar</span></a>` : ""}${libres ? `<a class="linea" href="#/sugerencias/sin-fecha"><div><b>¿Nada de esto te sirve hoy?</b><small>${plural(libres, "video", "videos")} sin fecha con guion listo, para llenar el perfil</small></div><span>Ver videos</span></a>` : ""}</div>` : ""}
    <h2 class="bloque">Lo que suena ahora</h2><div class="dosCol"><section><h3>En la prensa</h3>${d.temas.length ? `<div class="lineas">${d.temas.map(t => `<details class="tema"><summary>${esc(t.tema)} ${t.chile ? "🇨🇱" : ""}<small>${plural(t.medios, "medio", "medios")} en cuatro días${t.hoy ? ` · ${t.hoy} hoy` : ""}${t.delicado ? " · tema delicado: no lo uses como contenido" : ""}</small></summary>${t.xs.map(x => `<p><a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.titulo)}</a><small>${esc(x.medio)} · ${hace(x.fecha)}</small></p>`).join("")}</details>`).join("")}</div>` : '<p class="nota">Nadie acumula titulares en varios medios estos días.</p>'}</section>
      <section><h3>En redes, sobre su propio promedio</h3>${redes.length ? `<div class="tira">${redes.map(mini).join("")}</div>` : '<p class="nota">Nada fuera de lo común en 48 horas.</p>'}</section></div>${marcadas}`;
};
const coma = x => String(x).replace(".", ",");

/* ------------------------------------------------------------ Chile */
const NIVEL = { confirmada: "Confirmada", abierta: "Lo dejó abierto", mencionada: "Rumor", finalista: "Podría repetir", descartada: "Dijo que no" };
const mesDe = f => f.length === 7 ? mayus(fecha(f + "-15", { month: "long", year: "numeric" })) : fecha(f, { day: "numeric", month: "long", year: "numeric" });
function concursoCl(k) {
  const c = D.conc[k.conc], r = k.reina, cand = r?.id && D.cand[r.id], hoy = diaDe(new Date());
  const gente = Object.keys(NIVEL).map(n => [n, k.gente.filter(g => g.nivel === n)]).filter(x => x[1].length), plegado = n => n === "finalista" || n === "descartada";
  const tit = n => n === "confirmada" ? "Candidatas confirmadas" : n === "abierta" ? "Suenan, y ellas no lo descartan" : n === "mencionada" ? "Rumores: las nombran, sin confirmar" : n === "finalista" ? "Finalistas que podrían repetir" : "Descartadas";
  return `<article class="cl" id="cl-${k.id}" style="--c:${c?.color || "#ff8b7e"}"><header><div><h2>${esc(k.nombre)}</h2><p class="${k.abierto ? "vivo" : "nota"}">${esc(k.estado)}</p></div>${k.ig ? `<a class="btn" href="${URL_RED.instagram(k.ig)}" target="_blank" rel="noopener">@${esc(k.ig)}</a>` : ""}</header>
    <p>${esc(k.resumen)}</p>
    ${r ? `<${cand ? `a href="#/c/${r.id}"` : "div"} class="reina"><span class="ava">👑${img(foto(cand?.foto))}</span><span><small>${k.id === "mcchile" ? "Representante" : "Corona actual"}</small><b>${esc(r.nombre)}</b><small>${esc(r.de)} · ${esc(r.logro)}</small></span></${cand ? "a" : "div"}>` : ""}
    ${gente.map(([n, xs]) => `${plegado(n) ? `<details><summary>${tit(n)} (${xs.length})</summary>` : `<h3>${tit(n)}</h3>`}<ul class="gente">${xs.map(g => `<li><b>${esc(g.nombre)}</b> <span class="niv ${n}" title="${esc(D.chile.niveles[n])}">${NIVEL[n]}</span>${g.titulares ? `<span class="niv">${plural(g.titulares, "titular", "titulares")} en 14 días</span>` : ""}<p>${esc(g.por)}</p><small><a href="${esc(g.url)}" target="_blank" rel="noopener">Fuente</a>, ${mesDe(g.fecha.slice(0, 10))} · <a href="https://www.google.com/search?q=${encodeURIComponent(`${g.nombre} ${k.nombre} instagram`)}" target="_blank" rel="noopener">Buscar su Instagram</a></small></li>`).join("")}</ul>${plegado(n) ? "</details>" : ""}`).join("")}
    ${k.fechas.length ? `<h3>Fechas</h3><ul class="fechas">${k.fechas.map(f => `<li class="${f.f < hoy.slice(0, f.f.length) ? "paso" : ""}"><b>${mesDe(f.f)}</b> ${esc(f.que)}${f.tipo === "estimado" ? ' <span class="niv">Estimado</span>' : ""}${f.url ? ` <a href="${esc(f.url)}" target="_blank" rel="noopener">Fuente</a>` : ""}</li>`).join("")}</ul>` : ""}
    ${k.pista ? `<p class="pista"><b>Para tu contenido.</b> ${esc(k.pista)}</p>` : ""}
    <details><summary>Cómo se elige${k.finalistas ? `, finalistas ${k.finalistas.anio}` : ""}${k.historia ? " e historial" : ""}</summary><ul>${k.como.map(x => `<li>${esc(x)}</li>`).join("")}</ul>
      ${k.finalistas ? `<p><b>Finalistas ${k.finalistas.anio}</b> (<a href="${esc(k.finalistas.url)}" target="_blank" rel="noopener">fuente</a>)</p><ul>${k.finalistas.lista.map(([a, b, p]) => `<li>${esc(a)}, ${esc(b)}${p ? ` · <b>${esc(p)}</b>` : ""}</li>`).join("")}</ul>` : ""}
      ${k.historia ? `<p><b>Coronas anteriores</b></p><ul>${k.historia.map(([a, b, p]) => `<li>${a}: ${esc(b)}${p ? `, ${esc(p)}` : ""}</li>`).join("")}</ul>` : ""}${(k.fuentes || []).map(([a, u]) => `<p><a href="${esc(u)}" target="_blank" rel="noopener">${esc(a)}</a></p>`).join("")}</details></article>`;
}
V.chile = async () => {
  D.chile ??= await traer("chile.json");
  const d = D.chile;
  if (!d) return '<h1>Chile</h1><p class="vacio">El robot todavía no publica esta sección. Aparece después de su próxima vuelta.</p>';
  for (const p of d.posts) D.post[p.id] ??= p;
  const ab = d.concursos.filter(k => k.abierto), s = (await sugerencias())?.sugerencias.filter(x => x.puesto === "chile" && new Date(x.hasta) > Date.now() && !hechas[x.id]) || [];
  return `<h1>Chile</h1><p class="nota">Quién compite, quién suena y qué viene en cada corona nacional. Fichas revisadas el ${fecha(d.revisado, { day: "numeric", month: "long" })}; titulares y publicaciones se actualizan solos.</p>
    <h2 class="sr">Se mueve ahora</h2><div class="lineas">${ab.map(k => `<a class="linea" href="#/chile" data-ir="cl-${k.id}"><div><b>${esc(k.nombre)}</b><small>${esc(k.estado)}</small></div></a>`).join("")}</div>
    ${s.length ? `<h2 class="bloque">Para grabar</h2><div class="lineas">${s.slice(0, 4).map(x => `<a class="linea" href="#/idea/${x.id}"><div><b>${esc(x.titulo)}</b><small>${falta(x.hasta)} · ${esc(x.formato)}</small></div></a>`).join("")}</div>` : ""}
    <h2 class="bloque">Coronas nacionales</h2><nav class="fila envuelve" aria-label="Ir a una corona">${d.concursos.map(k => `<button class="chip" data-ir="cl-${k.id}">${esc(k.nombre)}</button>`).join("")}</nav><div class="cls">${d.concursos.map(concursoCl).join("")}</div>
    ${d.nuevos.length ? `<h2 class="bloque">Nombres nuevos que detectó el robot</h2><p class="nota">Dos o más medios los asocian a una candidatura. Sin revisar: lee la nota antes de usarlos.</p><div class="lineas">${d.nuevos.map(x => `<a class="linea" href="${esc(x.url)}" target="_blank" rel="noopener"><div><b>${esc(x.nombre)}</b><small>${esc(x.titulo)} · ${plural(x.medios, "medio", "medios")}, ${hace(x.fecha)}</small></div></a>`).join("")}</div>` : ""}
    <h2 class="bloque">Chile en el mundo</h2><p class="nota">La representante más reciente en cada concurso internacional.</p><div class="lineas">${d.bandas.map(b => { const c = b.id && D.cand[b.id]; return `<${c ? `a href="#/c/${b.id}"` : "div"} class="linea">${c?.foto ? img(foto(c.foto)) : ""}<div><b>${esc(b.nombre)}</b><small>${esc([b.ed, b.ciudad].filter(Boolean).join(" · "))}</small></div><span>${esc(b.lugar || (b.final && b.final >= diaDe(new Date()) ? "En competencia" : "Sin puesto registrado"))}</span></${c ? "a" : "div"}>`; }).join("")}</div>
    ${d.posts.length ? `<h2 class="bloque">Publicado por los nacionales</h2><div class="tira ancha">${d.posts.slice(0, 24).map(mini).join("")}</div>` : ""}
    <h2 class="bloque">Titulares</h2>${d.noticias.length ? `<div class="lineas">${d.noticias.slice(0, 10 * pagina).map(x => `<a class="linea" href="${esc(x.url)}" target="_blank" rel="noopener"><div><b>${esc(x.titulo)}</b><small>${esc([x.medio, hace(x.fecha)].join(" · "))}</small></div></a>`).join("")}</div>${d.noticias.length > 10 * pagina ? '<button class="btn mas" data-mas>Ver más</button>' : ""}` : '<p class="nota">Sin titulares todavía.</p>'}`;
};

/* marca: la pantalla vive en marca.js y se carga al abrirla */
V.marca = async () => {
  D.marca = await import("./marca.js");
  const proxima = () => { const e = vigentes().filter(e => dias(e) >= 0 && e.final).sort((a, b) => a.final.localeCompare(b.final))[0]; return e && `${D.conc[e.concurso].nombre}, final ${fecha(e.final, { day: "numeric", month: "long" })}`; };
  return D.marca.vista({ dejar: async (id, f) => { const m = await propuestas(), s = todas().find(x => x.id === id) || (await m.recordadas()).find(x => x.id === id); (D.arch[id] ??= {}).portada = await m.dejar(s, "portada", f, D.arch[id].portada); D.nube.trabajar(); location.hash = `#/idea/${id}`; }, esc, copiar, avisar, guardar, guardado, entregar, proxima });
};

/* hoy: la portada, en hoy.js */
V.hoy = async () => {
  const [mod, mp, d, at, cal, mio, avs, cola] = await Promise.all([import("./hoy.js"), import("./miperfil.js"), sugerencias(), atemporales(), D.cal ??= traer("calendario.json"), traer("mio.json"), traer("avisos.json"), D.colaT ??= traer("tomas.json"), propuestas()]);
  const e = vigentes().find(enCurso), L = e && await looksDe(e.id), v = guardado("avisosVistos", ""), porDia = L && agrupar(L.items.filter(sola), p => p.dia), dl = porDia && [...porDia.keys()].filter(x => x <= hoyEn(e.conc)).sort().at(-1);
  return mod.vista({ esc, fecha, hace, mayus, mini, idea, falta, conVideo, dia: diaDe, hoy: () => diaDe(new Date()), ed: D.ed, conc: D.conc, rec: D.rec, ideas: repartir(d), cal, mio, cola, enCurso: e,
    looks: dl && { d: dl, n: new Set(porDia.get(dl).map(p => p.quien[0])).size }, avisos: (avs?.lista || []).filter(x => x.cuando > v && x.tipo !== "agenda" && Date.now() - new Date(x.cuando) < 3 * 864e5),
    curso: avisoConcentracion(true), lanza: mio ? mp.lanzamiento({ esc, guardado, guardar }, mio, at, tanda) : "" });
};

/* mi perfil: la pantalla vive en miperfil.js */
V.miperfil = async () => {
  const [m, mod, at] = await Promise.all([traer("mio.json"), import("./miperfil.js"), atemporales()]);
  if (!m) return '<h1>Mi perfil</h1><p class="vacio">El robot todavía no ha leído tu cuenta. Vuelve en unos 20 minutos.</p>';
  D.miperfil = mod;
  D.miVisita ??= guardado("miVisita", {});   // lo que cambió se sigue mostrando mientras no cierres el panel
  return mod.vista({ esc, num, fecha, hace, plural, guardar, dia: diaDe, hoy: () => diaDe(new Date()), base: D.idx.base_foto, repo: REPO, ultima: D.miVisita, guardado, lanza: mod.lanzamiento({ esc, guardado, guardar }, m, at, tanda, true) }, m);
};

/* calendario y avisos: agenda.js y avisos.js */
V.calendario = async () => {
  const [mod, d] = await Promise.all([import("./agenda.js"), D.cal ??= traer("calendario.json"), sugerencias()]);
  if (!d) return '<h1>Calendario</h1><p class="vacio">El robot todavía no publica el calendario. Aparece después de su próxima vuelta.</p>';
  D.agenda = mod;
  return mod.vista({ esc, fecha, plural, ed: D.ed, conc: D.conc, repo: REPO, dia: diaDe, hoy: () => diaDe(new Date()) }, d, vivasDe(D.sug));
};
V.tomas = async ruta => {
  const mod = D.tomas = await import("./tomas.js");
  return mod.vista({ esc, norm, fecha, plural, orden, bandera, color, traer, guardado, guardar, avisar, copiar, ed: D.ed, conc: D.conc, cand: D.cand, cands: D.idx.candidatas, base: D.idx.base_foto, video: D.idx.base_video, repo: REPO }, ruta);
};
V.avisos = async id => {
  const [mod, d] = await Promise.all([import("./avisos.js"), traer("avisos.json")]);
  D.avisos = mod;
  const html = await mod.vista({ esc, hace, guardado, guardar, copiar, avisar, repo: REPO }, d, id);
  D.nAvisos = $("#nAvisos").textContent = "";
  return html;
};
async function contarAvisos() {
  const xs = (await traer("avisos.json"))?.lista || [], v = guardado("avisosVistos", "");
  D.nAvisos = $("#nAvisos").textContent = xs.filter(x => x.cuando > v).length || "";
  navegar(fondo.split("/")[1]);
}

/* teleprompter y estudio del nicho */
const md = s => esc(s).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/\n/g, "<br>");
const tele = { y: 0, corre: false, t: 0 };
V.grabar = async () => {
  D.estudio ??= await (await fetch("assets/estudio.json")).json();
  tele.y = 0; tele.corre = false;
  const de = guardado("guionDe", null);
  return `<h1>Grabar</h1><div class="tele"><div id="teleTxt"></div></div><div class="filtros"><button class="btn fuerte" data-tele="ir">Iniciar</button><button class="btn" data-tele="cero">Volver al inicio</button>
    <label>Velocidad <input type="range" id="teleVel" min="10" max="140" value="${guardado("vel", 45)}"></label><label>Letra <input type="range" id="teleTam" min="20" max="72" value="${guardado("tam", 34)}"></label></div>
    <label for="guion">Guion</label><textarea id="guion">${esc(guardado("guion", "Pega aquí tu guion o trae uno desde Sugerencias."))}</textarea>
    <p class="btns">${de ? `<a class="btn" href="#/idea/${de.id}">Volver a la propuesta y agregar el video</a>` : ""}<a class="btn" href="#/sugerencias">Elegir otra propuesta</a></p>
    <h2 class="bloque">Estudio del nicho (noviembre 2026)</h2>${D.estudio.sections.map(s => `<details><summary>${esc(s.title)}</summary>${s.text ? `<p>${md(s.text)}</p>` : ""}${(s.bullets || []).map(b => `<p>${md(b)}</p>`).join("")}${s.table ? `<div class="tabla"><table><tr>${s.table.cols.map(c => `<th>${md(c)}</th>`).join("")}</tr>${s.table.rows.map(r => `<tr>${r.map(c => `<td>${md(c)}</td>`).join("")}</tr>`).join("")}</table></div>` : ""}</details>`).join("")}`;
};
function pintarTele() { const d = $("#teleTxt"); if (!d) return; d.textContent = $("#guion").value; d.style.fontSize = $("#teleTam").value + "px"; d.style.transform = `translateY(${-tele.y}px)`; }
function andarTele(t) {
  const d = $("#teleTxt"); if (!d || !tele.corre) { tele.corre = false; return; }
  tele.y += Math.min(100, t - (tele.t || t)) / 1000 * $("#teleVel").value; tele.t = t;
  d.style.transform = `translateY(${-tele.y}px)`;
  if (tele.y > d.offsetHeight) { tele.corre = false; $("[data-tele=ir]").textContent = "Iniciar"; return; }
  requestAnimationFrame(andarTele);
}

/* ------------------------------------------------------------ detalle de una publicación */
const deZip = z => { const m = z.match(/_(\d{4}-\d\d-\d\d)_a_(\d{4}-\d\d-\d\d)_/); return m ? `Fotos en alta, ${m[1] === m[2] ? diaMes(m[1]) : `del ${diaMes(m[1])} al ${diaMes(m[2])}`} (zip)` : "Fotos en alta (zip)"; };
function descarga(p) {
  const v = p.media.filter(m => m.v), f = fotosDe(p);
  return v.map((m, i) => `<a class="btn fuerte" href="${esc(D.idx.base_video + m.v)}" download>Descargar video${v.length > 1 ? " " + (i + 1) : ""}${m.mb ? ` (${String(m.mb).replace(".", ",")} MB)` : ""}</a>`).join("")
    + (f.length ? `<button class="btn ${v.length ? "" : "fuerte"}" data-fotos="${esc(p.id)}">Descargar ${f.length > 1 ? f.length + " fotos" : "foto"}</button>` : "")
    + [...new Set(p.media.map(m => m.z).filter(Boolean))].map(z => `<a class="btn ${v.length ? "" : "fuerte"}" href="${esc(D.idx.base_video + z)}" download>${deZip(z)}</a>`).join("");
}
function medio(p, m) {
  if (p.red === "youtube") return `<figure><iframe src="https://www.youtube-nocookie.com/embed/${esc(p.id.slice(3))}" allow="fullscreen; picture-in-picture" allowfullscreen title="Video de YouTube"></iframe></figure>`;
  if (p.red === "tiktok") return `<figure><iframe src="https://www.tiktok.com/player/v1/${esc(p.id.slice(3))}" allow="fullscreen" allowfullscreen title="Video de TikTok"></iframe></figure>`;
  if (m.v) return `<figure><video controls playsinline preload="metadata" poster="${esc(foto(m, true))}" src="${esc(D.idx.base_video + m.v)}"></video><figcaption hidden>Este navegador no puede reproducirlo aquí. Descárgalo o ábrelo en Instagram.</figcaption></figure>`;
  const pie = m.t !== "video" ? "" : m.omitido === "vencido" ? "La copia venció. Ábrelo en Instagram." : Date.now() - new Date(p.fecha) < 864e5 * 2 && !m.omitido ? "Archivo en camino. Mientras tanto, ábrelo en Instagram." : "Sin archivo para descargar. Ábrelo en Instagram.";
  return `<figure>${img(foto(m, true), "", "eager") || "👑"}${pie ? `<figcaption>${pie}</figcaption>` : ""}</figure>`;
}
function abrirPost(id) {
  const p = D.post[id] || lista[id]?.p, d = $("#ficha");
  if (!p) return avisar("Esa publicación ya no está disponible");
  const cs = (p.quien || []).map(i => D.cand[i]).filter(Boolean), g = lista[id];
  d.innerHTML = `<div class="cerrar"><button data-cerrar aria-label="Cerrar">✕</button></div><div class="det"><div class="medios">${p.media.map(m => medio(p, m)).join("")}</div><div class="info">
    <div><h2>${esc(cs.length === 1 ? `${bandera(cs[0])} ${cs[0].nombre}` : D.ed[p.ed]?.nombre || "@" + p.de)}</h2><small class="nota">${esc([p.red === "youtube" ? p.de : "@" + p.de, NOM_RED[p.red], fecha(p.fecha, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }), p.likes && num(p.likes) + " ♥", p.coment && num(p.coment) + " comentarios", p.vistas && num(p.vistas) + " vistas"].filter(Boolean).join(" · "))}</small></div>
    ${cs.length ? `<div class="quien">${cs.map(c => `<a class="chip" href="#/c/${c.id}">${bandera(c)} ${esc(c.es)}</a>`).join("")}</div>` : ""}
    <div class="btns">${descarga(p)}<a class="btn" href="${esc(p.url)}" target="_blank" rel="noopener">Abrir en ${NOM_RED[p.red]}</a><button class="btn" data-credito="${esc(id)}">Copiar texto con crédito</button></div>
    <div class="btns"><button class="btn" data-guardar="${esc(id)}" aria-pressed="${!!g}">${g ? "★ En mi lista" : "☆ Guardar en mi lista"}</button><button class="btn" data-descartar="${esc(id)}">No me sirve</button></div>
    ${sola(p) && D.looks[p.ed]?.items.some(x => x.id === id) ? `<label class="cualP">Prueba o evento <select data-prueba="${esc(id)}"><option value="">Ninguna</option>${D.looks[p.ed].pruebas.map(x => `<option value="${x.id}" ${pruebasDe(D.looks[p.ed].items.find(y => y.id === id))[0] === x.id ? "selected" : ""}>${esc(x.nombre)}</option>`).join("")}</select></label>` : ""}
    ${p.media.length > 1 ? `<p class="nota" style="margin:0">Desliza para ver los ${p.media.length} elementos.</p>` : ""}<p class="texto">${esc(p.texto)}</p></div></div>`;
  $$("video", d).forEach(v => v.addEventListener("error", () => v.nextElementSibling.hidden = false));
  if (!d.open) d.showModal();
  d.scrollTop = 0;
}

/* ------------------------------------------------------------ navegación */
const SECCIONES = {
  hoy: [["hoy", "Resumen"], ["calendario", "Calendario"], ["avisos", "Avisos"]],
  ideas: [["sugerencias", "Sugerencias"], ["grabar", "Teleprompter"], ["lista", "Mi lista"]],
  material: [["novedades", "Novedades"], ["looks", "Looks"], ["tomas", "Tomas"], ["historias", "Historias"]],
  concursos: [["concursos", "Fechas"], ["candidatas", "Candidatas"], ["chile", "Chile"], ["noticias", "Noticias"]],
  perfil: [["miperfil", "Mis cuentas"], ["marca", "Marca"], ["estado", "Estado"]],
};
function navegar(v) {
  v = { c: "candidatas", idea: "sugerencias" }[v] || v;
  const s = Object.keys(SECCIONES).find(k => SECCIONES[k].some(x => x[0] === v)) || "hoy";
  $$(".tabs a").forEach(a => a.dataset.sec === s ? a.setAttribute("aria-current", "true") : a.removeAttribute("aria-current"));
  $("#sub").innerHTML = SECCIONES[s].map(([k, t]) => `<a href="#/${k}" ${k === v ? 'aria-current="page"' : ""}>${t}${k === "lista" ? ` <b id="nLista">${pendientes() || ""}</b>` : k === "avisos" && D.nAvisos ? ` <b class="cta">${D.nAvisos}</b>` : ""}</a>`).join("");
}
let fondo = "#/hoy", turno = 0;
const alturas = {};   // dónde ibas en cada lista: al volver de una propuesta se retoma ahí
async function ir() {
  const h = location.hash || "#/hoy", d = $("#ficha");
  if (h.startsWith("#/p/")) { if (!$("#vista").innerHTML) await pintar(fondo); return abrirPost(decodeURIComponent(h.slice(4))); }
  if (d.open) d.close();
  const misma = h === fondo && $("#vista").innerHTML;
  if (misma) return;                       // al cerrar una publicación se conserva la posición
  const vuelve = /^#\/(idea|grabar)/.test(fondo) && !/^#\/(idea|grabar)/.test(h); alturas[fondo] = scrollY;
  if (h.startsWith("#/idea/") && !/^#\/(idea|grabar|marca)/.test(fondo)) D.desde = fondo.slice(2);
  fondo = h; pagina = 1; await pintar(h); scrollTo(0, vuelve && alturas[h] || 0);
}
async function pintar(h = fondo) {
  const [, v_, ...r] = h.split("/"), v = V[v_] ? v_ : "hoy", mio = ++turno, f = V[v];
  navegar(v);
  const html = await f(r.join("/"));
  if (mio !== turno) return;               // llegó tarde: ya se pidió otra vista
  $("#vista").innerHTML = html;
  if (v === "grabar") pintarTele();
  if (v === "idea") D.mIdea.montar();
  if (h === "#/sugerencias/proceso") D.mIdea.montarProceso();
  if (v === "marca") D.marca.montar();
  if (v === "miperfil") D.miperfil?.montar();
  if (v === "hoy" || v === "miperfil") $("#lanza")?.addEventListener("change", e => { const l = guardado("lanza", {}); l[e.target.value] = e.target.checked; guardar("lanza", l); pintar(); });
  if (v === "calendario") D.agenda?.montar();
  if (v === "avisos") D.avisos?.montar(pintar);
  if (v === "tomas") D.tomas?.montar();
  $(".dias [aria-current], .eleg [aria-current]") && $$(".dias [aria-current], .eleg [aria-current]").forEach(a => a.parentElement.scrollLeft = a.offsetLeft - a.parentElement.offsetLeft - a.parentElement.clientWidth / 2 + a.clientWidth / 2);
}
addEventListener("hashchange", ir);
$("#ficha").addEventListener("close", () => { $("#ficha").innerHTML = ""; if (location.hash.startsWith("#/p/")) history.state?.dentro ? history.back() : location.replace(fondo); });
$("#ficha").addEventListener("click", e => { if (e.target.id === "ficha") e.target.close(); });

document.addEventListener("click", e => {
  const b = e.target.closest("button,[data-p],[data-historia],[data-ir]"); if (!b) return;
  if (b.dataset.ir) e.preventDefault();
  const x = b.dataset, p = i => D.post[i] || lista[i]?.p;
  if (x.p) { e.preventDefault(); history.pushState({ dentro: 1 }, "", b.hash); return abrirPost(x.p); }
  if (x.historia) { ronda[x.historia] = new Date().toISOString(); guardar("ronda", ronda); if (fondo.startsWith("#/historias")) setTimeout(pintar, 400); return; }   // el enlace sigue su curso
  if (x.ronda) { for (const u of [D.conc[D.ed[x.ronda].concurso].ig, ...D.idx.candidatas.filter(c => c.edicion === x.ronda).map(c => c.redes.instagram?.u)]) delete ronda[u]; guardar("ronda", ronda); return pintar(); }
  if ("f" in x) { F[x.f] = x.v; guardar("filtros", F); pagina = 1; return pintar(); }
  if ("usadas" in x) { F.usadas = !F.usadas; guardar("filtros", F); return pintar(); }
  if ("mas" in x) { pagina++; return pintar(); }
  if (x.abrir) { abiertos.add(x.abrir); return pintar(); }
  if (x.lote) return bajarFotos(D.lote.slice(x.lote * LOTE, (+x.lote + 1) * LOTE));
  if (x.asignar) { for (const i of x.ids.split(" ")) pruebaMia[i] = x.asignar; guardar("pruebas", pruebaMia); avisar("Confirmado"); return pintar(); }
  if ("cerrar" in x) return $("#ficha").close();
  if (x.ver) { F.edicion = x.ver; F.ordenC = D.idx.candidatas.some(c => c.edicion === x.ver && c.puesto) ? "puesto" : "pais"; guardar("filtros", F); location.hash = "#/candidatas"; return; }
  if (x.guardar) {
    const q = p(x.guardar), on = !lista[x.guardar]; enLista(q, on ? "editar" : null);
    $$(`[data-guardar="${CSS.escape(x.guardar)}"]`).forEach(k => { k.setAttribute("aria-pressed", on); k.textContent = k.classList.contains("estrella") ? (on ? "★" : "☆") : on ? "★ En mi lista" : "☆ Guardar en mi lista"; });
    return avisar(on ? "Guardada en tu lista" : "Quitada de tu lista");
  }
  if (x.descartar) { descartar(x.descartar); $(`[data-p="${CSS.escape(x.descartar)}"]`)?.closest("article").classList.add("usada"); $("#ficha").close(); return avisar("No volverá a aparecer en Novedades"); }
  if (x.copia) return copiar(x.copia);
  if (x.dr) return D.nube.accion(x.dr);
  if (x.credito) return copiar(credito(p(x.credito)), "Texto copiado con crédito");
  if (x.fotos) return bajarFotos(fotosDe(p(x.fotos)));
  if (x.retrato) { const c = D.cand[x.retrato]; return bajarFotos([{ url: foto(c.foto, true), nombre: `${c.edicion}_${c.slug}_${slug(c.nombre)}_ficha.jpg` }]); }
  if (x.copiarficha) {
    const c = D.ficha[x.copiarficha] || D.cand[x.copiarficha];
    return copiar([`${bandera(c)} ${c.nombre}`, `${D.ed[c.edicion].nombre} · ${c.es}`, c.lugar, c.edad && `Edad: ${c.edad}`, c.ciudad && `Ciudad: ${c.ciudad}`, c.alto && `Estatura: ${c.alto} cm`, c.ocupacion && `Ocupación: ${c.ocupacion}`, c.redes.instagram && `Instagram: @${c.redes.instagram.u}`, c.redes.tiktok && `TikTok: @${c.redes.tiktok.u}`].filter(Boolean).join("\n"), "Ficha copiada");
  }
  if (x.corregir) {
    const c = D.cand[x.corregir], r = prompt(`Instagram de ${c.nombre} (solo el usuario). Escribe - si la cuenta que aparece no es de ella.`, c.redes.instagram?.u || "");
    if (r == null) return;
    const u = r.trim().replace(/^.*instagram\.com\//, "").replace(/^@/, "").replace(/[/?].*$/, "");
    if (!/^(-|[\w.]{2,30})$/.test(u)) return avisar("Ese usuario no es válido");
    open(`https://github.com/${REPO}/issues/new?title=${encodeURIComponent(`cuenta ${c.id} instagram ${u}`)}&body=${encodeURIComponent("Toca «Create» y el robot la tomará en la próxima vuelta.")}`, "_blank", "noopener");
    return;
  }
  if (x.tanda) { if (x.v) tanda[x.tanda] = x.v; else delete tanda[x.tanda]; guardar("tanda", tanda); const s = todas().find(y => y.id === x.tanda); if (x.v === "grabado" && s) D.mIdea.recordar(s); avisar(x.v === "grabado" ? "Grabado. Quedó arriba, listo para subir" : x.v === "subido" ? "Bien. Uno más en tu perfil" : "Vuelve a la lista"); return pintar(); }
  if ("teleTanda" in x) { guardar("guion", D.atemp.videos.filter(y => y.orden && !tanda[y.id]).sort((a, c) => a.orden - c.orden).map(y => `${y.orden}. ${y.titulo.toUpperCase()}\n\n${guionDe(y)}`).join("\n\n\n———\n\n\n")); guardar("guionDe", null); location.hash = "#/grabar"; return; }
  if (x.hecha) { if (x.hecha === "todas") hechas = {}; else hechas[x.hecha] = x.v; guardar("hechas", hechas); avisar(x.v === "subi" ? "Bien. Ahí va la siguiente" : "Listo"); return pintar(); }
  if (x.ir) { $("#" + x.ir)?.scrollIntoView({ behavior: "smooth", block: "start" }); return; }
  if (x.tele === "cero") { tele.y = 0; return pintarTele(); }
  if (x.tele === "ir") { tele.corre = !tele.corre; tele.t = 0; b.textContent = tele.corre ? "Pausar" : "Iniciar"; if (tele.corre) requestAnimationFrame(andarTele); }
});
document.addEventListener("change", e => {
  const x = e.target.dataset;
  if (x.sel) { F[x.sel] = e.target.value; guardar("filtros", F); pagina = 1; pintar(); }
  if (x.prueba) { pruebaMia[x.prueba] = e.target.value; guardar("pruebas", pruebaMia); avisar("Prueba actualizada"); if (fondo.startsWith("#/looks")) pintar(); }
  if (x.etapa) { enLista(D.post[x.etapa] || lista[x.etapa].p, e.target.value || null); pintar(); }
});
document.addEventListener("input", e => {
  if (e.target.id === "q") { clearTimeout(ir.t); ir.t = setTimeout(() => { pagina = 1; if (!/^#\/(novedades|candidatas|noticias|looks|historias)/.test(fondo)) location.hash = "#/candidatas"; else pintar(); }, 180); }
  if (e.target.id === "guion") { guardar("guion", e.target.value); pintarTele(); }
  if (e.target.id === "teleTam") { guardar("tam", +e.target.value); pintarTele(); }
  if (e.target.id === "teleVel") guardar("vel", +e.target.value);
});

/* ------------------------------------------------------------ inicio */
contarLista();
if (/^#(?!\/)(.*&)?(access_token|error|state)=/.test(location.hash)) await nube().then(m => m.volver());   // vuelve de pedir permiso a Google
if (await cargar()) { await ir(); propuestas().then(() => { if (D.nube.usado() || Object.keys(D.arch).length) D.nube.trabajar(); }); if (!fondo.startsWith("#/avisos")) contarAvisos(); }
else $("#vista").innerHTML = '<p class="vacio">No se pudieron cargar los datos. Revisa tu conexión y vuelve a abrir el panel.</p>';
setInterval(async () => {
  if (document.hidden || !D.idx) return;
  const hay = await cargar(); D.prensa = hay ? null : D.prensa; pulso();
  // solo se redibuja si no estás en medio de algo
  if (hay && !fondo.startsWith("#/avisos")) contarAvisos();
  if (hay && !$("#ficha").open && scrollY < 200 && /^#\/(hoy|novedades|estado|concursos|sugerencias(?!\/sin)|calendario|avisos$|chile|miperfil)/.test(fondo) && pagina === 1) pintar();
}, 120000);
setInterval(() => $$("[data-hasta]").forEach(b => { b.textContent = falta(b.dataset.hasta); if (new Date(b.dataset.hasta) < Date.now()) b.closest(".idea")?.remove(); }), 30000);
navigator.serviceWorker?.register("sw.js");
navigator.serviceWorker?.addEventListener("message", e => {   // tocaste un aviso, o acaba de llegar uno
  if (e.data?.ir) location.hash = e.data.ir;
  else if (e.data?.llego && fondo.startsWith("#/avisos")) pintar();
  else if (e.data?.llego) contarAvisos();
});
