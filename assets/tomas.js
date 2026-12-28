/* Tomas: los videos oficiales recortados por candidata, para armar rankings.
   El taller (crown/tomas) publica tomas/<edición>.json en la rama media; la cola pendiente viene en tomas.json. */
const TIPOS = { entero: "Cuerpo entero", medio: "Medio cuerpo", cerca: "Primer plano", pasarela: "Pasarela" };
const T = { ed: null, prueba: null, pais: "", modo: "todas", abierta: null };
let K, d, cola, rank;
const e = s => K.esc(s);
const mini = t => K.base + t.m;
const enlace = v => K.video + v.v;
const seg = n => `${Math.round(n)} s`;
const mb = v => v.mb ? ` · ${String(v.mb).replace(".", ",")} MB` : "";
const cand = id => K.cand[id];
const titulo = id => { const c = cand(id); return c ? `${K.bandera(c)} ${c.es}` : id.split("/")[1]; };
const clave = () => `ranking:${T.ed}:${T.prueba}`;
const deEd = () => d.items.filter(x => !x.descartada);
const seguras = () => deEd().filter(x => x.cand && x.prueba === T.prueba);
const dudosas = () => deEd().filter(x => !x.cand && x.prueba === T.prueba);
function porCandidata() {
  const m = new Map();
  for (const x of seguras()) (m.get(x.cand) || m.set(x.cand, []).get(x.cand)).push(x);
  return [...m].map(([id, xs]) => ({ id, xs, tomas: xs.flatMap(x => x.tomas) })).sort((a, b) => (cand(a.id)?.es || a.id).localeCompare(cand(b.id)?.es || b.id, "es"));
}
const pruebas = () => { const m = new Map(); for (const x of deEd()) { const p = m.get(x.prueba) || m.set(x.prueba, { id: x.prueba, nombre: x.nombre, dia: "", n: new Set() }).get(x.prueba); if (x.cand) p.n.add(x.cand); if (x.dia > p.dia) p.dia = x.dia; } return [...m.values()].sort((a, b) => b.dia.localeCompare(a.dia)); };
const cuantas = n => K.plural(n, "toma", "tomas");

function carta(g) {
  const n = rank.indexOf(g.id), t = g.tomas.find(t => t.tipo === "entero") || g.tomas[0];
  return `<article class="toma"><button class="abre" data-toma="${e(g.id)}"><span class="img" style="--c:${K.color(T.ed)}"><img src="${e(mini(t))}" alt="" loading="lazy" decoding="async"></span><b>${e(titulo(g.id))}</b><small>${e(cand(g.id)?.nombre || "")}</small><small>${cuantas(g.tomas.length)}</small></button>
    <button class="pone" data-rank="${e(g.id)}" aria-pressed="${n >= 0}" aria-label="${n >= 0 ? `Quitar a ${e(titulo(g.id))} del ranking, puesto ${n + 1}` : `Agregar a ${e(titulo(g.id))} al ranking`}">${n >= 0 ? n + 1 : "+"}</button></article>`;
}
function dudosa(x) {
  const s = x.sugerida;
  return `<article class="toma"><button class="abre" data-duda="${e(x.id)}"><span class="img"><img src="${e(mini(x.tomas[0]))}" alt="" loading="lazy" decoding="async"></span><b>${s ? `¿${e(titulo(s))}?` : "Sin nombre"}</b><small>${e(x.motivo)}</small></button></article>`;
}
function ranking() {
  if (!rank.length) return `<div class="vacio"><p>Tu ranking está vacío. En la lista de candidatas, toca + sobre cada una en el orden que quieras: la primera que toques queda en el puesto 1.</p><button class="btn" data-modo="todas">Ir a las candidatas</button></div>`;
  const g = Object.fromEntries(porCandidata().map(x => [x.id, x]));
  return `<ol class="rank">${rank.map((id, i) => {
    const x = g[id], v = x && mejor(x);
    return `<li><b class="pos">${i + 1}</b>${x ? `<button class="chica" data-toma="${e(id)}" aria-label="Ver las tomas de ${e(titulo(id))}"><img src="${e(mini(x.tomas[0]))}" alt=""></button>` : ""}<div><b>${e(titulo(id))}</b><small>${e(cand(id)?.nombre || "")}</small>${v ? `<a href="${e(enlace(v))}" download>Descargar (${seg(v.dur)})</a>` : "<small>Sin tomas en esta prueba</small>"}</div>
      <span class="mueve"><button data-sube="${i}" ${i ? "" : "disabled"} aria-label="Subir a ${e(titulo(id))}">↑</button><button data-baja="${i}" ${i < rank.length - 1 ? "" : "disabled"} aria-label="Bajar a ${e(titulo(id))}">↓</button><button data-rank="${e(id)}" aria-label="Quitar a ${e(titulo(id))}">✕</button></span></li>`;
  }).join("")}</ol>
  <div class="btns"><button class="btn fuerte" data-todas>Descargar ${rank.length > 1 ? `los ${rank.length} videos` : "el video"}</button><button class="btn" data-texto>Copiar texto con créditos</button><button class="btn" data-vaciar>Vaciar</button></div>
  <p class="nota" style="margin-top:12px">Se descargan del último puesto al primero, en el orden de la cuenta regresiva. Si tu teléfono solo baja uno, usa el enlace de cada puesto.</p>`;
}
const mejor = g => g.xs.find(x => x.todo)?.todo || g.tomas[0];

