/* Deja cada archivo en el menor peso que no se nota a la vista, dentro del teléfono.
   Medido con dos videos del archivo llevados a 1080 × 1920: HEVC a 6 Mbps y H.264 a 8 Mbps quedan a menos de 0,01 de SSIM de 14 Mbps.
   Instagram publica a 1080 de ancho, así que un 4K se baja a eso. Nunca se agranda ni se cambian los cuadros por segundo. */
const LARGO = 1920, CORTO = 1080, AHORRO = .75;   // si no baja al menos un 25%, se deja el original: recomprimir también gasta calidad
const BASE = { hevc: 6e6, avc: 8e6 };             // bits por segundo a 1080 × 1920 y 30 cuadros
const par = n => Math.max(2, Math.round(n / 2) * 2);
const escala = (w, h) => Math.min(1, LARGO / Math.max(w, h), CORTO / Math.min(w, h));
const cambiaExt = (n, e) => n.replace(/\.[^.]*$/, "") + "." + e;

export async function imagen(f) {
  const b = await createImageBitmap(f), e = escala(b.width, b.height), c = document.createElement("canvas");
  c.width = Math.round(b.width * e); c.height = Math.round(b.height * e);
  const x = c.getContext("2d"); x.fillStyle = "#fff"; x.fillRect(0, 0, c.width, c.height); x.imageSmoothingQuality = "high"; x.drawImage(b, 0, 0, c.width, c.height); b.close();
  const r = await new Promise(ok => c.toBlob(ok, "image/jpeg", .92)), sirve = /jpeg|png/.test(f.type) && e === 1;   // los dos formatos que aceptan las redes
  return !r || sirve && r.size > f.size * AHORRO ? { archivo: f, nota: "Ya venía liviana" } : { archivo: new File([r], cambiaExt(f.name, "jpg"), { type: "image/jpeg" }) };
}

export async function video(f, avance = () => {}) {
  if (!("VideoEncoder" in window)) return { archivo: f, nota: "Este navegador no puede comprimir videos" };
  const M = await import("./vendor/mediabunny.js"), input = new M.Input({ source: new M.BlobSource(f), formats: [M.MP4, M.QTFF, M.WEBM, M.MATROSKA] });
  let freno;
  try {
    const v = await input.getPrimaryVideoTrack(); if (!v) return { archivo: f, nota: "No se pudo leer el video" };
    if (await v.hasHighDynamicRange()) return { archivo: f, nota: "Está en HDR: se guarda igual para no alterar los colores" };
    const w0 = await v.getDisplayWidth(), h0 = await v.getDisplayHeight(), e = escala(w0, h0), width = par(w0 * e), height = par(h0 * e);
    const s = await v.computePacketStats(300), fps = Math.min(120, s.averagePacketRate || 30), tam = width * height / (LARGO * CORTO) * (fps / 30) ** .6;
    const ve = document.createElement("video"), codecs = ["hevc", "avc"].filter(c => c === "avc" || ve.canPlayType('video/mp4; codecs="hvc1.1.6.L123.B0"'));   // HEVC pesa menos, pero solo si aquí también se puede ver
    let codec; for (const c of codecs) if (!codec && await M.getFirstEncodableVideoCodec([c], { width, height, frameRate: fps, bitrate: Math.round(BASE[c] * tam) })) codec = c;
    if (!codec) return { archivo: f, nota: "Este navegador no puede comprimir videos" };
    const bitrate = Math.round(BASE[codec] * tam), original = s.averageBitrate;
    if (e === 1 && bitrate > original * AHORRO) return { archivo: f, nota: "Ya venía liviano" };
    const target = new M.BufferTarget(), output = new M.Output({ format: new M.Mp4OutputFormat({ fastStart: false }), target });
    const c = await M.Conversion.init({ input, output, tracks: "primary", video: { codec, width, height, fit: "fill", bitrate: Math.min(bitrate, Math.round(original)), forceTranscode: true },
      audio: { codec: "aac" } });   // el audio AAC se copia tal cual; otros formatos no los aceptan bien las redes
    if (!c.isValid || !c.utilizedTracks.some(t => t.type === "video") || c.discardedTracks.length) return { archivo: f, nota: "No se pudo comprimir sin perder el audio" };
    let ult = Date.now(); c.onProgress = p => { ult = Date.now(); avance(p); };
    const pegado = new Promise((_, no) => { freno = setInterval(() => { if (document.hidden) ult = Date.now(); else if (Date.now() - ult > 45000) { c.cancel().catch(() => {}); no(new Error("detenido")); } }, 2000); });
    await Promise.race([c.execute(), pegado]);
    const r = new File([target.buffer], cambiaExt(f.name, "mp4"), { type: "video/mp4" });
    return r.size < f.size * AHORRO ? { archivo: r } : { archivo: f, nota: "Ya venía liviano" };
  } finally { clearInterval(freno); input.dispose?.(); }
}
