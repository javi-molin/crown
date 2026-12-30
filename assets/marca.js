/* Marca: todo lo necesario para que el perfil se vea y suene igual siempre, y un generador de portadas.
   Los dibujos y los colores están en coronas.js. El usuario y el nombre parten con los de la cuenta y se pueden cambiar en la pantalla. */
import { COLORES, DISTINTIVOS, corona, distintivo, tonos } from "./coronas.js";
const svg = (w, h, cuerpo) => `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 120 120">${cuerpo}</svg>`;
const vivo = (id, color = "currentColor") => `<svg viewBox="0 0 120 120" aria-hidden="true">${corona(id, color)}</svg>`;
const R = COLORES.rosa;

/* la serie pone el nombre; el concurso pone la corona y el color */
const SERIES = [
  { id: "coronometro", serie: "Coronómetro", cuando: "Looks de una prueba con puntaje de 0 a 10.", plazo: "Mismo día · 40–60 s", titulo: "Cena de gala: *¿quién ganó?*", con: "mcosmo" },
  { id: "chile", serie: "Chile en carrera", cuando: "Reporte de la chilena que compite.", plazo: "Mismo día · 36–45 s", titulo: "Día 4: *así va Chile*", con: "chile" },
  { id: "asi-se-gana", serie: "Así se gana", cuando: "Reglas, pruebas y puntajes explicados.", plazo: "Sirve semanas · 60–90 s", titulo: "*Pase directo* al top", con: "mw" },
  { id: "tenemos-reina", serie: "Tenemos reina", cuando: "El resultado y tu lectura.", plazo: "Primeras horas · 45–60 s", titulo: "¿Fue *justo?*", con: "mgi" },
  { id: "quien-va", serie: "¿Quién va?", cuando: "Nombres que suenan para una corona chilena, con fuente.", plazo: "24–30 h · 45 s", titulo: "*Tres nombres* para Miss Universo Chile", con: "chile" },
  { id: "reinas", serie: "Reinas con historia", cuando: "Una reina y el momento que lo cambió todo.", plazo: "Sin apuro · 45–75 s", titulo: "La reina que duró *119 días*", con: "mu" },
  { id: "opinion", serie: "Mi opinión", cuando: "Una postura clara y una pregunta para discutir.", plazo: "Sin apuro · 40–60 s", titulo: "¿Debería votar *el público?*", con: "marca" }];
const serie = id => SERIES.find(s => s.id === id) || SERIES[0];
/* de una sugerencia a su portada: [serie, texto sobre el título] */
const PARA = { looks: ["coronometro"], calendario: ["asi-se-gana", "Lo que viene"], tendencias: ["opinion", "Se comenta hoy"], referentes: ["opinion", "Se comenta hoy"], banco: ["asi-se-gana"], chile: ["chile"], perfil: ["opinion", "Empieza aquí"], entender: ["asi-se-gana", "Para entender"], historias: ["reinas"], "sf-chile": ["chile", "Chile y sus coronas"], diseno: ["coronometro", "Por dentro"], opinion: ["opinion"] };

let X, P, imagen = null, cola = 0;   // X: herramientas del panel · P: portada en curso
const imagenes = new Map();
function dibujo(s) {
  if (!imagenes.has(s)) imagenes.set(s, new Promise((ok, mal) => { const i = new Image(); i.onload = () => ok(i); i.onerror = mal; i.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(s); }));
  return imagenes.get(s);
}
const TEXTO = '"Instrument Sans",system-ui,sans-serif', AN = 1080, AL = 1920;
/* letras para elegir en el título: [nombre, familia, estilo de la fina] */
const LETRAS = { literata: ["Literata, de revista", '"Literata",Georgia,serif', "italic 300"], playfair: ["Playfair, clásica", '"Playfair",Georgia,serif', "italic 300"], bodoni: ["Bodoni, de moda", '"Bodoni Moda",Georgia,serif', "italic 300"],
  fraunces: ["Fraunces, con curvas", '"Fraunces",Georgia,serif', "italic 300"], outfit: ["Outfit, geométrica", '"Outfit",system-ui,sans-serif', "300"], instrument: ["Instrument, sencilla", '"Instrument Sans",system-ui,sans-serif', "400"] };
const AUTO = { lGrueso: "literata", lFino: "literata", tGrueso: 100, tFino: 100, tAbajo: 100 };
const letra = (p, px, fuerte) => { const l = LETRAS[fuerte ? p.lGrueso : p.lFino] || LETRAS.literata; return `${fuerte ? "700" : l[2]} ${Math.round(px)}px ${l[1]}`; };
const letras = p => Promise.all([letra(p, 90, true), letra(p, 90, false), `600 40px ${TEXTO}`].map(f => document.fonts.load(f))).catch(() => {});   // sin esperarlas, el lienzo dibuja con otra letra

const limpio = t => t.replaceAll("*", "");
/* un título tiene dos voces: lo importante en grueso y lo demás en fino. Se marca con *asteriscos*; si no hay, se elige solo:
   un nombre propio de dos palabras o más, lo que va después de dos puntos, o la segunda mitad */
