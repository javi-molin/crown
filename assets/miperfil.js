/* Mi perfil: tus dos cuentas en vivo y la historia que guarda el robot en mio.json. */
const REDES = [["instagram", "Instagram"], ["tiktok", "TikTok"]], NOM = Object.fromEntries(REDES);
const RANGOS = [[48, "48 horas"], [24 * 14, "14 días"], [0, "Todo"]];
const CIFRAS = [["vistas", "Vistas"], ["alcance", "Alcance"], ["likes", "Me gusta"], ["coment", "Comentarios"], ["compartidos", "Compartidos"], ["guardados", "Guardados"], ["retencion", "Tiempo medio"]];
let X, M, rango = 24 * 14, orden = "nuevo", abierto = "";
const H = 36e5, entero = n => n == null ? "–" : n.toLocaleString("es-CL"), signo = n => (n > 0 ? "+" : n < 0 ? "−" : "") + entero(Math.abs(n));
const url = r => r === "instagram" ? `https://www.instagram.com/${M.usuario}/` : `https://www.tiktok.com/@${M.usuario}`;
const vivo = r => r === "instagram" ? `https://www.instagram.com/${M.usuario}/embed/` : `https://www.tiktok.com/embed/@${M.usuario}`;

/* ---------------------------------------------------------------- gráfico: una línea, su lectura al pasar el dedo y su tabla */
const graficos = {};
function grafico(id, puntos, red, etiqueta, marcaX) {   // puntos: [[x, y]] · marcaX: x → texto
  const xs = puntos.map(p => p[0]), ys = puntos.map(p => p[1]), W = 600, A = 150, x0 = Math.min(...xs), x1 = Math.max(...xs);
  if (puntos.length < 2 || x1 === x0) return `<p class="nota mpVacio">El gráfico aparece cuando haya más lecturas.</p>`;
  let a = Math.min(...ys), b = Math.max(...ys); if (b - a < 4) b = a + 4; const aire = (b - a) * .08; a = Math.max(0, a - aire); b += aire;
  const px = x => (x - x0) / (x1 - x0) * W, py = y => A - (y - a) / (b - a) * A;
  graficos[id] = { puntos, px, py, W, A, marcaX, etiqueta };
  const linea = puntos.map((p, i) => `${i ? "L" : "M"}${px(p[0]).toFixed(1)} ${py(p[1]).toFixed(1)}`).join(""), u = puntos.at(-1);
  return `<figure class="mpGraf" data-graf="${id}" tabindex="0" aria-label="${X.esc(etiqueta)}: de ${entero(ys[0])} a ${entero(u[1])}. Usa las flechas para recorrerlo.">
    <div class="mpEje"><span>${X.num(Math.round(b - aire))}</span><span>${X.num(Math.round(a + (a ? aire : 0)))}</span></div>
    <div class="mpPlano"><svg viewBox="0 0 ${W} ${A}" preserveAspectRatio="none" aria-hidden="true"><path class="base" d="M0 ${A}H${W}M0 0H${W}"/><path class="relleno" fill="var(--${red})" d="${linea}L${W} ${A}L0 ${A}Z"/><path class="traza" stroke="var(--${red})" d="${linea}"/></svg>
    <i class="mpHilo" hidden></i><i class="mpPunto" style="background:var(--${red})" hidden></i><div class="mpGlobo" hidden></div></div>
    <figcaption><span>${marcaX(x0)}</span><span>${marcaX(x1)}</span></figcaption></figure>
    <details class="mpTabla"><summary>Ver datos</summary><div><table><thead><tr><th>Cuándo</th><th>${X.esc(etiqueta)}</th></tr></thead><tbody>${puntos.slice(-60).reverse().map(p => `<tr><td>${marcaX(p[0])}</td><td>${entero(p[1])}</td></tr>`).join("")}</tbody></table></div></details>`;
}
function leerPunto(fig, i) {
  const g = graficos[fig.dataset.graf]; if (!g) return;
  i = Math.max(0, Math.min(g.puntos.length - 1, i)); fig.dataset.i = i;
  const [x, y] = g.puntos[i], izq = g.px(x) / g.W * 100, [hilo, punto, globo] = [".mpHilo", ".mpPunto", ".mpGlobo"].map(s => fig.querySelector(s));
  hilo.style.left = punto.style.left = izq + "%"; punto.style.top = g.py(y) / g.A * 100 + "%";
  globo.replaceChildren(Object.assign(document.createElement("b"), { textContent: entero(y) }), " " + g.marcaX(x));
  globo.style.left = izq + "%"; globo.style.transform = `translateX(-${izq}%)`; hilo.hidden = punto.hidden = globo.hidden = false;
}
const soltar = fig => fig.querySelectorAll(".mpHilo,.mpPunto,.mpGlobo").forEach(e => e.hidden = true);