function transmisiones() {
  const xs = (cola?.transmisiones || []).filter(x => x.ed === T.ed); if (!xs.length) return "";
  return `<details class="trans"><summary>Transmisiones completas (${xs.length})</summary><p class="nota">El robot recorre el programa entero, reconoce a cada candidata y deja sus tomas en esta página. YouTube a veces le pide iniciar sesión y no lo deja: si pasa, el robot lo dice en el mismo pedido. En ese caso, sube el archivo a Google Drive, compártelo con «cualquier persona con el enlace» y pégalo aquí. Ese enlace queda a la vista en GitHub, así que borra el archivo cuando termine.</p>
    ${xs.map(x => `<form class="linea" data-trans="${e(x.prueba)}"><div><b>${e(x.titulo)}</b><small>${e(x.nombre)} · ${e(K.fecha(x.fecha, { day: "numeric", month: "short" }))} · <a href="${e(x.url)}" target="_blank" rel="noopener">Ver en YouTube</a></small>
      <span class="pega"><input type="url" required placeholder="Enlace al archivo" aria-label="Enlace al archivo de ${e(x.titulo)}"><button class="btn">Recortar</button></span><button type="button" class="btn" data-yt="${e(x.url)}">Intentar con YouTube</button></div></form>`).join("")}</details>`;
}
function cuerpo() {
  const ps = pruebas(); if (!ps.length) return "";
  if (!ps.some(p => p.id === T.prueba)) T.prueba = ps[0].id;
  rank = K.guardado(clave(), []);
  const q = K.norm(T.pais), gs = porCandidata(), ver = gs.filter(g => !q || K.norm(`${cand(g.id)?.es} ${cand(g.id)?.nombre} ${cand(g.id)?.pais || ""} ${g.id}`).includes(q)), dd = dudosas();
  if (T.modo === "dudas" && !dd.length) T.modo = "todas";
  const modo = (k, t) => `<button class="chip" data-modo="${k}" aria-pressed="${T.modo === k}">${t}</button>`;
  return `<div class="fila" role="group" aria-label="Prueba">${ps.map(p => `<button class="chip" data-pr="${e(p.id)}" aria-pressed="${p.id === T.prueba}">${e(p.nombre)} (${p.n.size})</button>`).join("")}</div>
    <div class="fila tmodo" role="group" aria-label="Qué ver">${modo("todas", "Candidatas")}${modo("ranking", `Mi ranking${rank.length ? ` (${rank.length})` : ""}`)}${dd.length ? modo("dudas", `Por revisar (${dd.length})`) : ""}</div>
    ${T.modo === "ranking" ? ranking() : T.modo === "dudas" ? `<p class="nota">El robot no está seguro de quién es. Abre cada una y dile el nombre correcto, o descártala.</p><div class="tomas">${dd.map(dudosa).join("")}</div>`
      : `<input id="tq" type="search" placeholder="Filtrar por país o nombre" aria-label="Filtrar por país o nombre" value="${e(T.pais)}"><div class="tomas">${ver.map(carta).join("") || '<p class="vacio">Ninguna candidata coincide.</p>'}</div>`}
    ${T.modo === "todas" && rank.length ? `<div class="flota"><span><b>${rank.length}</b> en tu ranking</span><button class="btn fuerte" data-modo="ranking">Ver ranking</button></div>` : ""}`;
}