function voces(titulo) {
  let t = titulo.trim();
  if (!t.includes("*")) {
    const nombre = t.match(/\p{Lu}[\p{L}’'-]+(?: \p{Lu}[\p{L}’'-]+)+/u)?.[0], ws = t.split(/\s+/), medio = Math.ceil(ws.length / 2);
    if (nombre) t = t.replace(nombre, `*${nombre}*`);
    else if (/: ./.test(t)) t = t.replace(/: (.+)$/, ": *$1*");
    else t = ws.length < 3 ? `*${t}*` : `${ws.slice(0, medio).join(" ")} *${ws.slice(medio).join(" ")}*`;
  }
  return t.split("*").map((x, i) => [x.trim(), i % 2 === 1]).filter(([x]) => x);
}
const avance = f => f ? 1.03 : .97;   // alto de línea de cada voz
const CRECE = 240;   // lo más que sube el banner si agrandas el título a mano
function componer(g, p, ancho, alto) {   // primero la letra más grande que quepa; después, los tamaños elegidos a mano
  const partes = voces(p.titulo || " "), mide = (x, px, f) => (g.font = letra(p, px, f), g.measureText(x).width);
  const armar = (G, F) => {
    const xs = [], px = f => f ? G : F;
    for (const [x, f] of partes) {
      let l = "";
      for (const w of x.split(/\s+/)) { const u = l ? l + " " + w : w; if (l && mide(u, px(f), f) > ancho) { xs.push([l, f]); l = w; } else l = u; }
      xs.push([l, f]);
    }
    return { xs, px, total: xs.reduce((a, [, f], i) => a + px(f) * (i ? avance(f) : .7), 0), cabe: xs.every(([x, f]) => mide(x, px(f), f) <= ancho) };
  };
  let t = 164, a;
  while (a = armar(t, t * .76), t > 60 && !(a.cabe && a.total <= alto && a.xs.length <= Math.max(partes.length, t > 96 ? 2 : 3))) t -= 2;
  let fino = .76;   // si sobra lugar, lo fino crece para que también se lea en la grilla
  for (let b; fino < .94 && (b = armar(t, t * (fino + .02)), b.total <= alto && b.xs.length === a.xs.length && b.xs.every(([x, f]) => f || mide(x, b.px(f), f) <= ancho * .9)); fino += .02) a = b;
  if (p.tGrueso === 100 && p.tFino === 100) return a;
  let G = t * p.tGrueso / 100, F = t * fino * p.tFino / 100;
  while (a = armar(G, F), !(a.cabe && a.total <= alto + CRECE) && Math.max(G, F) > 40) { G *= .98; F *= .98; }
  return a;
}
/* sin un concurso en particular, la portada lleva el dibujo de su serie */
const DE_SERIE = { coronometro: "puntaje", "asi-se-gana": "gana", "tenemos-reina": "gana" };
/* la foto manda: ocupa 1080 × 1310 y el banner, con la curva de la corona, solo lo de abajo.
   Sin foto, la descarga deja ese espacio transparente. En pantalla, «ejemplo» dibuja una silueta para mostrar dónde va. */
