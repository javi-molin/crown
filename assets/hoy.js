/* Hoy: la portada. Responde tres cosas en una pantalla: qué grabo, qué pasa hoy y qué material nuevo hay. */
let K;
const saludo = () => { const h = +new Date().toLocaleTimeString("en-GB", { timeZone: "America/Santiago", hour: "2-digit" }).slice(0, 2); return h < 5 ? "Buenas noches" : h < 13 ? "Buenos días" : h < 20 ? "Buenas tardes" : "Buenas noches"; };
const hora = iso => K.fecha(iso, { hour: "2-digit", minute: "2-digit", hourCycle: "h23" });

function meta(m) {   // videos de esta semana, de lunes a domingo
  if (!m) return "";
  const f = Object.fromEntries(m.videos.map(v => [v.id, v.fecha])), hoy = new Date(K.hoy() + "T12:00:00Z"), lunes = new Date(hoy - ((hoy.getUTCDay() + 6) % 7) * 864e5).toISOString().slice(0, 10);
  const n = m.grupos.filter(g => K.dia(f[g[0]]) >= lunes).length;
  return `<a class="hMeta" href="#/miperfil"><span><b>${n} de ${m.meta}</b> videos esta semana</span><span class="mpBarra" aria-hidden="true">${Array.from({ length: Math.max(m.meta, n) }, (_, i) => `<i class="${i < n ? "on" : ""}"></i>`).join("")}</span></a>`;
}
function eventos(cal) {
  const hoy = K.hoy(), man = new Date(Date.parse(hoy + "T12:00Z") + 864e5).toISOString().slice(0, 10), xs = (cal?.fechas || []).filter(x => x.d.length === 10 && x.h >= hoy && !(x.cuando && Date.parse(x.cuando) < Date.now() - 3 * 36e5));
  // lo de hoy primero; si no hay nada, lo más próximo. Lo que dura muchos días no es noticia de hoy
  const ya = xs.filter(x => x.d <= hoy && (Date.parse(x.h) - Date.parse(x.d)) / 864e5 < 7), sig = xs.filter(x => x.d > hoy).sort((a, b) => (a.cuando || a.d + "T23").localeCompare(b.cuando || b.d + "T23"));
  const ver = [...ya, ...sig].slice(0, Math.max(4, Math.min(ya.length, 6))); if (!ver.length) return "";
  const dia = x => x.d <= hoy ? "Hoy" : x.d === man ? "Mañana" : K.fecha(x.d, { weekday: "short", day: "numeric", month: "short" }).replace(/[.,]/g, "");
  return `<section><div class="hCab"><h2>En agenda</h2><a href="#/calendario">Ver calendario</a></div><ul class="hAg">${ver.map(x => `<li style="--c:${K.conc[x.conc]?.color || "#ff8b7e"}" class="${x.d <= hoy ? "hoy" : ""}"><span><b>${K.esc(dia(x))}</b><small>${x.cuando ? hora(x.cuando) : "sin hora"}</small></span><span><b>${x.tipo === "final" ? "👑 " : ""}${K.esc(x.t)}</b><small>${K.esc(x.ed ? K.ed[x.ed]?.nombre || "" : x.de || "Chile")}</small></span></li>`).join("")}</ul></section>`;
}
function material(looks, cola) {
  const ayer = Date.now() - 864e5, rec = K.rec.filter(p => new Date(p.fecha) > ayer), vids = rec.filter(K.conVideo).length, e = K.enCurso, ts = [];
  const caja = (n, t, u, sub) => `<a class="hCaja" href="${u}"><b>${n}</b><span>${t}</span><small>${sub}</small></a>`;
  if (vids) ts.push(caja(vids, vids > 1 ? "videos para bajar" : "video para bajar", "#/novedades/bajar", "de las últimas 24 horas"));
  if (looks?.n) ts.push(caja(looks.n, looks.n > 1 ? "looks" : "look", `#/looks/${e.id}/dia/${looks.d}`, looks.d === K.hoy() ? "de hoy" : `del ${K.fecha(looks.d, { weekday: "long", day: "numeric" })}`));
  const ed = e && cola?.eds?.[e.id] ? e.id : Object.keys(cola?.eds || {}).find(x => K.ed[x]);
  if (ed) ts.push(caja(cola.eds[ed], "candidatas con tomas", `#/tomas/${ed}`, "recortadas para rankings"));
  const top = rec.filter(p => p.imp >= 1.5 && p.rol === "candidata").sort((a, b) => b.imp - a.imp).slice(0, 10);
  return ts.length || top.length ? `<section><div class="hCab"><h2>Material nuevo</h2><a href="#/novedades">Ver todo</a></div>${ts.length ? `<div class="hCajas">${ts.join("")}</div>` : ""}${top.length > 2 ? `<h3 class="hSub">Lo que más está reaccionando</h3><div class="tira">${top.map(K.mini).join("")}</div>` : ""}</section>` : "";
}
export async function vista(k) {
  K = k;
  const { top, pronto } = k.ideas, [una, ...mas] = top, resto = mas.length + pronto.length, nuevos = k.avisos;
  return `<div class="hInicio"><header class="hTop"><p>${k.esc(k.mayus(k.fecha(k.hoy(), { weekday: "long", day: "numeric", month: "long" })))}</p><h1>${saludo()}, Javi</h1>${meta(k.mio)}</header>
    ${nuevos.length ? `<section class="lineas hAvisos">${nuevos.slice(0, 2).map(a => `<a class="linea" href="#/avisos/${k.esc(a.id)}"><div><b>${k.esc(a.t)}</b><small>${k.esc(k.hace(a.cuando))}</small></div><span>Ver</span></a>`).join("")}</section>` : ""}
    <div class="hCols"><div><section><div class="hCab"><h2>Graba esto primero</h2>${resto ? `<a href="#/sugerencias">Ver ${resto > 1 ? `las ${resto + 1}` : "las 2"}</a>` : ""}</div>${una ? `<div class="ideas">${k.idea(una)}</div>` : `<div class="mpPrimero"><p><b>Nada urgente por ahora.</b> Buen momento para grabar uno de los videos que no dependen de la fecha.</p><a class="btn fuerte" href="#/sugerencias/sin-fecha">Elegir un video</a></div>`}
      ${mas.length ? `<div class="lineas hMas">${mas.map(s => `<a class="linea" href="#/idea/${s.id}"><div><b>${k.esc(s.titulo)}</b><small>${k.esc(s.formato)}</small></div><b class="plazo" data-hasta="${s.hasta}">${k.falta(s.hasta)}</b></a>`).join("")}</div>` : ""}</section>
    ${k.lanza}</div><div>${k.curso}${eventos(k.cal)}${material(k.looks, k.cola)}</div></div></div>`;
}
