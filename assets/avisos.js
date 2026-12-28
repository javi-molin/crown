/* Avisos: la lista de lo que pasó y la activación en este teléfono.
   El teléfono crea su propia clave. Va una sola vez a los secretos de GitHub (AVISOS) y nunca al repositorio. */
export const TIPOS = {
  polemica: ["Dramas y renuncias", "Destituciones, renuncias, polémicas y comunicados oficiales", "#ff6b8b"],
  resultado: ["Finales y ganadoras", "Una hora antes de cada final y cuando hay reina. También de noche", "#f0c75e"],
  agenda: ["Agenda", "Resumen de la mañana y una hora antes de cada actividad con hora", "#5ad1e6"],
  plazo: ["Ideas por vencer", "En la tarde, si todavía alcanzas a subir algo importante", "#8ed15a"],
  chile: ["Chile", "Nombres que varios medios chilenos repiten el mismo día", "#ff8b7e"],
  video: ["Tus videos", "Cuando uno sube mucho más rápido que los demás", "#c7a2ff"],
};
const b64 = b => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const bytes = s => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), c => c.charCodeAt(0));
const iphone = () => /iPhone|iPad|iPod/.test(navigator.userAgent) || navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1;
const instalada = () => navigator.standalone || matchMedia("(display-mode:standalone)").matches;
const sirve = () => "PushManager" in window && "Notification" in window && "serviceWorker" in navigator;
let K;

async function estado() {
  if (!sirve()) return iphone() && !instalada() ? "instalar" : "no";
  if (Notification.permission === "denied") return "negado";
  const g = K.guardado("avisos", null), s = await (await navigator.serviceWorker.getRegistration())?.pushManager.getSubscription();
  if (!g) return "nuevo";
  if (!s || s.endpoint !== g.e) return "cortado";
  const u = await ultimo();
  return u && u.cuando > g.desde ? "listo" : "pegar";
}
export async function ultimo() { try { return await (await (await caches.open("crown-avisos")).match("ultimo"))?.json(); } catch { return null; } }

async function activar(q) {
  if (await Notification.requestPermission() !== "granted") return K.avisar("Sin tu permiso no pueden llegar avisos");
  const reg = await navigator.serviceWorker.ready, vieja = await reg.pushManager.getSubscription();
  if (vieja) await vieja.unsubscribe();
  const par = await crypto.subtle.generateKey({ name: "ECDSA", namedCurve: "P-256" }, true, ["sign"]);
  const pub = new Uint8Array(await crypto.subtle.exportKey("raw", par.publicKey)), k = (await crypto.subtle.exportKey("jwk", par.privateKey)).d;
  const s = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: pub });
  K.guardar("avisos", { e: s.endpoint, k, u: b64(s.getKey("p256dh")), a: b64(s.getKey("auth")), q, desde: Date.now() });
}
function clave() { const { e, k, u, a, q } = K.guardado("avisos", {}); return b64(new TextEncoder().encode(JSON.stringify({ e, k, u, a, q }))); }