const FOTO = 1310, SUBE = 84, M = 96;   // M: el mismo margen a los cuatro lados, también para el dibujo
async function pintar(lienzo, p, foto, ejemplo) {
  p = { ...AUTO, ...p };
  const s = serie(p.serie), d = distintivo(p.concurso), [fondo, figura] = tonos(d), fam = COLORES[d.color[0]];
  const [sello] = await Promise.all([dibujo(svg(400, 400, corona(d.id === "marca" ? DE_SERIE[s.id] || "opinion" : d.id, fondo))), letras(p)]);
  const g = lienzo.getContext("2d"); lienzo.width = AN; lienzo.height = AL;
  if (foto) {
    const e = Math.max(AN / foto.width, FOTO / foto.height) * p.zoom / 100, w = foto.width * e, h = foto.height * e;
    g.save(); g.beginPath(); g.rect(0, 0, AN, FOTO); g.clip(); g.drawImage(foto, (AN - w) * p.x / 100, (FOTO - h) * p.y / 100, w, h); g.restore();
  } else if (ejemplo) {
    g.fillStyle = [fam.medio, fam.claro, fam.oscuro].find(c => c !== fondo && c !== figura); g.fillRect(0, 0, AN, FOTO);
    g.fillStyle = "rgb(255 255 255/.34)"; g.beginPath(); g.ellipse(540, 620, 190, 240, 0, 0, 7); g.fill();
    g.beginPath(); g.moveTo(110, FOTO); g.bezierCurveTo(130, 1010, 330, 960, 450, 920); g.quadraticCurveTo(540, 1000, 630, 920); g.bezierCurveTo(750, 960, 950, 1010, 970, FOTO); g.fill();
  }
  const alto = 240, { xs, px, total } = componer(g, p, AN - 2 * M, alto), sube = Math.max(0, total - alto + (p.pie.trim() ? Math.max(0, p.tAbajo - 100) * 1.2 : 0));
  const y = FOTO - 10 - sube, borde = y - SUBE;
  g.fillStyle = figura; g.beginPath(); g.moveTo(0, borde); g.quadraticCurveTo(540, 2 * y - borde, AN, borde); g.lineTo(AN, AL); g.lineTo(0, AL); g.fill();
  g.strokeStyle = figura; g.lineWidth = 3; g.beginPath(); g.moveTo(0, borde - 18); g.quadraticCurveTo(540, 2 * y - borde - 18, AN, borde - 18); g.stroke();   // el ribete de la banda
  g.fillStyle = fondo; g.textAlign = "left";
  let by = 1352 - sube + Math.max(0, alto - total) / 2 + px(xs[0][1]) * .7;
  xs.forEach(([x, f], i) => { if (i) by += px(f) * avance(f); g.font = letra(p, px(f), f); g.letterSpacing = `${-px(f) * .01}px`; g.fillText(x, M + g.measureText(x).actualBoundingBoxLeft, by); });
  g.letterSpacing = "0px";
  const lado = 160, k = lado / 120, pie = p.pie.trim();   // la banda de la corona termina en x 107, y 110: ahí se apoya en el margen
  g.drawImage(sello, AN - M - 107 * k, AL - M - 110 * k, lado, lado);
  const abajo = (x, peso, base, by) => { let n = base * p.tAbajo / 100; while (g.font = `${peso} ${n}px ${TEXTO}`, g.measureText(x).width > 690 && n > 24) n -= 1; g.fillText(x, M, by); };
  abajo(p.banda.trim() || s.serie, 600, 54, AL - M - (pie ? 60 * p.tAbajo / 100 : 0));
  if (pie) abajo(pie, 500, 44, AL - M);
}
const archivo = (lienzo, nombre) => new Promise(ok => lienzo.toBlob(b => ok(new File([b], nombre, { type: "image/png" })), "image/png"));
async function plana(w, h, fondo, dib, lado, nombre) {   // un dibujo centrado sobre un color
  const c = document.createElement("canvas"), g = c.getContext("2d"); c.width = w; c.height = h;
  if (fondo) { g.fillStyle = fondo; g.fillRect(0, 0, w, h); }
  g.drawImage(await dibujo(dib), (w - lado) / 2, (h - lado) / 2, lado, lado);
  return archivo(c, nombre);
}
const SIMBOLOS = [["burdeo", R.oscuro, R.claro], ["rosa", R.claro, R.oscuro], ["blanco", "#ffffff", R.medio]];
const TEMAS = [["Empieza aquí", "marca", R.claro, R.oscuro], ["Chile", "chile", R.medio, R.claro], ["Looks", "looks", COLORES.lila.claro, COLORES.lila.oscuro], ["Coronómetro", "puntaje", COLORES.oro.claro, COLORES.oro.oscuro], ["Así se gana", "gana", COLORES.azul.claro, COLORES.azul.oscuro]];
const MUESTRA = [["coronometro", "mcosmo", "Cena de gala: *¿quién ganó?*"], ["asi-se-gana", "mu", "*La corona,* pluma por pluma"], ["chile", "chile", "Día 4: *así va Chile*"], ["tenemos-reina", "ms", "¿Fue *justo?*"], ["opinion", "marca", "Me creo *missóloga*"], ["coronometro", "rh", "*Mi top 5* de la noche"]];
const CRITERIOS = [["Una sola idea", "Cada corona cuenta algo propio de su concurso. Si hay que explicar dos cosas, sobra una."], ["Se reconoce chica", "Tiene que entenderse a 24 píxeles, como marca de agua o en una destacada."], ["Funciona en un color", "Sin degradados, brillos ni contornos. Si no sirve en un color, el dibujo está mal."], ["Todas son familia", "La misma banda curva, la misma cuadrícula y las mismas perlas. Cambia solo lo de arriba."]];
const PASOS = ["Subir la misma foto de perfil en las dos: tu cara muy de cerca, fondo rosa", "Subir las portadas de las destacadas", "Subir los primeros nueve videos y fijar el de presentación", "Reservar @segunjavi en YouTube", "Buscar el nombre en INAPI antes de vender algo"];