/* ------------------------------------------------------------ detalle */
function abrir(xs, id) {
  const f = document.getElementById("ficha"), ts = [...xs.flatMap(x => [...x.todo ? [{ ...x.todo, tipo: "todo", m: x.tomas[0].m, x }] : [], ...x.tomas.map(t => ({ ...t, x }))])];
  const cuenta = {}, nom = t => { if (t.tipo === "todo") return "Todo junto"; const n = cuenta[t.tipo] = (cuenta[t.tipo] || 0) + 1; return TIPOS[t.tipo] + (n > 1 ? ` ${n}` : ""); };
  const x = xs[0], n = id ? rank.indexOf(id) : -1, eds = K.cands.filter(c => c.edicion === T.ed).sort((a, b) => a.es.localeCompare(b.es, "es")), elegida = id || x.sugerida;
  T.abierta = { xs, ts, id };
  f.innerHTML = `<div class="cerrar"><button data-cerrar aria-label="Cerrar">✕</button></div><div class="det"><div class="medios"><figure><video id="tv" controls playsinline preload="metadata"></video><figcaption hidden>No se pudo reproducir aquí. Descárgalo.</figcaption></figure></div><div class="info">
    <div><h2>${id ? `${e(titulo(id))}` : x.sugerida ? `¿${e(titulo(x.sugerida))}?` : "Sin nombre"}</h2><small class="nota">${e([cand(id || x.sugerida)?.nombre, x.nombre].filter(Boolean).join(" · "))}</small></div>
    <div class="partes" role="group" aria-label="Tomas">${ts.map((t, i) => `<button class="chip" data-parte="${i}">${nom(t)} · ${seg(t.dur)}</button>`).join("")}</div>
    <div class="btns"><a class="btn fuerte" id="tdesc" download></a>${id ? `<button class="btn" data-rank="${e(id)}">${n >= 0 ? `Quitar del ranking (puesto ${n + 1})` : "Agregar al ranking"}</button>` : ""}${xs.some(y => y.url) ? `<a class="btn" href="${e(xs.find(y => y.url).url)}" target="_blank" rel="noopener">Ver el original</a>` : ""}</div>
    <p class="nota">Cómo se confirmó: ${e(xs.map(y => y.motivo.toLowerCase()).filter((y, i, a) => a.indexOf(y) === i).join("; "))}.</p>
    <details ${id ? "" : "open"}><summary>${id ? "No es ella" : "Decir quién es"}</summary><p class="nota">Se abre GitHub: toca <b>Create</b> y el cambio aparece en unos minutos.</p><div class="btns"><select id="tquien" aria-label="Candidata correcta"><option value="">Elige a la correcta</option>${eds.map(c => `<option value="${e(c.id)}" ${!id && c.id === elegida ? "selected" : ""}>${K.bandera(c)} ${e(c.es)}</option>`).join("")}</select><button class="btn" data-es>Es ella</button><button class="btn" data-fuera>Descartar</button></div></details></div></div>`;
  if (!f.open) f.showModal();
  f.scrollTop = 0; parte(0);
}
function parte(i) {
  const t = T.abierta.ts[i], v = document.getElementById("tv"), a = document.getElementById("tdesc");
  T.abierta.i = i;
  v.onerror = () => v.nextElementSibling.hidden = false; v.nextElementSibling.hidden = true;
  v.poster = mini(t); v.src = enlace(t);
  a.href = enlace(t); a.textContent = `Descargar${mb(t).replace(" · ", " (")}${t.mb ? ")" : ""}`;
  document.querySelectorAll("[data-parte]").forEach(b => b.setAttribute("aria-pressed", +b.dataset.parte === i));
}
const issue = (t, cuerpo) => open(`https://github.com/${K.repo}/issues/new?title=${encodeURIComponent(t)}&body=${encodeURIComponent(cuerpo)}`, "_blank", "noopener");
function repintar() { const c = document.getElementById("tomas"); if (c) c.innerHTML = cuerpo(); }
function alterna(id) {
  const i = rank.indexOf(id); i >= 0 ? rank.splice(i, 1) : rank.push(id);
  K.guardar(clave(), rank); K.avisar(i >= 0 ? "Fuera del ranking" : `Puesto ${rank.length}`); repintar();
}
async function bajarTodas() {
  const g = Object.fromEntries(porCandidata().map(x => [x.id, x])), xs = [...rank].reverse().filter(id => g[id]);
  for (const id of xs) {   // cada descarga en su propio marco: así una no cancela a la anterior
    const m = document.createElement("iframe"); m.hidden = true; m.src = enlace(mejor(g[id])); document.body.append(m); setTimeout(() => m.remove(), 9e4);
    await new Promise(r => setTimeout(r, 1200));
  }
  K.avisar(`${xs.length} descargas en marcha`);
}
function texto() {
  const c = K.conc[K.ed[T.ed].concurso], p = pruebas().find(x => x.id === T.prueba).nombre, de = new Set(seguras().filter(x => rank.includes(x.cand) && x.url).map(x => /tiktok\.com\/@([\w.]+)/.exec(x.url)?.[1] || /instagram/.test(x.url) && c.ig).filter(Boolean));
  return `Mis favoritas: ${p}, ${K.ed[T.ed].nombre}\n\n${rank.map((id, i) => `${i + 1}. ${titulo(id)}, ${cand(id)?.nombre || ""}`).join("\n")}\n\n🎥 Imágenes: ${de.size ? [...de].map(x => "@" + x).join(" · ") : c.nombre}\n\n¿Cuál es tu top?`;
}

