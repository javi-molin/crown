/* Coronas: el símbolo de la marca y el distintivo de cada concurso.
   Todas comparten la misma banda curva y la misma cuadrícula de 120 × 120; solo cambia lo que va arriba.
   lleno = lo que se pinta · hueco = lo que se recorta, para que sirvan sobre cualquier fondo. */
const BANDA = '<path d="M13 90Q60 106 107 90L104 102Q60 117.500 16 102Z"/>';
const n = x => +x.toFixed(2);
const espejo = x => x + `<g transform="matrix(-1 0 0 1 120 0)">${x}</g>`;
const gira = (x, a, cx, cy) => `<g transform="rotate(${a} ${cx} ${cy})">${x}</g>`;
const abanico = (x, angulos, cy) => angulos.map(a => gira(x, a, 60, cy)).join("");
const bola = (x, y, r) => `<circle cx="${x}" cy="${y}" r="${r}"/>`;
const rombo = (x, y, a, b) => `<path d="M${x} ${n(y - b)}L${n(x + a)} ${y}L${x} ${n(y + b)}L${n(x - a)} ${y}Z"/>`;
const hoja = (x, y, a, l) => `<path d="M${x} ${y}C${x - a} ${n(y - l * .35)} ${x - a} ${n(y - l * .68)} ${x} ${y - l}C${x + a} ${n(y - l * .68)} ${x + a} ${n(y - l * .35)} ${x} ${y}Z"/>`;
const linea = (d, g) => `<path d="${d}" fill="none" stroke="currentColor" stroke-width="${g}" stroke-linecap="round" stroke-linejoin="round"/>`;
const estrella = (x, y, r, k = .42) => `<path d="M${Array.from({ length: 10 }, (_, i) => { const a = Math.PI * i / 5, q = i % 2 ? r * k : r; return `${n(x + q * Math.sin(a))} ${n(y - q * Math.cos(a))}`; }).join("L")}Z"/>`;
const comilla = (x, y, k) => `<path transform="translate(${x} ${y}) scale(${k})" d="M-13 0A13 13 0 1 1 12.700 2.700C11 19 6 32 -5 43C-1 32 1 23 .5 13A13 13 0 0 1 -13 0Z"/>`;   // la bola es la perla; la cola, la punta de la corona