const textos = () => {
  const n = P.nombre || "[tu nombre]";
  return [["Nombre visible", `${n} | Certámenes`, 64, "Suma una palabra que la gente busca."],
    ["Descripción", "Chilena que se cree missóloga 👑", 80, "La misma en Instagram y TikTok."],
    ["Comentario fijado del primer video", "¿Qué corona seguimos después? Déjame un nombre y armo el próximo Coronómetro.", 0, ""],
    ["Mensaje para una marca o un medio", `Hola, soy ${n}. Comento certámenes de belleza desde Chile${P.usuario ? ` y me encuentras como @${P.usuario}` : ""}. Me encantaría conversar sobre [tema]. ¿Con quién lo veo?`, 0, ""]];
};
const perfil = () => `<div class="mkTextos">${textos().map(([t, x, max, nota], i) => `<div class="mkTexto"><h3>${t}</h3><p>${X.esc(x)}</p><div><button class="btn" data-mk="copiar" data-i="${i}">Copiar</button>${max ? `<small class="nota">${[...x].length} de ${max} letras</small>` : ""}</div>${nota ? `<small class="nota">${nota}</small>` : ""}</div>`).join("")}</div>`;
const revisar = () => P.usuario ? `<a class="btn" href="https://www.instagram.com/${encodeURIComponent(P.usuario)}/" target="_blank" rel="noopener">Ver en Instagram</a><a class="btn" href="https://www.tiktok.com/@${encodeURIComponent(P.usuario)}" target="_blank" rel="noopener">Ver en TikTok</a><a class="btn" href="https://www.youtube.com/@${encodeURIComponent(P.usuario)}" target="_blank" rel="noopener">Ver en YouTube</a>` : "";
const sec = (id, t, x) => `<section class="mk" id="mk-${id}"><h2>${t}</h2>${x}</section>`;
const lista = xs => `<ul>${xs.map(x => `<li>${x}</li>`).join("")}</ul>`;

let elegido = "mcosmo";
const detalle = () => {
  const d = distintivo(elegido), [f, c] = tonos(d), fam = COLORES[d.color[0]];
  return `<div class="mkGrande" style="background:${f};color:${c}">${vivo(d.id)}</div><div class="mkInfo"><h3>${d.nombre}</h3><p><b>${d.idea}.</b> ${d.porque}${d.fuente ? ` <a href="${d.fuente}" target="_blank" rel="noopener">Fuente</a>` : ""}</p>
    <div class="mkPar">${[["Fondo", f], ["Corona", c]].map(([t, x]) => `<button data-mk="color" data-v="${x}"><i style="background:${x}"></i><span>${t}<small>${x}</small></span></button>`).join("")}</div>
    <div class="btns"><button class="btn fuerte" data-mk="portadaDe">Hacer portada</button><button class="btn" data-mk="dPng">PNG</button><button class="btn" data-mk="dSvg">SVG</button><button class="btn" data-mk="dDest">Destacada</button></div><p class="nota">Familia ${fam.nombre.toLowerCase()}. El PNG y el SVG salen sin fondo.</p></div>`;
};
const baldosa = d => { const [f, c] = tonos(d); return `<button data-mk="distintivo" data-v="${d.id}" aria-pressed="${d.id === elegido}"><span style="background:${f};color:${c}">${vivo(d.id)}</span><b>${d.nombre}</b></button>`; };