export async function vista(k, ruta) {
  K = k;
  const [ed, slug] = ruta.split("/");
  cola = await k.traer("tomas.json");
  const eds = Object.keys(cola?.eds || {}).filter(x => k.ed[x]);
  T.ed = k.ed[ed] ? ed : T.ed && eds.includes(T.ed) ? T.ed : eds.sort((a, b) => k.orden(k.ed[a]) - k.orden(k.ed[b]))[0] || cola?.cola?.[0]?.ed || cola?.transmisiones?.[0]?.ed;
  if (slug) { T.pais = slug.replaceAll("-", " "); T.modo = "todas"; }
  const cab = `<header class="cabS"><div><h1>Tomas</h1><p>Los videos oficiales, recortados en vertical y ordenados por candidata, listos para tu ranking.</p></div></header>`;
  if (!T.ed) return cab + '<p class="vacio">Todavía no hay videos oficiales de una concentración. Aparecen solos cuando el concurso los publica.</p>';
  d = await fetch(`${k.base}tomas/${T.ed}.json?t=${Math.floor(Date.now() / 60000)}`).then(r => r.ok ? r.json() : null).catch(() => null) || { items: [] };
  if (slug) { const x = d.items.find(y => y.cand === `${T.ed}/${slug}`); if (x) { T.prueba = x.prueba; T.pais = k.cand[x.cand]?.es || T.pais; } }
  const listo = new Set(d.items.map(x => x.id)), faltan = (cola?.cola || []).filter(x => x.ed === T.ed && !listo.has(x.id));
  return `${cab}${eds.length > 1 ? `<div class="fila" style="margin-bottom:8px">${eds.map(x => `<a class="chip" href="#/tomas/${x}" ${x === T.ed ? 'aria-current="true"' : ""}><i style="--c:${k.color(x)}"></i>${e(k.ed[x].nombre)}</a>`).join("")}</div>` : `<p class="nota">${e(k.ed[T.ed].nombre)}</p>`}
    ${faltan.length ? `<p class="nota" role="status">${faltan.length === 1 ? "Queda 1 video oficial por recortar" : `Quedan ${faltan.length} videos oficiales por recortar`}. Van apareciendo aquí a medida que están listos.</p>` : ""}
    <div id="tomas">${cuerpo() || '<p class="vacio">Todavía no hay tomas listas de este concurso.</p>'}</div>${transmisiones()}`;
}
export function montar() {
  const v = document.getElementById("tomas"), f = document.getElementById("ficha"); if (!v) return;
  const toca = ev => {
    const b = ev.target.closest("button"); if (!b) return;
    const x = b.dataset;
    if (x.pr) { T.prueba = x.pr; repintar(); }
    else if (x.modo) { T.modo = x.modo; repintar(); if (b.closest(".flota")) scrollTo(0, 0); }
    else if (x.toma) abrir(porCandidata().find(g => g.id === x.toma).xs, x.toma);
    else if (x.duda) abrir([d.items.find(y => y.id === x.duda)], null);
    else if (x.rank) { alterna(x.rank); if (f.open) f.close(); else document.querySelector(`#tomas [data-rank="${CSS.escape(x.rank)}"]`)?.focus({ preventScroll: true }); }
    else if (x.sube || x.baja) { const i = +(x.sube ?? x.baja), j = i + (x.sube ? -1 : 1); [rank[i], rank[j]] = [rank[j], rank[i]]; K.guardar(clave(), rank); repintar(); document.querySelector(`#tomas [data-${x.sube ? "sube" : "baja"}="${j}"]:not(:disabled)`)?.focus({ preventScroll: true }); }
    else if ("todas" in x) bajarTodas();
    else if ("texto" in x) K.copiar(texto(), "Texto copiado con créditos");
    else if ("vaciar" in x) { rank = []; K.guardar(clave(), rank); repintar(); }
    else if (x.parte) parte(+x.parte);
    else if ("es" in x || "fuera" in x) {
      const q = document.getElementById("tquien").value, it = T.abierta.ts[T.abierta.i].x;
      if ("es" in x && !q) return K.avisar("Elige primero a la candidata");
      issue(`toma ${T.ed} ${it.id} ${"es" in x ? q : "-"}`, "Toca «Create» y el robot corrige la toma en unos minutos.");
    }
  };
  v.addEventListener("click", toca);
  f.onclick = ev => { if (f.querySelector("#tv")) toca(ev); };
  v.addEventListener("input", ev => { if (ev.target.id !== "tq") return; T.pais = ev.target.value; const p = ev.target.selectionStart; repintar(); const q = document.getElementById("tq"); q.focus(); q.setSelectionRange(p, p); });
  document.querySelectorAll("[data-trans]").forEach(x => {
    const pedir = url => issue(`transmision ${T.ed} ${x.dataset.trans}`, `${url}\n\nToca «Create» y el robot empieza a recortar.`);
    x.addEventListener("submit", ev => { ev.preventDefault(); pedir(x.querySelector("input").value.trim()); });
    x.querySelector("[data-yt]").addEventListener("click", ev => pedir(ev.currentTarget.dataset.yt));
  });
}