const ALAS = [-60, -40, -20, 0, 20, 40, 60];
export const FORMAS = {
  marca: { lleno: "" },
  mu: { lleno: abanico(hoja(60, 73, 8.500, 47), ALAS, 92) + '<path d="M42 88.500A18.500 18.500 0 0 1 78 88.500Q60 93 42 88.500Z"/>', hueco: abanico(bola(60, 40, 2.900), ALAS, 92) },
  mw: { lleno: espejo(rombo(50.500, 56, 8.500, 32) + rombo(32, 62, 8.500, 23) + rombo(14.500, 68, 7.500, 15)) },
  mi: { lleno: "" },
  me: { lleno: "" }, mgi: { lleno: "" }, ms: { lleno: "" }, mcosmo: { lleno: "" }, mcharm: { lleno: "" }, rh: { lleno: "" }, meco: { lleno: "" }, mglobal: { lleno: "" }, mglobe: { lleno: "" }, chile: { lleno: "" }, vina: { lleno: "" }, looks: { lleno: "" }, puntaje: { lleno: "" }, gana: { lleno: "" }, opinion: { lleno: "" },
};
{
  const F = FORMAS, arcos = (x, y) => [22.500, 14, 5.500].map(r => linea(`M${x - r} ${y}A${r} ${r} 0 0 1 ${x + r} ${y}`, 5)).join("");
  F.marca.lleno = espejo(comilla(43, 35, 1.120) + comilla(17, 50, .8));
  F.mi.lleno = espejo(arcos(35, 85)) + arcos(60, 56);
  F.me.lleno = espejo(gira(hoja(60, 88, 17, 56), -62, 60, 88)) + Array.from({ length: 6 }, (_, i) => bola(n(60 + 16.500 * Math.sin(i * Math.PI / 3)), n(40 - 16.500 * Math.cos(i * Math.PI / 3)), 6.800)).join("") + '<path d="M57.500 66h5v24h-5z"/>';
  F.me.hueco = espejo(gira(linea("M60 84V48", 2.600), -62, 60, 88));
  const aguja = (x, y, k) => `<g transform="translate(${x} ${y}) scale(${k})"><path d="M0 -78C2 -52 4 -44 7 -38H-7C-4 -44 -2 -52 0 -78Z"/><path d="M-8 -34H8C9 -26 12 -21 16 -17H-16C-12 -21 -9 -26 -8 -34Z"/><path d="M-17 -13H17L18.500 0H-18.500Z"/></g>`;
  F.mgi.lleno = aguja(60, 89, 1) + espejo(aguja(26, 85.500, .66));
  const flor = (x, y, r, k = 6) => Array.from({ length: k }, (_, i) => gira(`<ellipse cx="${x}" cy="${n(y - r * .62)}" rx="${n(r * .29)}" ry="${n(r * .4)}"/>`, i * 360 / k, x, y)).join("");
  F.ms.lleno = flor(60, 46, 34) + bola(60, 46, 5) + espejo(flor(19, 71, 16) + bola(19, 71, 2.600));
  const gema = (x, y, a) => `<path transform="translate(${x} ${y}) rotate(${a})" d="M-8.500 0Q0 -8.400 8.500 0Q0 8.400 -8.500 0Z"/>`;
  F.mcosmo.lleno = bola(60, 45, 26) + gira(linea("M33 38C8 38 6 53 60 53C114 53 112 38 87 38", 5), -18, 60, 45) + espejo(gema(21.500, 83.500, 14) + gema(40.500, 87.300, 8)) + gema(60, 88.600, 0);
  F.mcosmo.hueco = gira(linea("M31 46C42 47.500 78 47.500 89 46", 3), -18, 60, 45);
  F.mcharm.lleno = linea("M20 84C20 10 100 10 100 84", 5) + '<path d="M60 82C40 68 37 58 42.500 51.500C48 45.500 57 48 60 55C63 48 72 45.500 77.500 51.500C83 58 80 68 60 82Z"/>' + linea("M60 29V50", 3.500) + espejo(linea("M34 43V56", 3) + bola(34, 62, 5.500));
  F.rh.lleno = '<path d="M36 87A24 24 0 0 1 84 87Q60 92.500 36 87Z"/>' + abanico('<path d="M60 20L65.500 56H54.500Z"/>', [-62, -31, 0, 31, 62], 86) + abanico(bola(60, 41, 3.800), [-46.500, -15.500, 15.500, 46.500], 86);
  F.meco.lleno = '<path d="M60 90C38 70 42 40 60 16C78 40 82 70 60 90Z"/>' + espejo('<path d="M52 90C28 84 24 56 28 32C38 38 42 44 43.500 50C41 64 44 80 52 90Z"/><path d="M42 88C20 86 11 72 9 54C15 55 20 58 24 62C26 74 32 83 42 88Z"/>');
  F.mglobal.lleno = [[60, 89, 40], [33, 86.500, 56], [87, 86.500, 56]].map(([x, y, h]) => linea(`M${x - 18} ${y}V${h}A18 18 0 0 1 ${x + 18} ${h}V${y}`, 5) + bola(x, h - 26, 5)).join("");
  F.mglobe.lleno = bola(60, 48, 25) + linea("M82 17A38 38 0 0 1 60 86", 4.500) + bola(82, 17, 4) + '<path d="M57.750 84H62.250L68 92H52Z"/>';
  F.mglobe.hueco = gira(linea("M60 20V76M60 22C44 34 44 62 60 74M60 22C76 34 76 62 60 74M34 48H86", 2.600), 24, 60, 48);
  F.chile.lleno = '<path d="M12 85L31 55L41 68L60 44L79 68L89 55L108 85Q60 100 12 85Z"/>' + estrella(60, 24, 16);
  F.looks.lleno = '<path d="M50 16L55 27Q60 31 65 27L70 16L74 17L72 34Q67 44 69 50C76 62 88 74 95 86.500Q60 97 25 86.500C32 74 44 62 51 50Q53 44 48 34L46 17Z"/>';
  F.looks.hueco = linea("M50 48.500H70", 3) + espejo(linea("M55 60Q50 76 43 90", 2.600));
  F.puntaje.lleno = abanico('<path d="M56 26H64L62.500 42H57.500Z"/>', [-66, -44, -22, 0, 22, 44, 66], 84) + gira('<path d="M60 48L65 84H55Z"/>', 33, 60, 84) + bola(60, 82, 9);
  F.gana.lleno = '<path d="M45 45H75V91Q60 93.500 45 91Z"/><path d="M14 66H40V90Q26 88 14 84.500Z"/><path d="M80 56H106V84.500Q94 88 80 90Z"/>' + bola(60, 31, 8.500) + bola(27, 55, 6) + bola(93, 45, 6);
  F.opinion.lleno = '<path d="M44 32A16 16 0 0 1 76 32V46A16 16 0 0 1 44 46Z"/>' + linea("M33 44V46A27 27 0 0 0 87 46V44M60 73V88", 5);
  F.opinion.hueco = linea("M44 39H76", 3);
  F.vina.lleno = espejo('<path d="M60 66C54 50 42 41 6 45C18 32 46 24 60 46Z"/>') + '<path d="M60 40C68 44 67 58 60 72C53 58 52 44 60 40Z"/>' + espejo(linea("M20 78Q26.500 86 33.500 80Q40 89 47 82.500Q53 90 60 83", 4));
}

