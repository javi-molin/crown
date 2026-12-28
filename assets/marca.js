/* Marca: todo lo necesario para que el perfil se vea y suene igual siempre, y un generador de portadas.
   Este repositorio es público: el nombre de usuario se escribe en la pantalla y queda guardado solo en el dispositivo. */
const C = { tinta: "#17101a", rubor: "#ffc2cf", labial: "#d90f38", sombra: "#2b3bff" };
const FUENTE = '"Archivo Ancha","Arial Black",sans-serif', AN = 1080, AL = 1920;
const svg = (w, h, vb, cuerpo) => `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="${vb}">${cuerpo}</svg>`;

/* un ojo cuyas pestañas son la corona; el brillo es un hueco, para usarlo sobre cualquier fondo */
const simbolo = c => `<path fill="${c}" d="M18 98C16 78 14 56 15 34L58 62L100 8L142 62L185 34C186 56 184 78 182 98C160 68 130 54 100 54C70 54 40 68 18 98Z"/><path fill="none" stroke="${c}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round" d="M24 112C48 84 74 72 100 72C126 72 152 84 176 112C152 138 126 150 100 150C74 150 48 138 24 112Z"/><path fill-rule="evenodd" fill="${c}" d="M78 110a22 22 0 1 0 44 0a22 22 0 1 0-44 0ZM102 102a6 6 0 1 1 12 0a6 6 0 1 1-12 0Z"/>`;
let nOjo = 0;
function ojo(o) {
  const k = "ojo" + nOjo++, l = C.tinta, alm = "M66 172C118 84 252 72 322 146C268 206 142 220 66 172Z";
  return `<defs><clipPath id="${k}"><path d="${alm}"/></clipPath></defs><path d="M52 46C120 -16 250 -30 336 14C250 0 140 14 60 66Z" fill="${o.ceja || l}"/>
  <path d="M46 170C84 40 300 6 372 104C360 122 342 136 322 146C252 72 118 84 66 172Z" fill="${o.a}"/>${o.b ? `<path d="M190 48C262 28 340 52 372 104C360 122 342 136 322 146C290 112 246 94 200 94Z" fill="${o.b}"/>` : ""}
  ${o.pliegue ? `<path d="M62 118C116 44 262 24 346 82" fill="none" stroke="${o.pliegue}" stroke-width="7" stroke-linecap="round"/>` : ""}
  <path d="${alm}" fill="#fff"/><g clip-path="url(#${k})"><circle cx="196" cy="142" r="44" fill="${o.iris || "#5b3420"}"/><circle cx="196" cy="142" r="21" fill="${l}"/><circle cx="212" cy="126" r="9" fill="#fff"/></g>
  <path fill="${l}" d="M50 180C100 78 246 52 312 116L344 36L352 98L398 58L382 122L436 118C400 142 362 154 322 148C252 86 126 96 66 172Z"/><path d="M322 148C268 208 142 222 70 176" fill="none" stroke="${o.bajo || l}" stroke-width="${o.bajo ? 10 : 5}" stroke-linecap="round"/>
  ${o.gemas ? [[120, 214], [160, 226], [202, 229]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="7" fill="${o.gemas}"/>`).join("") : ""}`;
}

/* series: fondo = arriba; banda = [fondo, letra, ribete]; campo = zona del título */
const SERIES = [
  { id: "coronometro", serie: "Coronómetro", cuando: "Looks de una prueba con puntaje de 0 a 10.", plazo: "Mismo día · 40–60 s", titulo: "Cena de gala: ¿quién ganó?", fondo: "#5ad1e6", banda: [C.labial, "#fff", C.rubor], campo: C.tinta, letra: "#fff", ojo: { a: C.sombra, b: "#fff", iris: "#2b6a5a" } },
  { id: "chile", serie: "Chile en carrera", cuando: "Reporte de la chilena que compite.", plazo: "Mismo día · 36–45 s", titulo: "Día 4: así va Chile", fondo: C.sombra, banda: ["#fff", C.labial, C.sombra], campo: C.labial, letra: "#fff", ojo: { a: "#fff", b: C.labial } },
  { id: "asi-se-gana", serie: "Así se gana", cuando: "Reglas, pruebas y puntajes explicados.", plazo: "Sirve semanas · 60–90 s", titulo: "Pase directo al top", fondo: "#fff", banda: [C.sombra, "#fff", C.rubor], campo: C.rubor, letra: C.tinta, ojo: { a: C.rubor, pliegue: C.labial } },
  { id: "tenemos-reina", serie: "Tenemos reina", cuando: "El resultado y tu lectura.", plazo: "Primeras horas · 45–60 s", titulo: "¿Fue justo?", fondo: "#f2b705", banda: [C.labial, "#fff", "#f2b705"], campo: C.tinta, letra: "#fff", ojo: { a: C.labial, b: "#fff" } },
  { id: "quien-va", serie: "¿Quién va?", cuando: "Nombres que suenan para una corona chilena, con fuente.", plazo: "24–30 h · 45 s", titulo: "Tres nombres para Miss Universo Chile", fondo: C.rubor, banda: [C.tinta, "#fff", C.labial], campo: C.sombra, letra: "#fff", ojo: { a: C.sombra, b: C.labial } },
  { id: "reinas", serie: "Reinas con historia", cuando: "Una reina y el momento que lo cambió todo.", plazo: "Sin apuro · 45–75 s", titulo: "La reina que duró 119 días", fondo: C.rubor, banda: [C.tinta, C.rubor, C.labial], campo: C.labial, letra: "#fff", ojo: { a: "#d9a11b", b: "#8f1d2c" } },
  { id: "opinion", serie: "Mi opinión", cuando: "Una postura clara y una pregunta para discutir.", plazo: "Sin apuro · 40–60 s", titulo: "¿Debería votar el público?", fondo: C.labial, banda: ["#fff", C.tinta, C.labial], campo: C.rubor, letra: C.tinta, ojo: { a: "#fff", b: C.rubor } }];
const serie = id => SERIES.find(s => s.id === id) || SERIES[0];
/* de una sugerencia a su portada: [serie, texto de la banda] */
const PARA = { looks: ["coronometro"], calendario: ["asi-se-gana", "Lo que viene"], tendencias: ["opinion", "Se comenta hoy"], referentes: ["opinion", "Se comenta hoy"], banco: ["asi-se-gana"], chile: ["chile"], perfil: ["opinion", "Empieza aquí"], entender: ["asi-se-gana", "Para entender"], historias: ["reinas"], "sf-chile": ["chile", "Chile y sus coronas"], diseno: ["coronometro", "Por dentro"], opinion: ["opinion"] };

let X, P, imagen = null, cola = 0;   // X: herramientas del panel · P: portada en curso
const imagenes = new Map();
function dibujo(s) {
  if (!imagenes.has(s)) imagenes.set(s, new Promise((ok, mal) => { const i = new Image(); i.onload = () => ok(i); i.onerror = mal; i.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(s); }));
  return imagenes.get(s);
}
const letras = () => document.fonts.load('900 70px "Archivo Ancha"').catch(() => {});   // sin esperarla, el lienzo dibuja con otra letra

function lineas(g, texto, ancho) {   // la letra más grande que quepa en tres líneas
  for (let t = 118; ; t -= 4) {
    g.font = `900 ${t}px ${FUENTE}`;
    const xs = [""];
    for (const w of texto.trim().split(/\s+/)) { const u = xs.at(-1) ? xs.at(-1) + " " + w : w; g.measureText(u).width <= ancho || !xs.at(-1) ? xs[xs.length - 1] = u : xs.push(w); }
    if (t <= 56 || xs.length <= 3 && xs.every(x => g.measureText(x).width <= ancho)) return [t, xs.slice(0, 4)];
  }
}
async function pintar(lienzo, p, foto) {
  const s = serie(p.serie), [eye, sim] = await Promise.all([dibujo(svg(1180, 779, "0 -50 460 304", ojo(s.ojo))), dibujo(svg(400, 320, "0 0 200 160", simbolo(s.letra))), letras()]);
  const g = lienzo.getContext("2d"); lienzo.width = AN; lienzo.height = AL;
  if (!p.hueca) {
    g.fillStyle = s.fondo; g.fillRect(0, 0, AN, AL);
    if (foto) {
      const alto = 1270, k = Math.max(AN / foto.width, alto / foto.height) * p.zoom / 100, w = foto.width * k, h = foto.height * k;
      g.save(); g.beginPath(); g.rect(0, 0, AN, alto); g.clip(); g.drawImage(foto, (AN - w) * p.x / 100, (alto - h) * p.y / 100, w, h); g.restore();
    } else g.drawImage(eye, -40, 250);
  }
  const [b, l, r] = s.banda, y = 1130;
  g.save(); g.translate(540, y); g.rotate(-9 * Math.PI / 180);
  g.fillStyle = b; g.fillRect(-740, -75, 1480, 150); g.fillStyle = r; g.fillRect(-740, -62, 1480, 5); g.fillRect(-740, 57, 1480, 5);
  g.fillStyle = l; g.font = `900 70px ${FUENTE}`; g.textAlign = "center"; g.fillText(Array(9).fill(p.banda.trim() || s.serie).join("  ·  "), 0, 26); g.restore();
  g.fillStyle = s.campo; g.beginPath(); g.moveTo(0, 1262); g.lineTo(AN, 1091); g.lineTo(AN, AL); g.lineTo(0, AL); g.fill();
  g.fillStyle = s.letra; g.textAlign = "left";
  const [t, xs] = lineas(g, p.titulo || " ", 920), y0 = 1400 - (118 - t) * .35;
  g.font = `900 ${t}px ${FUENTE}`; xs.forEach((x, i) => g.fillText(x, 80, y0 + i * t * 1.05));
  g.font = `900 38px ${FUENTE}`; g.fillText(p.pie, 80, 1770, 780); g.drawImage(sim, 890, 1700, 120, 96);
}
const archivo = (lienzo, nombre) => new Promise(ok => lienzo.toBlob(b => ok(new File([b], nombre, { type: "image/png" })), "image/png"));
async function plana(w, h, fondo, dib, dw, dh, nombre) {   // un dibujo centrado sobre un color
  const c = document.createElement("canvas"), g = c.getContext("2d"); c.width = w; c.height = h;
  if (fondo) { g.fillStyle = fondo; g.fillRect(0, 0, w, h); }
  g.drawImage(await dibujo(dib), (w - dw) / 2, (h - dh) / 2, dw, dh);
  return archivo(c, nombre);
}
const sim = (c, w = 200, h = 160) => svg(w, h, "0 0 200 160", simbolo(c)), oj = (o, w = 460, h = 304) => svg(w, h, "0 -50 460 304", ojo(o));
const SIMBOLOS = [["negro", C.tinta, C.rubor], ["blanco", "#ffffff", C.labial], ["rosa", C.rubor, C.tinta]];
const DESTACADAS = [["Empieza aquí", C.rubor, null], ["Chile", C.sombra, serie("chile").ojo], ["Looks", "#c5eff7", { a: "#5ad1e6", b: "#fff", iris: "#2b6a5a" }], ["Coronómetro", C.labial, { a: C.rubor, b: "#fff" }], ["Así se gana", "#ffffff", serie("asi-se-gana").ojo]];
const COLORES = [["Rubor", C.rubor, C.tinta, "Fondos y perfil"], ["Delineador", C.tinta, "#fff", "Texto y resultados"], ["Labial", C.labial, "#fff", "Títulos y Chile"], ["Sombra", C.sombra, "#fff", "Un solo acento"]];
const PASOS = ["Registrar el mismo usuario en Instagram, TikTok y YouTube", "Pasar Instagram a cuenta de creador (y TikTok, si te lo ofrece)", "Poner la misma foto de perfil en las tres: tu cara muy de cerca, fondo rosa", "Pegar el nombre visible y la biografía", "Subir las portadas de las destacadas", "Subir los primeros nueve videos y fijar el de presentación", "Buscar el nombre en INAPI antes de vender algo"];

const textos = () => {
  const n = P.nombre || "[tu nombre]", e = X.proxima();
  return [["Nombre visible", `${n} | Miss Universo y certámenes`, 64, "Suma palabras que la gente busca."],
    ["Biografía de Instagram", `Coronas y vestidos, con criterio de diseño 🇨🇱\nLooks el mismo día · Resultados explicados${e ? `\nAhora: ${e}` : ""}`, 150, e ? "La última línea cambia sola con el próximo concurso." : ""],
    ["Biografía de TikTok", "Coronas y vestidos desde Chile. Looks el mismo día y resultados explicados.", 80, ""],
    ["Comentario fijado del primer video", "¿Qué corona seguimos después? Responde con un nombre y armo el próximo Coronómetro.", 0, ""],
    ["Mensaje para una marca o un medio", `Hola, soy ${n}. Comento certámenes de belleza desde Chile, con criterio de diseño${P.usuario ? `. Me encuentras como @${P.usuario}` : ""}. Me gustaría conversar sobre [tema]. ¿Con quién lo veo?`, 0, ""]];
};
const perfil = () => `<div class="mkTextos">${textos().map(([t, x, max, nota], i) => `<div class="mkTexto"><h3>${t}</h3><p>${X.esc(x)}</p><div><button class="btn" data-mk="copiar" data-i="${i}">Copiar</button>${max ? `<small class="nota">${[...x].length} de ${max} letras</small>` : ""}</div>${nota ? `<small class="nota">${nota}</small>` : ""}</div>`).join("")}</div>`;
const revisar = () => P.usuario ? `<a class="btn" href="https://www.instagram.com/${encodeURIComponent(P.usuario)}/" target="_blank" rel="noopener">Ver en Instagram</a><a class="btn" href="https://www.tiktok.com/@${encodeURIComponent(P.usuario)}" target="_blank" rel="noopener">Ver en TikTok</a><a class="btn" href="https://www.youtube.com/@${encodeURIComponent(P.usuario)}" target="_blank" rel="noopener">Ver en YouTube</a>` : "";
const sec = (id, t, x) => `<section class="mk" id="mk-${id}"><h2>${t}</h2>${x}</section>`;
const lista = xs => `<ul>${xs.map(x => `<li>${x}</li>`).join("")}</ul>`;

export async function vista(x) {
  X = x;
  P = { serie: "coronometro", banda: "", titulo: SERIES[0].titulo, pie: "", x: 50, y: 30, zoom: 100, hueca: false, usuario: "", nombre: "", ...x.guardado("marca", {}) };
  const pasos = x.guardado("marcaPasos", []);
  const S = [["portada", "Crear portada"], ["perfil", "Perfil para pegar"], ["simbolo", "Símbolo"], ["color", "Colores y letra"], ["destacadas", "Destacadas"], ["series", "Series"], ["voz", "Voz"], ["puntaje", "Puntaje"], ["reglas", "Reglas"], ["maquillaje", "Maquillaje"]];
  return `<div id="marca"><h1>Marca</h1><p class="nota">Todo lo que hace que tu perfil se vea y suene igual siempre.</p>
  <nav class="fila envuelve" aria-label="Ir a una parte de la marca">${S.map(([i, t]) => `<button class="chip" data-ir="mk-${i}">${t}</button>`).join("")}</nav>
  ${sec("portada", "Crear portada", `<div class="mkEditor"><div class="mkVista"><canvas id="mkLienzo" role="img" aria-label="Vista previa de la portada"></canvas></div><div class="mkCampos">
    <div class="fila envuelve" role="group" aria-label="Serie">${SERIES.map(s => `<button class="chip" data-mk="serie" data-v="${s.id}" aria-pressed="${s.id === P.serie}"><i style="--c:${s.campo}"></i>${s.serie}</button>`).join("")}</div>
    <label>Título<textarea id="mkTitulo" data-mkp="titulo" rows="2">${x.esc(P.titulo)}</textarea></label>
    <label>Texto de la banda<input data-mkp="banda" value="${x.esc(P.banda)}" placeholder="${x.esc(serie(P.serie).serie)}"></label>
    <label>Línea de abajo<input data-mkp="pie" value="${x.esc(P.pie)}" placeholder="Miss Cosmo 2026"></label>
    <label class="btn mkFoto">Poner una foto<input type="file" accept="image/*" id="mkFoto"></label>
    <div id="mkAjuste" ${imagen ? "" : "hidden"}><label>Acercar<input type="range" min="100" max="260" data-mkp="zoom" value="${P.zoom}"></label><label>Mover hacia los lados<input type="range" min="0" max="100" data-mkp="x" value="${P.x}"></label><label>Mover hacia arriba o abajo<input type="range" min="0" max="100" data-mkp="y" value="${P.y}"></label><button class="btn" data-mk="sinfoto">Quitar foto</button></div>
    <label class="mkCheck"><input type="checkbox" data-mkp="hueca" ${P.hueca ? "checked" : ""}> Dejar transparente la parte de arriba, para ponerla sobre un video</label>
    <div class="btns"><button class="btn fuerte" data-mk="bajar">Descargar portada</button></div><p class="nota">1080 × 1920. El título queda dentro de lo que muestra la grilla de Instagram. Tu foto no sale de este dispositivo.</p></div></div>`)}
  ${sec("perfil", "Perfil para pegar", `<div class="mkDatos"><label>Tu usuario, sin @<input data-mkp="usuario" value="${x.esc(P.usuario)}" autocapitalize="none" autocorrect="off" spellcheck="false" placeholder="tuusuario"></label><label>Nombre que se muestra<input data-mkp="nombre" value="${x.esc(P.nombre)}" placeholder="Tu nombre o tu marca"></label></div><p class="nota">Se guardan solo en este dispositivo: el panel es público y nadie debería ver tu nombre antes de que lo registres.</p><div class="btns" id="mkRevisar">${revisar()}</div>
    <div id="mkPerfil">${perfil()}</div><h3>Para abrir las cuentas</h3><div class="mkPasos">${PASOS.map((t, i) => `<label class="mkCheck"><input type="checkbox" data-paso="${i}" ${pasos.includes(i) ? "checked" : ""}> ${t}</label>`).join("")}</div>`)}
  ${sec("simbolo", "Símbolo", `<p>Un ojo abierto cuyas pestañas son la corona. Siempre de un solo color, sin brillos ni degradados.</p><div class="mkSim">${SIMBOLOS.map(([n, c, f], i) => `<div><div style="background:${f}">${sim(c)}</div><b>${n[0].toUpperCase() + n.slice(1)}</b><button class="btn" data-mk="png" data-i="${i}">PNG</button><button class="btn" data-mk="svg" data-i="${i}">SVG</button></div>`).join("")}</div><p class="nota">Sirve como marca de agua pequeña. En la foto de perfil funciona mejor tu cara.</p><button class="btn" data-mk="perfil">Foto de perfil provisoria</button>`)}
  ${sec("color", "Colores y letra", `<div class="mkCol">${COLORES.map(([n, f, c, d]) => `<button data-mk="color" data-v="${f}" style="background:${f};color:${c}"><b>${n}</b><span>${f}</span><small>${d}</small></button>`).join("")}</div><p class="nota">Toca un color para copiarlo. El rosa y el negro mandan, el rojo llama y el azul aparece poco. Evita el dorado con negro: es lo que usa casi todo el rubro.</p>
    <p class="mkLetra">Archivo, ancha y negra</p><p>Para títulos. Archivo normal para todo lo demás. Es gratis en <a href="https://fonts.google.com/specimen/Archivo" target="_blank" rel="noopener">Google Fonts</a>.</p>`)}
  ${sec("destacadas", "Destacadas", `<div class="mkDest">${DESTACADAS.map(([n, f, o], i) => `<button data-mk="destacada" data-i="${i}"><span style="background:${f}">${o ? oj(o) : sim(C.tinta)}</span><b>${n}</b><small>Descargar</small></button>`).join("")}</div>`)}
  ${sec("series", "Series", `<div class="lineas">${SERIES.map(s => `<div class="linea" style="border-left:6px solid ${s.campo}"><div><b>${s.serie}</b><small>${s.cuando} ${s.plazo}</small></div><button class="btn" data-mk="usar" data-v="${s.id}">Hacer portada</button></div>`).join("")}</div>`)}
  ${sec("voz", "Voz", `<p>Un comentario de sobremesa, con pruebas. Español que también se entienda en México y Colombia.</p><div class="mkVoz">${[["«El corte está bien; la tela la traiciona.»", "«Se ve gorda con eso.»"], ["«Lo dijo ella en Mega. Confirmado no está.»", "«Me contaron que ya firmó.»"], ["«Le doy un siete, y te explico los tres que perdió.»", "«Divina, regia, espectacular, reina.»"], ["«Me equivoqué con mi top. Lo reviso.»", "«Yo siempre lo dije.»"]].map(([a, b]) => `<p><b>Sí</b> ${a}</p><p><b>No</b> ${b}</p>`).join("")}</div>
    <div class="dosCol"><section><h3>Aperturas</h3>${lista(["«Hay que hablar de este vestido.»", "«Punto perdido: la tela.»", "«Le preguntaron si iría a Miss Universo Chile. Esto respondió.»"])}</section><section><h3>Cierres</h3>${lista(["Una sola pregunta, que se responda con un nombre o un número.", "«¿Cuánto le pones tú?»", "«¿A quién quitas?»"])}</section><section><h3>Palabras tuyas</h3><p>corona, banda, costura, silueta, caída, puesta en escena, pase directo, primer corte, punto perdido</p></section><section><h3>Palabras que no van</h3><p>gorda, flaca, operada, vieja, regalada, «la más linda», «no van a creer», impactante, «filtrado» sin fuente</p></section></div>`)}
  ${sec("puntaje", "Puntaje de un look", `<ol class="mkPuntos">${[["Silueta", "¿Favorece el movimiento y la proporción?"], ["Tela y costura", "¿Cae bien? ¿Se ven tirones, cierres o dobladillos?"], ["Color", "¿Funciona con la luz del escenario y con la banda?"], ["Cara y pelo", "¿Cuentan lo mismo que el vestido?"], ["Momento", "¿Es para esta prueba?"]].map(([a, b]) => `<li><b>${a}</b> ${b}</li>`).join("")}</ol><p>Dos puntos por criterio, diez en total. Di siempre cuál se perdió y por qué: ahí nace la discusión.</p>`)}
  ${sec("reglas", "Reglas", `<div class="dosCol"><section><h3>Nunca</h3>${lista(["Comentar cuerpos, peso, cirugías o edad.", "Usar denuncias, salud o conflictos familiares como contenido.", "Hablar de menores. Miss Mundo Chile acepta desde los 17: confirma la edad primero.", "Contar un rumor como hecho.", "Copiar el guion de otra cuenta."])}</section><section><h3>Siempre</h3>${lista(["Dar crédito en pantalla a fotos y videos ajenos, con tu voz e imagen encima.", "Marcar la publicidad y los regalos.", "Revisar los subtítulos.", "Decir quién lo dijo y cuándo.", "Corregir en un comentario fijado, sin borrar."])}</section></div>`)}
  ${sec("maquillaje", "Maquillaje, si te dan ganas", `<p>Es un extra para que te recuerden, no una obligación. Si lo usas, repite un solo detalle en todos los videos, como un delineado de tres puntas, y cambia el resto según el concurso. Si un resultado acaba de salir, graba sin maquillaje: la rapidez manda.</p><div class="mkOjos">${[[{ a: "#5ad1e6", b: "#fff", gemas: C.sombra, iris: "#2b6a5a" }, "#c5eff7", "Miss Cosmo"], [{ a: "#fff", b: C.labial }, C.sombra, "Chile en carrera"], [{ a: "#e2b13c", b: "#8a5a12", gemas: "#e2b13c" }, "#fff", "Miss Universo"], [{ a: C.labial, gemas: C.tinta }, "#f2b705", "Noche de final"], [{ a: "#9fb4c7", b: "#e9f1f7", bajo: C.sombra, ceja: "#0b0a10" }, "#7fa3bd", "Gala de Viña"]].map(([o, f, t]) => `<div><div style="background:${f}">${oj(o)}</div><b>${t}</b></div>`).join("")}</div>`)}</div>`;
}

export function preparar(guardar, guardado, s) {   // deja lista la portada de una sugerencia
  const k = s.grupo ? (s.grupo === "chile" ? "sf-chile" : s.grupo) : s.puesto, [id, banda] = PARA[k] || PARA.opinion;
  guardar("marca", { ...guardado("marca", {}), serie: id, banda: banda || "", titulo: s.titulo, pie: "" });
}
async function refrescar() {
  const yo = ++cola, c = document.createElement("canvas");
  await pintar(c, P, imagen);
  const l = document.querySelector("#mkLienzo"); if (yo !== cola || !l) return;   // llegó otro cambio
  l.width = AN; l.height = AL; l.getContext("2d").drawImage(c, 0, 0);
}
export function montar() {
  const r = document.querySelector("#marca"), q = s => r.querySelector(s), slug = t => t.normalize("NFKD").replace(/[^\w ]/g, "").trim().toLowerCase().replace(/\s+/g, "-").slice(0, 50) || "portada";
  refrescar();
  const elegir = id => {
    const antes = serie(P.serie), s = serie(id);
    if (!P.titulo.trim() || P.titulo === antes.titulo) q("#mkTitulo").value = P.titulo = s.titulo;
    P.serie = id; P.banda = ""; q("[data-mkp=banda]").value = ""; q("[data-mkp=banda]").placeholder = s.serie;
    r.querySelectorAll("[data-mk=serie]").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === id)); X.guardar("marca", P); refrescar();
  };
  r.addEventListener("input", e => {
    const k = e.target.dataset.mkp; if (!k) return;
    P[k] = e.target.type === "checkbox" ? e.target.checked : e.target.type === "range" ? +e.target.value : k === "usuario" ? e.target.value.trim().replace(/^@/, "").replace(/[^\w.]/g, "") : e.target.value;
    X.guardar("marca", P);
    if (k === "usuario" || k === "nombre") { q("#mkPerfil").innerHTML = perfil(); q("#mkRevisar").innerHTML = revisar(); } else refrescar();
  });
  r.addEventListener("change", async e => {
    if (e.target.dataset.paso) return X.guardar("marcaPasos", [...r.querySelectorAll("[data-paso]:checked")].map(i => +i.dataset.paso));
    if (e.target.id !== "mkFoto" || !e.target.files[0]) return;
    const i = new Image(), u = URL.createObjectURL(e.target.files[0]);
    i.onload = () => { imagen = i; q("#mkAjuste").hidden = false; refrescar(); };
    i.onerror = () => X.avisar("No se pudo abrir esa foto. Prueba con JPG o PNG"); i.src = u; e.target.value = "";
  });
  r.addEventListener("click", async e => {
    const b = e.target.closest("[data-mk]"); if (!b) return;
    const k = b.dataset.mk, i = +b.dataset.i;
    if (k === "serie") return elegir(b.dataset.v);
    if (k === "usar") { elegir(b.dataset.v); return q("#mk-portada").scrollIntoView({ behavior: "smooth" }); }
    if (k === "copiar") return X.copiar(textos()[i][1], "Texto copiado");
    if (k === "color") return X.copiar(b.dataset.v, `${b.dataset.v} copiado`);
    if (k === "sinfoto") { imagen = null; q("#mkAjuste").hidden = true; return refrescar(); }
    if (k === "bajar") { const c = document.createElement("canvas"); await pintar(c, P, imagen); return X.entregar([await archivo(c, `portada-${slug(P.titulo)}.png`)], "Portada descargada"); }
    if (k === "png") return X.entregar([await plana(1000, 800, "", sim(SIMBOLOS[i][1], 1000, 800), 1000, 800, `simbolo-${SIMBOLOS[i][0]}.png`)], "Símbolo descargado");
    if (k === "svg") return X.entregar([new File([sim(SIMBOLOS[i][1])], `simbolo-${SIMBOLOS[i][0]}.svg`, { type: "image/svg+xml" })], "Símbolo descargado");
    if (k === "perfil") return X.entregar([await plana(1080, 1080, C.rubor, sim(C.tinta, 650, 520), 650, 520, "perfil-provisorio.png")], "Imagen descargada");
    if (k === "destacada") { const [n, f, o] = DESTACADAS[i]; return X.entregar([await (o ? plana(1080, 1920, f, oj(o, 620, 410), 620, 410, `destacada-${slug(n)}.png`) : plana(1080, 1920, f, sim(C.tinta, 500, 400), 500, 400, `destacada-${slug(n)}.png`))], "Destacada descargada"); }
  });
}
