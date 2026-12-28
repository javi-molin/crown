"""Arma los archivos livianos que lee el panel:
  indice.json            concursos, ediciones y candidatas en versión corta (se carga al abrir)
  recientes.json         últimas publicaciones de todas
  prensa.json            noticias
  chile.json             nacionales chilenos: fechas, candidatas, nombres que suenan y titulares
  sugerencias.json       ideas para grabar con guion y hora límite, temas del momento y cuentas de referencia
  vencidas.json          ideas de la última semana que ya vencieron, y hasta cuándo se pueden rescatar
  calendario.json        todo lo que tiene fecha, en hora de Chile (y calendario.ics, para suscribirlo en el teléfono)
  avisos.json            lo que se avisó al teléfono
  formatos.json          etapas, criterios y pases directos de cada concurso
  looks/<edición>.json   publicaciones de la concentración con su día y su prueba (se carga al abrir Looks)
  concursos/<edición>.json calendario, etapas y criterios (se carga al abrir el concurso)
  historias/<edición>/<día>.json historias guardadas de ese día
  c/<edición>/<país>.json ficha completa de una candidata con todas sus publicaciones (se carga al tocarla)"""
import shutil
import statistics

from . import agenda, almacen, avisos, calendario, chile, github, historias, looks, marketing
from .texto import CATEGORIAS

RECIENTES = 900


def _media(m):
    return {k: m[k] for k in ("t", "f", "m", "z", "v", "mb", "mini_web", "omitido") if m.get(k)}


def post(p, imp, texto=2200):
    d = {k: p[k] for k in ("id", "red", "url", "de", "tipo", "fecha", "likes", "coment", "vistas", "quien", "ed", "rol", "cats", "promo") if p.get(k) not in (None, [], "")}
    return {**d, "texto": p["texto"][:texto], "media": [_media(m) for m in p["media"]], "visto": p.get("visto"), **({"imp": imp[p["id"]]} if imp.get(p["id"], 0) >= 1.5 else {})}


def foto(rb, c):
    f = c.get("fotos") or {}
    for tipo in ("oficial", "wikimedia", "perfil"):
        if (f.get(tipo) or {}).get("f"):
            return {"f": f[tipo]["f"], "m": f[tipo]["m"], "tipo": tipo}
    web = rb.foto_web(c)  # mientras se archiva la copia propia
    return {"web": web, "tipo": "oficial"} if web else {"web": c["wm"], "tipo": "wikimedia"} if c.get("wm") else None


def impulso(posts):
    """Cuántas veces supera cada publicación los 'me gusta' habituales de su propia cuenta (2.5 = dos veces y media)."""
    de = {}
    for p in posts:
        if p.get("likes"):
            de.setdefault((p["red"], p["de"]), []).append(p["likes"])
    med = {k: statistics.median(v) for k, v in de.items() if len(v) >= 5}
    return {p["id"]: round(p["likes"] / med[p["red"], p["de"]], 1) for p in posts if p.get("likes") and med.get((p["red"], p["de"]))}


def redes(c, cuentas):
    out = {}
    for k, r in (c.get("redes") or {}).items():
        if k == "no":
            continue
        out[k] = {"u": r["u"], "conf": r["conf"]}
        if k == "instagram":
            x = cuentas.get(r["u"], {})
            out[k]["seg"] = x.get("seguidores") or r.get("seg")
            out[k]["leida"] = x.get("leida")
            if x.get("fallos") or r["conf"] == "mencionada":
                out[k]["oculta"] = True  # personal o privada: solo enlace
    return out