/* ---------------------------------------------------------------- piezas */
const serieDe = r => (M.serie[r] || []).map(([t, n]) => [Date.parse(t), n]).filter(p => p[1] != null);
function hace(serie, horas) {   // cuánto cambió en ese plazo; null si aún no se medía
  if (serie.length < 2) return null;
  const corte = Date.now() - horas * H, antes = serie.filter(p => p[0] <= corte).at(-1);
  return { n: serie.at(-1)[1] - (antes || serie[0])[1], desde: antes ? null : serie[0][0] };
}
const cuandoT = t => X.fecha(new Date(t).toISOString(), { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const corto = (t, n) => { t = (t || "Sin texto").split("\n")[0]; return t.length > n ? t.slice(0, n).replace(/\s+\S*$/, "") + "…" : t; };
const edad = h => h < 1 ? `${Math.round(h * 60)} min` : h < 48 ? `${Math.round(h)} h` : `${Math.round(h / 24)} días`;
function cuenta([r, nombre], ultima) {
  const x = M.redes[r]; if (!x) return `<section class="mpCuenta"><h2><i style="background:var(--${r})"></i>${nombre}</h2><p class="nota">Todavía no hay lectura.</p></section>`;
  const s = serieDe(r), v = s.filter(p => !rango || p[0] >= Date.now() - rango * H), base = s.filter(p => rango && p[0] < Date.now() - rango * H).at(-1);
  const sem = hace(s, 168), dif = ultima?.[r] == null ? 0 : x.seg - ultima[r];
  return `<section class="mpCuenta"><h2><i style="background:var(--${r})"></i>${nombre}<a class="btn" href="${url(r)}" target="_blank" rel="noopener">Abrir</a></h2>
    <p class="mpNum">${entero(x.seg)}</p><p class="mpSub">${x.seg === 1 ? "seguidor" : "seguidores"}${sem ? ` · <b>${sem.n ? signo(sem.n) : "sin cambios"}</b> ${sem.desde ? `desde el ${X.fecha(new Date(sem.desde).toISOString(), { day: "numeric", month: "short" })}` : "en 7 días"}` : ""}</p>
    ${dif ? `<p class="mpDif">${signo(dif)} desde tu última visita</p>` : ""}
    ${!x.seg && !x.total ? "" : grafico("seg-" + r, base ? [[Date.now() - rango * H, base[1]], ...v] : v, r, `Seguidores en ${nombre}`, cuandoT)}
    <p class="nota">${[X.plural(x.total ?? 0, "publicación", "publicaciones"), x.likes != null && `${entero(x.likes)} me gusta en total`, x.dia?.reach != null && `alcance de hoy ${entero(x.dia.reach)}`, x.dia?.profile_views != null && `${entero(x.dia.profile_views)} visitas al perfil hoy`].filter(Boolean).join(" · ")}<br>${x.ok ? `Leído ${X.hace(x.leida)}` : `<b class="no">No respondió en la última vuelta.</b> ${x.leida ? `Datos de ${X.hace(x.leida)}` : ""}`}${x.ok && x.nota ? ` · ${X.esc(x.nota)}` : ""}</p>
    ${x.bio ? `<details class="mpBio"><summary>Biografía actual</summary><p>${X.esc(x.bio)}</p></details>` : ""}</section>`;
}
const mini = v => v.m ? X.base + v.m : v.src_mini;
function fila(g, V) {
  const vs = g.map(i => V[i]).filter(Boolean), v = vs[0], id = g.join("+"), on = abierto === id;
  const dia = X.fecha(v.fecha, { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
  return `<article class="mpVideo${on ? " on" : ""}" data-grupo="${id}"><div class="mpCab">${mini(vs.find(mini) || {}) ? `<img src="${X.esc(mini(vs.find(mini)))}" alt="" loading="lazy" onerror="this.remove()">` : ""}<div><h3>${X.esc(corto(v.texto, 110))}</h3><p class="nota">${dia} · ${X.hace(v.fecha)}</p>
    ${vs.filter(x => x.x).map(x => `<span class="mpRitmo ${x.x >= 1.5 ? "sube" : x.x < .7 ? "baja" : ""}">${x.x >= 1.5 ? "↑" : x.x < .7 ? "↓" : "→"} ${String(x.x).replace(".", ",")} veces tu ritmo en ${NOM[x.red]}</span>`).join("")}</div></div>
    <div class="mpCifras">${vs.map(x => `<div><a href="${X.esc(x.url)}" target="_blank" rel="noopener"><i style="background:var(--${x.red})"></i>${NOM[x.red]}</a><dl>${CIFRAS.filter(([k]) => x[k] != null).map(([k, t]) => `<div><dt>${t}</dt><dd>${k === "retencion" ? String(x[k]).replace(".", ",") + " s" : X.num(x[k])}</dd></div>`).join("")}</dl></div>`).join("")}</div>
    <button class="btn" data-mp="abrir" data-v="${id}" aria-expanded="${on}">${on ? "Ocultar avance" : "Ver avance"}</button>
    ${on ? `<div class="mpAvance">${vs.map(x => { const k = x.serie.some(p => p[1] != null) ? 1 : 2, e = `${k === 1 ? "Vistas" : "Me gusta"} en ${NOM[x.red]}`; return `<div><h4><i style="background:var(--${x.red})"></i>${e}</h4>${grafico("v-" + x.id, x.serie.filter(p => p[k] != null).map(p => [p[0], p[k]]), x.red, e, h => h < 1 / 30 ? "al publicarlo" : `a las ${edad(h)}`.replace("a las 1 h", "a la hora").replace(/a las (\d+ (min|días))/, "a los $1"))}</div>`; }).join("")}</div>` : ""}</article>`;
}
function videos() {
  const V = Object.fromEntries(M.videos.map(v => [v.id, v])), suma = g => Math.max(...g.map(i => V[i]?.vistas ?? (V[i]?.likes || 0) * 10));
  const gs = orden === "mejor" ? [...M.grupos].sort((a, b) => suma(b) - suma(a)) : M.grupos;
  if (!gs.length) return `<div class="mpPrimero"><p><b>Tu primer video aparecerá aquí.</b> El robot lo encuentra solo en su vuelta siguiente, cada 10 a 20 minutos, y desde ese momento guarda cómo avanza.</p><a class="btn fuerte" href="#/sugerencias/sin-fecha">Elegir qué grabar primero</a></div>`;
  return gs.slice(0, 40).map(g => fila(g, V)).join("");
}
function semana() {
  const F = Object.fromEntries(M.videos.map(v => [v.id, v.fecha])), hoy = new Date(X.hoy() + "T12:00:00Z"), lunes = new Date(hoy - ((hoy.getUTCDay() + 6) % 7) * 24 * H).toISOString().slice(0, 10);
  const n = M.grupos.filter(g => X.dia(F[g[0]]) >= lunes).length;
  return `<div class="mpSemana"><div><b>${n} de ${M.meta} videos esta semana</b><small>${n >= M.meta ? "Meta cumplida." : `${M.meta - n === 1 ? "Falta 1" : `Faltan ${M.meta - n}`} hasta el domingo.`}</small></div><div class="mpBarra" aria-hidden="true">${Array.from({ length: Math.max(M.meta, n) }, (_, i) => `<i class="${i < n ? "on" : ""}"></i>`).join("")}</div></div>`;
}
const cuentas = ultima => REDES.map(r => cuenta(r, ultima)).join("");

/* antes del primer video: lo que hay que dejar listo para que quien entre al perfil se quede */
const BIO = "Chilena que se cree missóloga 👑 Looks, rankings y predicciones de certámenes";
export function lanzamiento(x, m, at, tanda, entera) {
  if (m.grupos.length >= 9) return "";
  const l = x.guardado("lanza", {}), cs = Object.values(m.redes), base = at.videos.filter(s => s.orden), hechos = base.filter(s => tanda[s.id]).length, n = m.grupos.length;
  const pasos = [
    ["nombre", "Nombre con palabra clave", "«Certámenes» en el nombre hace que te encuentren al buscar.", cs.length > 1 && cs.every(c => /cert[aá]men|miss/i.test(c.nombre || ""))],
    ["bio", "Biografía que diga qué entrega el perfil", "Que diga qué va a encontrar quien te siga. Esta conserva tu frase y cabe en las dos redes: «" + BIO + "»", cs.length > 1 && cs.every(c => /look|ranking|predicci|an[aá]lisis/i.test(c.bio || "")) || null, "", "Copiar biografía"],
    ["foto", "Misma foto en las dos redes", "Cara grande y fondo de tu color: se tiene que reconocer en miniatura.", null, "#/marca", "Ver marca"],
    ["base", `Grabar los nueve videos base (${hechos} de 9)`, "Llenan la primera pantalla del perfil, que es lo que se mira antes de seguir.", hechos >= 9, "#/sugerencias/sin-fecha", "Ver guiones"],
    ["primero", "Subir los tres primeros y fijarlos", "Que se entienda el perfil aunque lleguen por un solo video.", null],
  ].map(([id, t, por, solo, u, tu]) => ({ id, t, por, solo, u, tu, ok: solo ?? !!l[id] }));
  const van = pasos.filter(p => p.ok).length; if (van === pasos.length) return "";
  const ver = entera ? pasos : pasos.filter(p => !p.ok).slice(0, 2);
  return `<section class="lanza" id="lanza"><div class="hCab"><h2>${n ? "Termina de armar tu perfil" : "Antes de tu primer video"}</h2><span>${van} de ${pasos.length}</span></div><div class="barra"><i style="width:${van / pasos.length * 100}%"></i></div>
    <ul>${ver.map(p => `<li class="${p.ok ? "ok" : ""}"><label><input type="checkbox" value="${p.id}" ${p.ok ? "checked" : ""} ${p.solo == null ? "" : "disabled"}><span><b>${x.esc(p.t)}</b><small>${x.esc(p.por)}</small></span></label>${p.ok || !p.tu ? "" : p.u ? `<a class="btn chico" href="${p.u}">${p.tu}</a>` : `<button class="btn chico" data-copia="${x.esc(BIO)}">${p.tu}</button>`}</li>`).join("")}</ul>${entera || pasos.length - van <= 2 ? "" : '<a class="enlace" href="#/miperfil">Ver los pasos que faltan</a>'}</section>`;
}

export async function vista(x, m) {
  X = x; M = m;
  return `<div id="miperfil"><div class="cabS"><h1>${X.esc(M.nombre)}</h1><p>@${X.esc(M.usuario)} en Instagram y TikTok</p></div><button class="btn mpIr" data-ir="mpVivo">Ver en vivo</button>
    ${M.avisos.length ? `<div class="lineas mpAvisos">${M.avisos.map(a => { const v = M.videos.find(v => v.id === a.id); return `<div class="linea"><div><b>${a.tipo === "sube" ? "↑ Está despegando" : a.tipo === "falta" ? "Falta subirlo" : "Pausa"}</b> ${v ? `«${X.esc(corto(v.texto, 70))}»` : ""}<small>${X.esc(a.texto)}</small></div>${v ? `<a class="btn" href="${X.esc(v.url)}" target="_blank" rel="noopener">Abrir video</a>` : '<a class="btn" href="#/sugerencias">Ver sugerencias</a>'}</div>`; }).join("")}</div>` : ""}
    ${X.lanza}${semana()}
    <div class="fila" role="group" aria-label="Período" ${M.grupos.length ? "" : "hidden"}>${RANGOS.map(([h, t]) => `<button class="chip" data-mp="rango" data-v="${h}" aria-pressed="${h === rango}">${t}</button>`).join("")}</div>
    <div class="mpCuentas" id="mpCuentas">${cuentas(X.ultima)}</div>
    <h2 class="bloque">Tus videos</h2>${M.grupos.length > 1 ? `<div class="fila mpOrden" role="group" aria-label="Orden">${[["nuevo", "Más nuevos"], ["mejor", "Más vistos"]].map(([k, t]) => `<button class="chip" data-mp="orden" data-v="${k}" aria-pressed="${k === orden}">${t}</button>`).join("")}</div>` : ""}<div id="mpVideos">${videos()}</div>
    <div class="mpVivoCab" id="mpVivo"><h2 class="bloque">En vivo</h2><button class="btn" data-mp="recargar">Actualizar</button></div><p class="nota">Esto viene directo de cada red, en el momento.</p>
    <div class="mpVivo">${REDES.map(([r, n]) => `<iframe src="${vivo(r)}" title="Tu perfil de ${n} en vivo" loading="lazy" data-red="${r}" allow="encrypted-media"></iframe>`).join("")}</div>
    ${M.redes.instagram?.privadas ? "" : `<details class="mpActivar"><summary>Activar vistas, guardados y tiempo de visualización de Instagram</summary><p>Instagram solo entrega esas cifras a quien administra la cuenta. La llave que usa el robot es de otra cuenta tuya, así que falta sumarle esta:</p><ol><li>En la app de Instagram, con @${X.esc(M.usuario)}, entra a <b>Editar perfil → Página</b> y conecta o crea una página de Facebook.</li><li>Abre el <a href="https://developers.facebook.com/tools/explorer/" target="_blank" rel="noopener">Explorador de la API Graph</a>, elige la misma app que usaste la primera vez y genera una llave nueva. Cuando Facebook pregunte a qué páginas dar acceso, marca <b>las dos</b>.</li><li>Alárgala en el <a href="https://developers.facebook.com/tools/debug/accesstoken/" target="_blank" rel="noopener">depurador de llaves</a>, con <b>Extend Access Token</b>, y copia la que te entrega.</li><li>Pégala en <a href="https://github.com/${X.repo}/settings/secrets/actions" target="_blank" rel="noopener">los secretos del repositorio</a>, en <b>IG_TOKEN</b>. <b>IG_USER_ID</b> no se toca.</li></ol><p>El robot lo detecta solo en la hora siguiente.</p></details>`}</div>`;
}
export function montar() {
  const r = document.querySelector("#miperfil"), q = s => r.querySelector(s);
  X.guardar("miVisita", Object.fromEntries(REDES.map(([k]) => [k, M.redes[k]?.seg])));
  const marcar = (k, v) => r.querySelectorAll(`[data-mp=${k}]`).forEach(b => b.setAttribute("aria-pressed", b.dataset.v === String(v)));
  r.addEventListener("click", e => {
    const b = e.target.closest("[data-mp]"); if (!b) return;
    const k = b.dataset.mp, v = b.dataset.v;
    if (k === "rango") { rango = +v; marcar(k, v); q("#mpCuentas").innerHTML = cuentas(X.ultima); }
    if (k === "orden") { orden = v; marcar(k, v); q("#mpVideos").innerHTML = videos(); }
    if (k === "abrir") { abierto = abierto === v ? "" : v; q("#mpVideos").innerHTML = videos(); r.querySelector(`[data-v="${v}"]`)?.focus(); }
    if (k === "recargar") r.querySelectorAll(".mpVivo iframe").forEach(f => { f.src = vivo(f.dataset.red); });
  });
  const mover = e => {
    const f = e.target.closest?.(".mpGraf"); if (!f) return;
    const g = graficos[f.dataset.graf], c = f.querySelector(".mpPlano").getBoundingClientRect(), x = (e.clientX - c.left) / c.width * g.W;
    leerPunto(f, g.puntos.reduce((m, p, i) => Math.abs(g.px(p[0]) - x) < Math.abs(g.px(g.puntos[m][0]) - x) ? i : m, 0));
  };
  r.addEventListener("pointermove", mover); r.addEventListener("pointerdown", mover);
  r.addEventListener("pointerout", e => { const f = e.target.closest(".mpGraf"); if (f && !f.contains(e.relatedTarget) && e.pointerType === "mouse") soltar(f); });
  r.addEventListener("focusin", e => { const f = e.target.closest(".mpGraf"); if (f && f === e.target && graficos[f.dataset.graf]) leerPunto(f, +(f.dataset.i ?? 1e9)); });
  r.addEventListener("focusout", e => { const f = e.target.closest(".mpGraf"); if (f) soltar(f); });
  r.addEventListener("keydown", e => { const f = e.target.closest(".mpGraf"), d = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (f && d) { e.preventDefault(); leerPunto(f, +(f.dataset.i ?? 0) + d); } });
}