export async function vista(x) {
  X = x;
  P = { serie: "coronometro", concurso: "mcosmo", banda: "", titulo: SERIES[0].titulo, pie: "", x: 50, y: 30, zoom: 100, usuario: "", nombre: "", ...AUTO, ...x.guardado("marca", {}) };
  P.usuario ||= "segunjavi"; P.nombre ||= "Según Javi";
  const pasos = x.guardado("marcaTareas", []);
  const S = [["distintivos", "Distintivos"], ["portada", "Crear portada"], ["uso", "En el perfil"], ["simbolo", "Símbolo"], ["color", "Color"], ["letra", "Letra"], ["destacadas", "Destacadas"], ["perfil", "Textos del perfil"], ["series", "Series"], ["voz", "Voz"], ["puntaje", "Puntaje"], ["reglas", "Reglas"], ["maquillaje", "Maquillaje"]];
  return `<div id="marca"><header class="mkHero"><div><h1><i>Según</i> Javi</h1><p>Una corona hecha de comillas: lo que pasó en el certamen, según Javi.</p></div>${vivo("marca")}</header>
  <nav class="fila mkNav" aria-label="Ir a una parte de la marca">${S.map(([i, t]) => `<button class="chip" data-ir="mk-${i}">${t}</button>`).join("")}</nav>
  ${sec("distintivos", "Un distintivo por concurso", `<p>Todas las coronas comparten la misma banda. Lo de arriba cuenta algo propio de cada concurso.</p><div class="mkDist"><div class="mkDetalle" id="mkDetalle" aria-live="polite">${detalle()}</div><div class="mkMuro">${DISTINTIVOS.map(baldosa).join("")}</div></div><p class="nota">Son dibujos propios, no logos oficiales. Úsalos para ordenar tu contenido, no para hablar en nombre de un concurso.</p>`)}
  ${sec("portada", "Crear portada", `<div class="mkEditor"><div class="mkVista"><canvas id="mkLienzo" role="img" aria-label="Vista previa de la portada"></canvas></div><div class="mkCampos">
    <div class="fila envuelve" role="group" aria-label="Serie">${SERIES.map(s => `<button class="chip" data-mk="serie" data-v="${s.id}" aria-pressed="${s.id === P.serie}">${s.serie}</button>`).join("")}</div>
    <label>Concurso<select id="mkConcurso">${DISTINTIVOS.map(d => `<option value="${d.id}" ${d.id === P.concurso ? "selected" : ""}>${d.id === "marca" ? "Ninguno en particular" : d.nombre}</option>`).join("")}</select></label>
    <label>Título<textarea id="mkTitulo" data-mkp="titulo" rows="2">${x.esc(P.titulo)}</textarea></label>
    <p class="nota">Pon *asteriscos* alrededor de lo que quieras en grueso. El resto va en fino. Sin asteriscos, lo elijo por ti.</p>
    <fieldset class="mkTipo"><legend>Letra y tamaño</legend>
      <canvas id="mkMini" width="540" height="480" aria-hidden="true"></canvas>
      <div class="mkDos">${[["lGrueso", "Letra gruesa"], ["lFino", "Letra fina"]].map(([k, t]) => `<label>${t}<select data-mkp="${k}">${Object.entries(LETRAS).map(([id, [n]]) => `<option value="${id}" ${id === P[k] ? "selected" : ""}>${n}</option>`).join("")}</select></label>`).join("")}</div>
      ${[["tGrueso", "Tamaño de lo grueso"], ["tFino", "Tamaño de lo fino"], ["tAbajo", "Tamaño de los textos de abajo"]].map(([k, t]) => `<label><span>${t} <output data-de="${k}">${P[k]} %</output></span><input type="range" min="50" max="${k === "tAbajo" ? 140 : 170}" step="5" data-mkp="${k}" value="${P[k]}"></label>`).join("")}
      <button class="btn" data-mk="auto">Volver a la letra original</button><p class="nota">100 % es el tamaño que mejor calza. Si agrandas mucho el título, el banner sube un poco sobre la foto. Lo que elijas queda guardado para tus próximas portadas.</p></fieldset>
    <label>Texto de abajo<input data-mkp="banda" value="${x.esc(P.banda)}" placeholder="${x.esc(serie(P.serie).serie)}"></label>
    <label>Segunda línea de abajo<input data-mkp="pie" value="${x.esc(P.pie)}" placeholder="Miss Cosmo 2026"></label>
    <label class="btn mkFoto">Poner una foto<input type="file" accept="image/*" id="mkFoto"></label>
    <div id="mkAjuste" ${imagen ? "" : "hidden"}><label>Acercar<input type="range" min="100" max="260" data-mkp="zoom" value="${P.zoom}"></label><label>Mover hacia los lados<input type="range" min="0" max="100" data-mkp="x" value="${P.x}"></label><label>Mover hacia arriba o abajo<input type="range" min="0" max="100" data-mkp="y" value="${P.y}"></label><button class="btn" data-mk="sinfoto">Quitar foto</button></div>
    <div class="btns">${P.para ? '<button class="btn fuerte" data-mk="aPropuesta">Guardar en la propuesta</button>' : ""}<button class="btn ${P.para ? "" : "fuerte"}" data-mk="bajar">Descargar portada</button></div><p class="nota">1080 × 1920. La foto ocupa 1080 × 1310 y el título queda dentro de lo que muestra la grilla de Instagram. Sin foto, ese espacio se descarga transparente, para ponerla sobre un video. Tu foto no sale de este dispositivo.</p></div></div>`)}
  ${sec("uso", "En el perfil", `<p>Toda portada lleva foto: es lo más grande. El banner ocupa menos de un tercio, con el color del concurso y su distintivo abajo a la derecha. Tu logo no va: ya está en el perfil.</p><div class="mkGrilla">${MUESTRA.map(([, c, t], i) => `<canvas data-muestra="${i}" role="img" aria-label="Portada de ejemplo: ${limpio(t)}, ${distintivo(c).nombre}"></canvas>`).join("")}</div><p class="nota">Títulos de ejemplo. La silueta marca dónde va tu foto.</p>`)}
  ${sec("simbolo", "Símbolo", `<p>Cuatro comillas, dos que abren y dos que cierran, paradas sobre una banda. Se leen como cita y como corona.</p><div class="mkSim">${SIMBOLOS.map(([n, c, f], i) => `<div><div style="background:${f};color:${c}">${vivo("marca")}</div><b>${n[0].toUpperCase() + n.slice(1)}</b><button class="btn" data-mk="png" data-i="${i}">PNG</button><button class="btn" data-mk="svg" data-i="${i}">SVG</button></div>`).join("")}</div>
    <div class="mkTam" aria-label="El símbolo en cuatro tamaños">${[96, 48, 32, 24].map(t => `<span><i style="width:${t}px">${vivo("marca")}</i><small>${t} px</small></span>`).join("")}</div>
    <h3>Cuatro reglas para dibujar una corona nueva</h3><dl class="mkCrit">${CRITERIOS.map(([a, b]) => `<div><dt>${a}</dt><dd>${b}</dd></div>`).join("")}</dl><button class="btn" data-mk="perfil">Foto de perfil provisoria</button>`)}
  ${sec("color", "Color", `<p>Rosa y burdeo son los de la marca. Cada concurso toma una de las seis familias. Toca un color para copiarlo.</p><div class="mkFam">${Object.values(COLORES).map(f => `<div><b>${f.nombre}</b>${[["claro", f.oscuro], ["medio", f === R ? "#fff" : f.oscuro], ["oscuro", f.claro]].map(([t, l]) => `<button data-mk="color" data-v="${f[t]}" style="background:${f[t]};color:${l}">${f[t]}</button>`).join("")}</div>`).join("")}</div><p class="nota">Una sola familia por pieza: claro con oscuro, o al revés. Los claros comparten luminosidad y los oscuros también, por eso combinan entre sí.</p>`)}
  ${sec("letra", "Letra", `<div class="mkLetras"><div><p class="mkLetra"><i>Le doy</i> un siete</p><p><b>Literata</b> para títulos, con dos voces: en grueso lo que importa, en cursiva fina lo que acompaña. Una sola idea en grueso por título. Tiene remates de revista, pero el trazo aguanta en chico.</p><a href="https://fonts.google.com/specimen/Literata" target="_blank" rel="noopener">Descargar Literata</a></div><div><p class="mkLetra sans">y te explico los tres que perdió</p><p><b>Instrument Sans</b> para todo lo demás: subtítulos, series, fechas y puntajes. En 500 o 600.</p><a href="https://fonts.google.com/specimen/Instrument+Sans" target="_blank" rel="noopener">Descargar Instrument Sans</a></div></div>`)}
  ${sec("destacadas", "Destacadas", `<p>Estas son por tema. Las de cada concurso se descargan desde su distintivo.</p><div class="mkDest">${TEMAS.map(([n, id, f, c], i) => `<button data-mk="destacada" data-i="${i}"><span style="background:${f};color:${c}">${vivo(id)}</span><b>${n}</b><small>Descargar</small></button>`).join("")}</div>`)}
  ${sec("perfil", "Textos del perfil", `<div class="mkDatos"><label>Tu usuario, sin @<input data-mkp="usuario" value="${x.esc(P.usuario)}" autocapitalize="none" autocorrect="off" spellcheck="false" placeholder="tuusuario"></label><label>Nombre que se muestra<input data-mkp="nombre" value="${x.esc(P.nombre)}" placeholder="Tu nombre o tu marca"></label></div><div class="btns" id="mkRevisar">${revisar()}</div>
    <div id="mkPerfil">${perfil()}</div><h3>Lo que falta</h3><div class="mkPasos">${PASOS.map((t, i) => `<label class="mkCheck"><input type="checkbox" data-paso="${i}" ${pasos.includes(i) ? "checked" : ""}> ${t}</label>`).join("")}</div>`)}
  ${sec("series", "Series", `<div class="lineas">${SERIES.map(s => `<div class="linea"><div><b>${s.serie}</b><small>${s.cuando} ${s.plazo}</small></div><button class="btn" data-mk="usar" data-v="${s.id}">Hacer portada</button></div>`).join("")}</div>`)}
  ${sec("voz", "Voz", `<p>Un comentario de sobremesa, con pruebas. Español que también se entienda en México y Colombia.</p><div class="mkVoz">${[["«El corte está bien; la tela la traiciona.»", "«Se ve gorda con eso.»"], ["«Lo dijo ella en Mega. Confirmado no está.»", "«Me contaron que ya firmó.»"], ["«Le doy un siete, y te explico los tres que perdió.»", "«Divina, regia, espectacular, reina.»"], ["«Me equivoqué con mi top. Lo reviso.»", "«Yo siempre lo dije.»"]].map(([a, b]) => `<p><b>Sí</b> ${a}</p><p><b>No</b> ${b}</p>`).join("")}</div>
    <div class="dosCol"><section><h3>Aperturas</h3>${lista(["«Hay que hablar de este vestido.»", "«Punto perdido: la tela.»", "«Le preguntaron si iría a Miss Universo Chile. Esto respondió.»"])}</section><section><h3>Cierres</h3>${lista(["Una sola pregunta, que se responda con un nombre o un número.", "«¿Cuánto le pones tú?»", "«¿A quién quitas?»"])}</section><section><h3>Palabras tuyas</h3><p>corona, banda, costura, silueta, caída, puesta en escena, pase directo, primer corte, punto perdido</p></section><section><h3>Palabras que no van</h3><p>gorda, flaca, operada, vieja, regalada, «la más linda», «no van a creer», impactante, «filtrado» sin fuente</p></section></div>`)}
  ${sec("puntaje", "Puntaje de un look", `<ol class="mkPuntos">${[["Silueta", "¿Favorece el movimiento y la proporción?"], ["Tela y costura", "¿Cae bien? ¿Se ven tirones, cierres o dobladillos?"], ["Color", "¿Funciona con la luz del escenario y con la banda?"], ["Cara y pelo", "¿Cuentan lo mismo que el vestido?"], ["Momento", "¿Es para esta prueba?"]].map(([a, b]) => `<li><b>${a}</b> ${b}</li>`).join("")}</ol><p>Dos puntos por criterio, diez en total. Di siempre cuál se perdió y por qué: ahí nace la discusión.</p>`)}
  ${sec("reglas", "Reglas", `<div class="dosCol"><section><h3>Nunca</h3>${lista(["Comentar cuerpos, peso, cirugías o edad.", "Usar denuncias, salud o conflictos familiares como contenido.", "Hablar de menores. Miss Mundo Chile acepta desde los 17: confirma la edad primero.", "Contar un rumor como hecho.", "Copiar el guion de otra cuenta."])}</section><section><h3>Siempre</h3>${lista(["Dar crédito en pantalla a fotos y videos ajenos, con tu voz e imagen encima.", "Marcar la publicidad y los regalos.", "Revisar los subtítulos.", "Decir quién lo dijo y cuándo.", "Corregir en un comentario fijado, sin borrar."])}</section></div>`)}
  ${sec("maquillaje", "Maquillaje, si te dan ganas", `<p>Es un extra para que te recuerden, no una obligación. Repite un solo detalle en todos los videos, como un delineado de tres puntas, y saca los otros colores de la familia del concurso. Si un resultado acaba de salir, graba sin maquillaje: la rapidez manda.</p><div class="mkTonos">${["mcosmo", "chile", "mu", "ms", "vina"].map(id => { const d = distintivo(id), f = COLORES[d.color[0]]; return `<div><span style="color:${f.oscuro};background:${f.claro}">${vivo(id)}</span><b>${d.nombre}</b><i style="background:${f.claro}"></i><i style="background:${f.medio}"></i><i style="background:${f.oscuro}"></i><small>párpado, acento y delineado</small></div>`; }).join("")}</div>`)}</div>`;
}