/* Seis familias de color con tres tonos cada una. Todas las claras tienen la misma luminosidad, y todas las oscuras también:
   por eso cualquier par se ve de la misma marca. */
export const COLORES = {
  rosa: { nombre: "Rosa", claro: "#ffc3d2", medio: "#b81e5d", oscuro: "#4e0f28" },
  coral: { nombre: "Coral", claro: "#fec8b3", medio: "#ee7746", oscuro: "#4e1700" },
  oro: { nombre: "Oro", claro: "#ead49d", medio: "#c39810", oscuro: "#382900" },
  verde: { nombre: "Verde", claro: "#b3e4bc", medio: "#69b27a", oscuro: "#003613" },
  azul: { nombre: "Azul", claro: "#b3dbff", medio: "#4fa6e9", oscuro: "#002e4d" },
  lila: { nombre: "Lila", claro: "#e4c9fd", medio: "#b785e1", oscuro: "#381a4f" },
};
/* color = [familia, tono del fondo, tono de la figura] · clave = cómo se reconoce el concurso en un título */
export const DISTINTIVOS = [
  { id: "mu", nombre: "Miss Universo", color: ["oro", "claro", "oscuro"], idea: "Siete plumas de fénix", porque: "Las mismas siete que tenía la corona Mikimoto.", fuente: "https://en.wikipedia.org/wiki/Mikimoto_Crown", clave: /miss univers/i },
  { id: "mw", nombre: "Miss Mundo", color: ["azul", "claro", "oscuro"], idea: "Seis rombos", porque: "La Corona Azul lleva seis en la base, por los continentes.", fuente: "https://www.nationthailand.com/life/entertainment/40050727", clave: /miss (mundo|world)/i },
  { id: "mi", nombre: "Miss International", color: ["coral", "claro", "oscuro"], idea: "Tres olas seigaiha", porque: "Un patrón tradicional de Japón, la casa del concurso.", clave: /miss interna/i },
  { id: "me", nombre: "Miss Earth", color: ["verde", "claro", "oscuro"], idea: "Seis perlas y dos hojas", porque: "Su corona actual lleva seis perlas en círculo, por los ciclos de la Tierra.", fuente: "https://en.wikipedia.org/wiki/Miss_Earth", clave: /miss (earth|tierra)/i },
  { id: "mgi", nombre: "Miss Grand International", color: ["oro", "oscuro", "claro"], idea: "Tres agujas de templo", porque: "Se organiza desde Bangkok, y su corona es dorada.", fuente: "https://en.wikipedia.org/wiki/Miss_Grand_International", clave: /miss grand/i },
  { id: "ms", nombre: "Miss Supranational", color: ["lila", "claro", "oscuro"], idea: "Una flor y dos brotes", porque: "Por la corona Blue Blossom, en el morado que estrenaron en 2026.", fuente: "https://en.wikipedia.org/wiki/Miss_and_Mister_Supranational", clave: /supranational/i },
  { id: "mcosmo", nombre: "Miss Cosmo", color: ["azul", "oscuro", "claro"], idea: "Un planeta con anillo", porque: "Abajo, una fila de zafiros en corte marquesa, como los de su tiara.", fuente: "https://en.wikipedia.org/wiki/Miss_Cosmo", clave: /miss cosmo/i },
  { id: "mcharm", nombre: "Miss Charm", color: ["rosa", "claro", "medio"], idea: "Tres dijes que cuelgan", porque: "«Charm» es encanto, y también es dije.", clave: /miss charm/i },
  { id: "rh", nombre: "Reina Hispanoamericana", color: ["coral", "oscuro", "claro"], idea: "Un sol que sale", porque: "Nació como Reina Sudamericana, y el sol se repite en las banderas de la región.", fuente: "https://en.wikipedia.org/wiki/Reina_Hispanoamericana", clave: /hispanoamericana/i },
  { id: "meco", nombre: "Miss Eco International", color: ["verde", "oscuro", "claro"], idea: "Un loto egipcio", porque: "Naturaleza, y Egipto, donde se hace.", fuente: "https://en.wikipedia.org/wiki/Miss_Eco_International_2025", clave: /miss eco/i },
  { id: "mglobal", nombre: "Miss Global", color: ["lila", "oscuro", "claro"], idea: "Tres arcos que se cruzan", porque: "Su propósito habla de abrazar culturas.", fuente: "https://wikiwand.com/en/articles/Miss_Global", clave: /miss global/i },
  { id: "mglobe", nombre: "The Miss Globe", color: ["azul", "medio", "oscuro"], idea: "Un globo terráqueo", porque: "Aquí lo literal es lo más fácil de reconocer.", clave: /miss globe/i },
  { id: "chile", nombre: "Chile", color: ["rosa", "medio", "claro"], idea: "Cordillera y estrella", porque: "Para la chilena en carrera y todas las coronas nacionales.", clave: /chile/i },
  { id: "vina", nombre: "Gala de Viña", color: ["coral", "medio", "oscuro"], idea: "Una gaviota sobre el mar", porque: "Por la Gaviota del Festival de Viña.", clave: /viña/i },
  { id: "marca", nombre: "Según Javi", color: ["rosa", "claro", "oscuro"], idea: "Cuatro comillas", porque: "Para todo lo que no es de un solo concurso." },
];
export const distintivo = id => DISTINTIVOS.find(d => d.id === id) || DISTINTIVOS.at(-1);
export const tonos = d => d.color.slice(1).map(t => COLORES[d.color[0]][t]);
let cuenta = 0;
export function corona(id, color, extra = "") {   // el dibujo, sin <svg>
  const f = FORMAS[id] || FORMAS.marca, k = "co" + cuenta++;
  return `${f.hueco ? `<defs><mask id="${k}" maskUnits="userSpaceOnUse" x="0" y="0" width="120" height="120"><path fill="#fff" d="M0 0H120V120H0Z"/><g fill="#000" color="#000">${f.hueco}</g></mask></defs>` : ""}<g fill="${color}" color="${color}"${extra}>${BANDA}<g${f.hueco ? ` mask="url(#${k})"` : ""}>${f.lleno}</g></g>`;
}
