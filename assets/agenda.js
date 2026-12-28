/* Calendario: todo lo que tiene fecha, en hora de Chile. Los datos los arma el robot en calendario.json. */
const C = { mes: null, dia: null, conc: "" };
let K, dat, ideas;
const mas = (d, n) => new Date(Date.parse(d + "T12:00Z") + n * 864e5).toISOString().slice(0, 10);
const may = t => t[0].toUpperCase() + t.slice(1);
const largo = d => may(K.fecha(d, { weekday: "long", day: "numeric", month: "long" }));
const hora = iso => K.fecha(iso, { hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
const de = x => x.ed ? K.ed[x.ed]?.nombre || K.conc[x.conc]?.nombre || "" : x.de || "";
const tono = x => K.conc[x.conc]?.color || "#ff8b7e";
const pasa = x => !C.conc || (C.conc === "chile" ? x.tipo === "chile" : x.conc === C.conc && x.tipo !== "chile");
const deDia = d => dat.fechas.filter(x => x.d.length === 10 && x.d <= d && x.h >= d && pasa(x));

function google(x) {
  const u = t => new Date(t).toISOString().replace(/[-:]|\.\d+/g, ""), i = x.cuando && Date.parse(x.cuando);
  const f = x.cuando ? `${u(i)}/${u(i + (x.tipo === "final" ? 3 : 1) * 36e5)}` : `${x.d.replaceAll("-", "")}/${mas(x.h, 1).replaceAll("-", "")}`;
  return `https://calendar.google.com/calendar/render?action=TEMPLATE&text=${encodeURIComponent(`${x.t} · ${de(x)}`)}&dates=${f}&details=${encodeURIComponent([x.nota, !x.cuando && "Hora por confirmar", x.url].filter(Boolean).join("\n"))}`;
}
function evento(x) {
  const e = K.esc, paso = x.cuando ? Date.parse(x.cuando) < Date.now() - 3 * 36e5 : x.h < K.hoy();
  const aprox = !x.cuando && x.noche && x.lugar ? `Hora por confirmar. Si empieza a las 20:00 en ${x.lugar}, aquí serán las ${x.noche}${x.alla && x.alla !== x.d ? ` (allá ya es ${K.fecha(x.alla, { weekday: "long", day: "numeric" })})` : ""}.` : !x.cuando ? "Hora por confirmar." : "";
  return `<li class="${paso ? "paso" : ""}" style="--c:${tono(x)}"><div class="calH">${x.cuando ? `<b>${hora(x.cuando)}</b><small>Chile</small>` : "<small>Sin hora</small>"}</div>
    <div><b>${x.tipo === "final" ? "👑 " : ""}${e(x.t)}</b><p class="calD"><i></i>${e(de(x))}${x.tipo === "voto" ? ' <span class="niv">Votación</span>' : ""}${x.via === "estimado" ? ' <span class="niv">Fecha estimada</span>' : ""}</p>
    ${x.nota || aprox ? `<p class="nota">${e([x.nota && x.nota.replace(/\.?$/, "."), aprox].filter(Boolean).join(" "))}</p>` : ""}
    <p class="calL">${x.ed ? `<a href="#/concursos/${x.ed}">Ver el concurso</a>` : '<a href="#/chile">Ver Chile</a>'}${x.url ? `<a href="${e(x.url)}" target="_blank" rel="noopener">Fuente</a>` : ""}${paso ? "" : `<a href="${e(google(x))}" target="_blank" rel="noopener">Agendar</a>`}</p></div></li>`;
}
const porHora = xs => [...xs].sort((a, b) => (a.cuando || "9").localeCompare(b.cuando || "9"));
function cuando(d) { const n = Math.round((Date.parse(d) - Date.parse(K.hoy())) / 864e5); return n === 0 ? "hoy" : n === 1 ? "mañana" : n > 1 ? `en ${n} días` : n === -1 ? "ayer" : `hace ${-n} días`; }

function cuerpo() {
  const e = K.esc, hoy = K.hoy(), m = C.mes, ini = m + "-01", hueco = (new Date(ini + "T12:00Z").getUTCDay() + 6) % 7;
  const n = new Date(Date.UTC(+m.slice(0, 4), +m.slice(5), 0)).getUTCDate(), dias = Array.from({ length: n }, (_, i) => mas(ini, i));
  const celda = d => {
    const xs = porHora(deDia(d)), fin = xs.some(x => x.tipo === "final");
    return `<button class="celda${d < hoy ? " fue" : ""}${d === hoy ? " hoy" : ""}" data-dia="${d}" aria-pressed="${d === C.dia}" aria-label="${largo(d)}, ${xs.length ? K.plural(xs.length, "actividad", "actividades") : "sin actividades"}"><span class="num">${+d.slice(8)}</span>${fin ? '<span class="cor">👑</span>' : ""}
      <span class="puntos">${xs.slice(0, 4).map(x => `<i style="--c:${tono(x)}"></i>`).join("")}</span><span class="textos">${xs.slice(0, 2).map(x => `<span style="--c:${tono(x)}">${x.cuando ? hora(x.cuando) + " " : ""}${e(x.t)}</span>`).join("")}${xs.length > 2 ? `<small>y ${xs.length - 2} más</small>` : ""}</span></button>`;
  };
  const xs = porHora(deDia(C.dia)), vencen = ideas.filter(s => K.dia(s.hasta) === C.dia).sort((a, b) => a.hasta.localeCompare(b.hasta)), mes = dat.fechas.filter(x => x.d === m && pasa(x));
  const luego = {}; for (const x of dat.fechas) { const d = x.d < hoy ? hoy : x.d; if (x.d.length === 10 && x.h >= hoy && d > C.dia && pasa(x)) (luego[d] ??= []).push(x); }
  const chips = [...new Set(dat.fechas.filter(x => x.h >= hoy && x.tipo !== "chile").map(x => x.conc))].filter(c => K.conc[c]);
  return `<div class="calT"><button class="btn" data-mes="-1" aria-label="Mes anterior">‹</button><h2 aria-live="polite">${may(K.fecha(ini, { month: "long", year: "numeric" }))}</h2><button class="btn" data-mes="1" aria-label="Mes siguiente">›</button>${C.dia === hoy && m === hoy.slice(0, 7) ? "" : '<button class="btn" data-dia="hoy">Hoy</button>'}</div>
    <nav class="fila" aria-label="Filtrar" style="margin-bottom:12px"><button class="chip" data-cc="" aria-pressed="${!C.conc}">Todo</button>${chips.map(c => `<button class="chip" data-cc="${c}" aria-pressed="${C.conc === c}"><i style="--c:${K.conc[c].color}"></i>${e(K.conc[c].nombre)}</button>`).join("")}<button class="chip" data-cc="chile" aria-pressed="${C.conc === "chile"}">Chile</button></nav>
    <div class="calG"><div class="rejilla">${["L", "M", "M", "J", "V", "S", "D"].map(x => `<span class="dsem" aria-hidden="true">${x}</span>`).join("")}${hueco ? `<span style="grid-column:span ${hueco}"></span>` : ""}${dias.map(celda).join("")}</div>
    <section class="calS"><h2>${largo(C.dia)} <small>${cuando(C.dia)}</small></h2>${xs.length ? `<ul class="calE">${xs.map(evento).join("")}</ul>` : '<p class="nota">Nada anunciado para este día.</p>'}
      ${vencen.length ? `<h3>Ideas que vencen este día</h3><ul class="calV">${vencen.slice(0, 6).map(s => `<li><b>${hora(s.hasta)}</b> <a href="#/idea/${s.id}">${e(s.titulo)}</a></li>`).join("")}</ul><p><a class="btn" href="#/sugerencias${C.dia === hoy ? "" : "/tiempo"}">Ver ${vencen.length > 1 ? `las ${vencen.length} ideas` : "la idea"}</a></p>` : ""}</section></div>
    ${mes.length ? `<h2 class="bloque">En ${K.fecha(ini, { month: "long" })}, sin día confirmado</h2><ul class="calE">${mes.map(evento).join("")}</ul>` : ""}
    ${Object.keys(luego).length ? `<h2 class="bloque">Lo que viene después</h2>${Object.keys(luego).sort().slice(0, 12).map(d => `<h3 class="calDia">${largo(d)} <small>${cuando(d)}</small></h3><ul class="calE">${porHora(luego[d]).map(evento).join("")}</ul>`).join("")}` : ""}`;
}
export function vista(k, d, sug) {
  K = k; dat = d; ideas = sug;
  C.dia ??= k.hoy(); C.mes ??= C.dia.slice(0, 7);
  const url = `raw.githubusercontent.com/${k.repo}/data/calendario.ics`;
  return `<header class="cabS"><div><h1>Calendario</h1><p>Galas, pruebas, votaciones y finales, en hora de Chile. Toca un día para ver el detalle.</p></div></header><div id="cal">${cuerpo()}</div>
    ${(d.sin_fecha || []).map(x => `<h2 class="bloque">${k.esc(k.ed[x.ed]?.nombre || "")}: anunciado, todavía sin fecha</h2><p class="fila envuelve">${x.que.map(q => `<span class="chip quieta">${k.esc(q)}</span>`).join("")}</p>`).join("")}
    <details style="margin-top:24px"><summary>Verlo en el calendario de tu teléfono</summary><p class="nota">Suscríbete una vez y las fechas nuevas llegan solas.</p><div class="btns"><a class="btn" href="webcal://${url}">iPhone o Mac</a><a class="btn" href="https://calendar.google.com/calendar/r?cid=${encodeURIComponent("webcal://" + url)}" target="_blank" rel="noopener">Google, desde un computador</a></div></details>`;
}
export function montar() {
  const el = document.getElementById("cal"); if (!el) return;
  el.addEventListener("click", ev => {
    const b = ev.target.closest("button"); if (!b) return;
    const x = b.dataset;
    if (x.mes) { const f = new Date(C.mes + "-15T12:00Z"); f.setUTCMonth(f.getUTCMonth() + +x.mes); C.mes = f.toISOString().slice(0, 7); C.dia = C.mes === K.hoy().slice(0, 7) ? K.hoy() : dat.fechas.find(y => y.d.length === 10 && y.d.startsWith(C.mes) && pasa(y))?.d || C.mes + "-01"; }
    else if (x.dia) { C.dia = x.dia === "hoy" ? K.hoy() : x.dia; C.mes = C.dia.slice(0, 7); }
    else if ("cc" in x) C.conc = x.cc;
    else return;
    const foco = x.mes ? `[data-mes="${x.mes}"]` : x.dia ? `[data-dia="${C.dia}"]` : `[data-cc="${x.cc}"]`;
    el.innerHTML = cuerpo(); el.querySelector(foco)?.focus({ preventScroll: true });
    if (x.dia && innerWidth < 900) el.querySelector(".calS").scrollIntoView({ behavior: "smooth", block: "nearest" });
  });
}