const casillas = q => `<fieldset class="casillas"><legend>Qué quieres que te avise</legend>${Object.entries(TIPOS).map(([t, [n, d]]) => `<label><input type="checkbox" value="${t}" ${!q || q.includes(t) ? "checked" : ""}><span><b>${n}</b><small>${d}</small></span></label>`).join("")}</fieldset>`;
function panel(e, u) {
  const g = K.guardado("avisos", null), sec = `https://github.com/${K.repo}/settings/secrets/actions`;
  if (e === "instalar") return `<h2>Primero, guarda CROWN en tu pantalla de inicio</h2><p>El iPhone solo permite avisos a las apps guardadas.</p><ol><li>En Safari, toca <b>Compartir</b> y luego <b>Agregar a inicio</b>.</li><li>Abre CROWN desde su ícono nuevo.</li><li>Vuelve a esta pestaña y toca <b>Activar avisos</b>.</li></ol>`;
  if (e === "no") return `<h2>Este navegador no admite avisos</h2><p>${iphone() ? "Necesitas iOS 16.4 o posterior. Actualiza en Ajustes, General, Actualización de software." : "Ábrelo desde tu teléfono, en Chrome (Android) o en Safari (iPhone)."}</p>`;
  if (e === "negado") return `<h2>Los avisos están bloqueados</h2><p>Permítelos en los ajustes del teléfono: ${iphone() ? "Ajustes, Notificaciones, CROWN" : "mantén presionado el ícono de CROWN, Información, Notificaciones"}. Después vuelve aquí.</p>`;
  if (e === "listo") return `<h2>Avisos activados en este dispositivo</h2><p>El último llegó ${K.hace(new Date(u.cuando).toISOString())}. De 23:00 a 8:00 solo suenan las finales y las ganadoras; el resto espera a la mañana.</p><details><summary>Cambiar qué te avisa</summary>${casillas(g.q)}<p class="nota">Al cambiarlo hay que pegar la clave nueva en GitHub.</p><button class="btn" data-av="tipos">Guardar y copiar la clave</button></details>`;
  if (e === "pegar") return `<h2>Falta un paso: pegar tu clave en GitHub</h2><p>Se hace una sola vez. Es lo que le permite al robot escribirle a este teléfono.</p><ol class="pasos">
      <li><p>Copia tu clave. No la compartas.</p><button class="btn fuerte" data-av="copiar">Copiar mi clave</button></li>
      <li><p>Abre GitHub. En <b>Name</b> escribe <b>AVISOS</b>, en <b>Secret</b> pega la clave y toca <b>Add secret</b>.</p><a class="btn" href="${sec}/new" target="_blank" rel="noopener">Abrir GitHub</a><p class="nota">Si AVISOS ya existe, <a href="${sec}/AVISOS" target="_blank" rel="noopener">reemplázala aquí</a>.</p></li>
      <li><p>Pide una prueba: se abre GitHub, toca <b>Create</b> y el aviso llega en un minuto o dos.</p><a class="btn" href="https://github.com/${K.repo}/issues/new?title=${encodeURIComponent("probar avisos")}&body=${encodeURIComponent("Toca «Create». El aviso llega en un minuto o dos y esto se cierra solo.")}" target="_blank" rel="noopener">Enviar una prueba</a></li></ol>
      <p class="nota"><button class="enlace" data-av="nuevo">Empezar de nuevo</button></p>`;
  return `<h2>${e === "cortado" ? "Este teléfono dejó de recibir avisos" : "Recibe avisos en este teléfono"}</h2><p>${e === "cortado" ? "El sistema renovó la conexión. Actívalos otra vez y pega la clave nueva." : "Te llega solo lo importante: pocos avisos al día y ninguno de noche, salvo finales y ganadoras."}</p>${iphone() && !instalada() ? "" : casillas(g?.q)}<button class="btn fuerte" data-av="activar">Activar avisos</button>`;
}
export async function vista(k, d, id) {
  K = k;
  const [e, u] = [await estado(), await ultimo()], antes = k.guardado("avisosVistos", ""), xs = d?.lista || [];
  if (xs[0]) k.guardar("avisosVistos", xs[0].cuando);
  navigator.clearAppBadge?.();
  return `<h1>Avisos</h1><section class="avisar" id="activar">${panel(e, u)}</section>
    <h2 class="bloque">Lo último</h2>${xs.length ? `<div class="lineas">${xs.map(x => `<a class="linea aviso${x.id === id ? " este" : ""}" href="${k.esc(x.u)}" ${x.u.startsWith("#") ? "" : 'target="_blank" rel="noopener"'} style="--c:${TIPOS[x.tipo]?.[2]}"><div><small><i></i>${TIPOS[x.tipo]?.[0] || ""} · ${k.hace(x.cuando)}${x.cuando > antes && antes ? ' · <b class="nuevo">Nuevo</b>' : ""}</small><b>${k.esc(x.t)}</b><small>${k.esc(x.b)}</small></div><span>${x.u.startsWith("#") ? "Ver" : "Leer"}</span></a>`).join("")}</div>` : '<p class="vacio">Nada importante por ahora. El robot revisa cada 10 a 20 minutos.</p>'}`;
}
export function montar(repintar) {
  document.querySelector(".aviso.este")?.scrollIntoView({ block: "center" });
  document.getElementById("activar")?.addEventListener("click", async ev => {
    const b = ev.target.closest("[data-av]"); if (!b) return;
    const q = [...document.querySelectorAll("#activar input:checked")].map(x => x.value);
    if (b.dataset.av === "copiar") return K.copiar(clave(), "Clave copiada");
    if (b.dataset.av === "nuevo") { K.guardar("avisos", null); return repintar(); }
    if (!q.length) return K.avisar("Elige al menos un tipo de aviso");
    b.disabled = true;
    try {
      if (b.dataset.av === "tipos") { K.guardar("avisos", { ...K.guardado("avisos", {}), q, desde: Date.now() }); await K.copiar(clave(), "Clave nueva copiada"); }
      else await activar(q);
    } catch (e) { K.avisar(`No se pudo activar: ${e.message}`); }
    repintar();
  });
}