let llega = false;   // viene de «Hacer portada» en una sugerencia
export function preparar(guardar, guardado, s) {   // deja lista la portada de una sugerencia
  const k = s.grupo ? (s.grupo === "chile" ? "sf-chile" : s.grupo) : s.puesto, [id, banda] = PARA[k] || PARA.opinion;
  const c = k.endsWith("chile") ? "chile" : DISTINTIVOS.find(d => d.clave?.test(s.titulo))?.id || "marca";
  llega = true; guardar("marca", { ...guardado("marca", {}), serie: id, concurso: c, banda: banda || "", titulo: s.titulo, pie: "", para: s.id });
}
async function refrescar() {
  const yo = ++cola, c = document.createElement("canvas");
  await pintar(c, P, imagen, true);
  const l = document.querySelector("#mkLienzo"); if (yo !== cola || !l) return;   // llegó otro cambio
  l.width = AN; l.height = AL; l.getContext("2d").drawImage(c, 0, 0);
  const m = document.querySelector("#mkMini").getContext("2d"); m.clearRect(0, 0, 540, 480); m.drawImage(c, 0, 960, AN, 960, 0, 0, 540, 480);   // en el teléfono, la vista grande queda lejos de los controles
}
export function montar() {
  const r = document.querySelector("#marca"), q = s => r.querySelector(s), slug = t => t.normalize("NFKD").replace(/[^\w ]/g, "").trim().toLowerCase().replace(/\s+/g, "-").slice(0, 50) || "portada";
  refrescar();
  r.querySelectorAll("[data-muestra]").forEach(async l => {   // chicas, para no gastar memoria en el teléfono
    const [s, c, titulo] = MUESTRA[l.dataset.muestra], t = document.createElement("canvas");
    await pintar(t, { serie: s, concurso: c, titulo, banda: "", pie: "" }, null, true);
    l.width = 540; l.height = 720; l.getContext("2d").drawImage(t, 0, 240, AN, 1440, 0, 0, 540, 720); t.width = 0;
  });
  if (llega) { llega = false; requestAnimationFrame(() => q("#mk-portada").scrollIntoView()); }
  const conCorona = id => { P.concurso = q("#mkConcurso").value = id; };
  const verPortada = () => q("#mk-portada").scrollIntoView({ behavior: "smooth" });
  const elegir = id => {
    const antes = serie(P.serie), s = serie(id);
    if (!P.titulo.trim() || P.titulo === antes.titulo) q("#mkTitulo").value = P.titulo = s.titulo;
    P.serie = id; conCorona(s.con); P.banda = ""; q("[data-mkp=banda]").value = ""; q("[data-mkp=banda]").placeholder = s.serie;
    r.querySelectorAll("[data-mk=serie]").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === id)); X.guardar("marca", P); refrescar();
  };
  r.addEventListener("input", e => {
    const k = e.target.dataset.mkp; if (!k) return;
    P[k] = e.target.type === "checkbox" ? e.target.checked : e.target.type === "range" ? +e.target.value : k === "usuario" ? e.target.value.trim().replace(/^@/, "").replace(/[^\w.]/g, "") : e.target.value;
    if (e.target.type === "range") { const o = q(`[data-de=${k}]`); if (o) o.textContent = `${P[k]} %`; }
    X.guardar("marca", P);
    if (k === "usuario" || k === "nombre") { q("#mkPerfil").innerHTML = perfil(); q("#mkRevisar").innerHTML = revisar(); } else refrescar();
  });
  r.addEventListener("change", async e => {
    if (e.target.id === "mkConcurso") { conCorona(e.target.value); X.guardar("marca", P); return refrescar(); }
    if (e.target.dataset.paso) return X.guardar("marcaTareas", [...r.querySelectorAll("[data-paso]:checked")].map(i => +i.dataset.paso));
    if (e.target.id !== "mkFoto" || !e.target.files[0]) return;
    const i = new Image(), u = URL.createObjectURL(e.target.files[0]);
    i.onload = () => { imagen = i; q("#mkAjuste").hidden = false; refrescar(); };
    i.onerror = () => X.avisar("No se pudo abrir esa foto. Prueba con JPG o PNG"); i.src = u; e.target.value = "";
  });
  r.addEventListener("click", async e => {
    const b = e.target.closest("[data-mk]"); if (!b) return;
    const k = b.dataset.mk, i = +b.dataset.i;
    if (k === "serie") return elegir(b.dataset.v);
    if (k === "usar") { elegir(b.dataset.v); return verPortada(); }
    if (k === "distintivo") { elegido = b.dataset.v; r.querySelectorAll("[data-mk=distintivo]").forEach(y => y.setAttribute("aria-pressed", y === b)); q("#mkDetalle").innerHTML = detalle(); return q("#mkDetalle").scrollIntoView({ block: "nearest", behavior: "smooth" }); }
    if (k === "portadaDe") { conCorona(elegido); X.guardar("marca", P); refrescar(); return verPortada(); }
    if (k[0] === "d" && k !== "destacada") {
      const d = distintivo(elegido), [f, c] = tonos(d), nombre = `corona-${slug(d.nombre)}`;
      if (k === "dSvg") return X.entregar([new File([svg(1200, 1200, corona(d.id, c))], `${nombre}.svg`, { type: "image/svg+xml" })], "Distintivo descargado");
      return X.entregar([k === "dPng" ? await plana(1200, 1200, "", svg(1200, 1200, corona(d.id, c)), 1200, `${nombre}.png`) : await plana(AN, AL, f, svg(560, 560, corona(d.id, c)), 560, `destacada-${slug(d.nombre)}.png`)], "Distintivo descargado");
    }
    if (k === "copiar") return X.copiar(textos()[i][1], "Texto copiado");
    if (k === "color") return X.copiar(b.dataset.v, `${b.dataset.v} copiado`);
    if (k === "auto") { Object.assign(P, AUTO); X.guardar("marca", P); for (const [n, v] of Object.entries(AUTO)) { q(`[data-mkp=${n}]`).value = v; const o = q(`[data-de=${n}]`); if (o) o.textContent = `${v} %`; } return refrescar(); }
    if (k === "sinfoto") { imagen = null; q("#mkAjuste").hidden = true; return refrescar(); }
    if (k === "aPropuesta" && !imagen) return X.avisar("Falta la foto. Agrégala y la guardo");
    if (k === "aPropuesta") { const c = document.createElement("canvas"); await pintar(c, P, imagen); return X.dejar(P.para, await archivo(c, `portada-${slug(P.titulo)}.png`)).then(() => { delete P.para; X.guardar("marca", P); X.avisar("Portada guardada en la propuesta"); }, () => X.avisar("No se pudo guardar. Descárgala y agrégala desde la propuesta")); }
    if (k === "bajar") { const c = document.createElement("canvas"); await pintar(c, P, imagen); return X.entregar([await archivo(c, `portada-${slug(P.titulo)}.png`)], imagen ? "Portada descargada" : "Descargada con el espacio de la foto transparente"); }
    if (k === "png") return X.entregar([await plana(1200, 1200, "", svg(1200, 1200, corona("marca", SIMBOLOS[i][1])), 1200, `simbolo-${SIMBOLOS[i][0]}.png`)], "Símbolo descargado");
    if (k === "svg") return X.entregar([new File([svg(1200, 1200, corona("marca", SIMBOLOS[i][1]))], `simbolo-${SIMBOLOS[i][0]}.svg`, { type: "image/svg+xml" })], "Símbolo descargado");
    if (k === "perfil") return X.entregar([await plana(1080, 1080, R.claro, svg(680, 680, corona("marca", R.oscuro)), 680, "perfil-provisorio.png")], "Imagen descargada");
    if (k === "destacada") { const [n, id, f, c] = TEMAS[i]; return X.entregar([await plana(AN, AL, f, svg(560, 560, corona(id, c)), 560, `destacada-${slug(n)}.png`)], "Destacada descargada"); }
  });
}