def armar(rb):
    apodo = {k["reina"]["id"]: k["reina"]["nombre"] for k in chile.conf()["concursos"] if k.get("reina", {}).get("id")}   # como la nombran en Chile
    cuentas, por_c = rb.est["cuentas"], {}
    orden = sorted(rb.posts.values(), key=lambda p: p["fecha"], reverse=True)
    for p in orden:
        for i in p.get("quien", []):
            por_c.setdefault(i, []).append(p)
    imp = impulso(orden)
    org = {i: u for u, x in cuentas.items() if x["tipo"] == "organizacion" for i in x["ids"]}
    vig, eds, cortas, prueba, por_hist = set(rb.vigentes()), [], [], {}, {}
    por_ed, lks, agendas = {}, {}, {}
    for p in orden:
        por_ed.setdefault(p.get("ed"), []).append(p)
    for e in sorted(rb.eds.values(), key=lambda e: e["final"] or "9"):
        cs, conc = rb.cands.get(e["id"], []), None
        lk = looks.armar(e, por_ed.get(e["id"], []), agenda.anunciadas(e, por_ed.get(e["id"], []))) if e["id"] in vig else None
        if lk:
            nombres = {x["id"]: x["nombre"] for x in lk["pruebas"]}
            for p, d, ev in lk["items"]:
                if p["tipo"] == "historia":
                    por_hist.setdefault(e["id"], {}).setdefault(d, []).append({**post(p, imp), "dia": d, "ev": ev})
            lks[e["id"]] = lk
            lk["items"] = [x for x in lk["items"] if x[0]["tipo"] != "historia" or x[2]]  # el resto se carga por día
            for p, _, ev in lk["items"]:
                if ev:
                    prueba[p["id"]] = nombres[ev[0]]
            conc = {**{k: lk[k] for k in ("inicio", "fin", "como", "zona", "madrugada")}, "n": sum(len(p["quien"]) == 1 for p, *_ in lk["items"])}
            almacen.guardar(f"looks/{e['id']}.json", {**lk, "items": [{**post(p, imp, 500), "dia": d, "ev": ev} for p, d, ev in lk["items"]]})
        det = agenda.armar(e, por_ed.get(e["id"], []), lk)
        almacen.guardar(f"concursos/{e['id']}.json", det)
        if e["id"] in vig:
            agendas[e["id"]] = {**det, "zona": looks.zona(e)}
        prox = [x for x in det["agenda"] if x["h"] >= rb.hoy.isoformat()][:4] if e["id"] in vig else []
        eds.append({**{k: v for k, v in e.items() if k not in ("prioridad", "seguir", "agenda")}, "sigue": e["id"] in vig, "n": len(cs), **({"conc": conc} if conc else {}), **({"prox": prox} if prox else {})})
        for c in cs if e["id"] in vig else ():
            mios = por_c.get(c["id"], [])
            r = redes(c, cuentas)
            propios = [p for p in mios if p["rol"] == "candidata"]
            corta = {k: c.get(k) for k in ("id", "edicion", "slug", "pais", "es", "iso", "region", "nombre", "edad", "ciudad", "puesto", "lugar", "alto", "ocupacion") if c.get(k)}
            corta["nombre"] = apodo.get(c["id"], corta["nombre"])
            corta.update(foto=foto(rb, c), redes=r, pub=len(mios), videos=sum(any(m.get("v") for m in p["media"]) for p in mios), ultimo=propios[0]["fecha"] if propios else None)
            cortas.append(corta)
            of = c.get("oficial") or {}
            almacen.guardar(f"c/{c['id']}.json", {**corta, "idiomas": c.get("idiomas"), "bio": c.get("bio"), "perfil": {k: v for k, v in (c.get("perfil") or {}).items() if k != "foto_src"},
                                                  "org": org.get(c["id"]), "wp": c.get("wp"), "pagina_oficial": of.get("pagina"),
                                                  "fotos": {k: {"f": f["f"], "m": f["m"]} for k, f in (c.get("fotos") or {}).items() if f.get("f")},
                                                  "posts": [post(p, imp) for p in mios[:400]]})
    almacen.guardar("recientes.json", {"posts": [{**post(p, imp, 600), **({"prueba": prueba[p["id"]]} if p["id"] in prueba else {})} for p in [p for p in orden if p["tipo"] != "historia" and p["rol"] != "nacional"][:RECIENTES]]})
    almacen.guardar("chile.json", chile.armar(rb, lambda p: post(p, imp, 400)))
    antes = almacen.leer("sugerencias.json", {}).get("sugerencias", [])
    ideas, ids = marketing.Equipo(rb, imp, lks, agendas).armar()
    memoria = almacen.leer("vencidas.json")
    if memoria is None:
        try:
            antes = [*marketing.recordar(rb, imp, lks, agendas), *antes]
        except Exception as e:   # sin recuerdos igual se parte de hoy
            rb.nota("Ideas vencidas", False, detalle=f"{type(e).__name__}: {e}")
    pasadas = marketing.vencidas(rb, antes, ideas["sugerencias"], (memoria or {}).get("ideas", []))
    almacen.guardar("vencidas.json", {"ideas": pasadas, "posts": [post(rb.posts[i], imp, 300) for i in sorted({i for s in pasadas for i in s["posts"]}) if i in rb.posts]})
    fechas = calendario.armar(rb, agendas)
    almacen.guardar("calendario.json", {"fechas": fechas, "sin_fecha": calendario.pendientes(rb, agendas)})
    almacen.escribir("calendario.ics", calendario.ics(rb, fechas))
    almacen.guardar("sugerencias.json", {"hecho": rb.ahora.isoformat(), **ideas, "posts": [post(rb.posts[i], imp, 300) for i in sorted(ids) if i in rb.posts]})
    try:
        avisos.armar(rb, ideas, fechas, almacen.leer("mio.json", {}), marketing.SENSIBLE.search)
    except Exception as e:   # un aviso que falla no puede dejar al panel sin datos
        rb.nota("Avisos al teléfono", False, detalle=f"{type(e).__name__}: {e}")
    shutil.rmtree(almacen._ruta("historias"), ignore_errors=True)  # las vencidas no quedan publicadas
    for e, ds in por_hist.items():
        for d, ps in ds.items():
            almacen.guardar(f"historias/{e}/{d}.json", {"items": ps})
    almacen.guardar("formatos.json", almacen.config("formatos.json")["concursos"])
    almacen.guardar("prensa.json", {"noticias": [{k: v for k, v in x.items() if k != "visto"} for x in rb.noticias[:400]]})
    almacen.guardar("indice.json", {
        "actualizado": rb.ahora.isoformat(), "base_foto": github.BASE_FOTO, "base_video": github.BASE_VIDEO, "repo": github.REPO,
        "concursos": [{k: c.get(k) for k in ("id", "nombre", "corto", "color", "ig", "tiktok", "youtube", "web")} for c in rb.conc.values()],
        "historias": {"activas": bool(historias.clave()), "dias": {e: {d: len(ps) for d, ps in ds.items()} for e, ds in por_hist.items()}},
        "ediciones": eds, "candidatas": cortas, "categorias": [{"id": a, "nombre": b} for a, b, _ in CATEGORIAS], "informe": rb.fuentes(), "espacio": rb.est.get("espacio")})
