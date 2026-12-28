"""Mi perfil: mide la cuenta propia en Instagram y TikTok en cada vuelta y guarda su historia en `mio.json`.

TikTok entrega todo lo público, vistas incluidas. Instagram entrega seguidores, «me gusta» y comentarios; las vistas, el
alcance, los guardados y la retención son privados: aparecen solos cuando la página de Facebook de la cuenta queda dentro
del permiso de IG_TOKEN (ver README)."""
import json
import re
import statistics
import urllib.parse
from datetime import datetime, timedelta
from difflib import SequenceMatcher

from . import almacen, archivo, github, instagram, otras, red
from .texto import norm

MEDIDAS = {"views": "vistas", "reach": "alcance", "saved": "guardados", "shares": "compartidos", "ig_reels_avg_watch_time": "ms"}
CIFRAS = ("vistas", "likes", "coment", "compartidos", "guardados", "alcance", "retencion")
NOMBRE = {"instagram": "Instagram", "tiktok": "TikTok"}


def _f(iso):
    return datetime.fromisoformat(iso)


# ------------------------------------------------------------------ lectura
def tiktok(u):
    """→ (cuenta, videos). El perfil y la lista van por caminos distintos: con cero videos la lista da error."""
    b = red.texto(f"https://www.tiktok.com/@{u}", intentos=2)
    clave = '"webapp.user-detail":'
    if clave not in b:
        raise RuntimeError("TikTok no entregó el perfil")
    d = json.JSONDecoder().raw_decode(b[b.index(clave) + len(clave):])[0]
    if not d.get("userInfo"):
        raise RuntimeError(f"TikTok no muestra @{u} (código {d.get('statusCode')})")
    x, s = d["userInfo"]["user"], d["userInfo"]["stats"]
    c = {"nombre": x.get("nickname"), "bio": x.get("signature"), "seg": s["followerCount"], "total": s["videoCount"], "likes": s["heartCount"]}
    return c, otras.tiktok(u, 40)[1] if s["videoCount"] else []


def embed(u):
    """Respaldo público de Instagram, para cuando se acaba el cupo de la API."""
    b = red.texto(f"https://www.instagram.com/{u}/embed/", intentos=1, headers={"User-Agent": "Mozilla/5.0 (compatible; CrownBot/2.0)"})
    m = re.search(r'"contextJSON":("(?:[^"\\]|\\.)*")', b)
    if not m:
        raise RuntimeError("Instagram no entregó el perfil")
    d = json.loads(json.loads(m[1]))["context"]
    return {"nombre": d.get("full_name"), "seg": d["followers_count"], "total": d["posts_count"]}, []


def _graph(cli, ruta, **q):
    return red.obj(f"{instagram.API}{ruta}?{urllib.parse.urlencode({**q, 'access_token': cli.token})}", intentos=1)


def llave(cli, u):
    """Id de la cuenta si IG_TOKEN la administra; None si no."""
    ps = _graph(cli, "me/accounts", fields="instagram_business_account{username}", limit=100)["data"]
    return next((p["instagram_business_account"]["id"] for p in ps if (p.get("instagram_business_account") or {}).get("username", "").lower() == u.lower()), None)


def valores(datos):
    """Respuesta de /insights → {medida: número}. Meta usa dos formatos según la medida."""
    out = {}
    for x in datos:
        v = (x.get("total_value") or {}).get("value")
        if v is None and x.get("values"):
            v = x["values"][-1].get("value")
        if isinstance(v, (int, float)):
            out[x["name"]] = v
    return out


def privadas(cli, yo, crudos, viejos, ahora):
    """Estadísticas por video: los de tres días o menos en cada vuelta; el resto, dos veces al día."""
    out, cola = {}, []
    for m in crudos:
        p = instagram.a_post(m, "")
        if not p:
            continue
        antes = viejos.get(p["id"], {}).get("priv")
        edad = ahora - _f(p["fecha"])
        if edad <= timedelta(days=60) and (not antes or edad <= timedelta(days=3) or ahora - _f(antes) >= timedelta(hours=12)):
            cola.append((antes or "", p["id"], m))
    for _, i, m in sorted(cola, key=lambda x: x[:2])[:12]:
        reel = m.get("media_product_type") == "REELS"
        try:
            v = valores(_graph(cli, m["id"] + "/insights", metric=",".join(k for k in MEDIDAS if reel or k != "ig_reels_avg_watch_time"))["data"])
        except red.ErrorHTTP:   # recién publicado o de un tipo sin estadísticas
            continue
        d = {MEDIDAS[k]: x for k, x in v.items()}
        if d.get("ms"):
            d["retencion"] = round(d["ms"] / 1000, 1)
        d.pop("ms", None)
        out[i] = {**d, "priv": ahora.isoformat()}
    return out


# ------------------------------------------------------------------ historia
def sumar(puntos, t, *v):
    """Agrega una lectura. Si nada cambió, solo se corre la última."""
    if len(puntos) >= 2 and puntos[-1][1:] == list(v) == puntos[-2][1:]:
        puntos[-1][0] = t
    else:
        puntos.append([t, *v])


def aligerar(puntos, edad, tramos, reloj=lambda p: p[0]):
    """tramos: [(hasta qué edad en horas, un punto cada tantas horas)]. Conserva el último de cada casillero y siempre el
    primero. `reloj` da la hora absoluta del punto: los casilleros no se corren entre una vuelta y otra."""
    out = {}
    for i, p in enumerate(puntos):
        h = edad(p)
        cada = next((c for hasta, c in tramos if h <= hasta), tramos[-1][1])
        out[(-1, 0) if i == 0 else (cada, int(reloj(p) // cada)) if cada else (0, i)] = p
    return sorted(out.values(), key=lambda p: p[0])


def a_las(serie, h, k=1):
    """Cifra que llevaba un video a las `h` horas de publicado. None si no se estaba midiendo."""
    antes = [p for p in serie if p[0] <= h]
    despues = [p for p in serie if p[0] >= h]
    if not antes or not despues:
        return None
    a, b = antes[-1], despues[0]
    if a[k] is None or b[k] is None:
        return None
    return a[k] if a[0] == b[0] else a[k] + (b[k] - a[k]) * (h - a[0]) / (b[0] - a[0])


def ritmo(v, otros):
    """Cuántas veces supera a tus otros videos de la misma red a su misma edad. Necesita al menos tres para comparar."""
    if not v["serie"]:
        return None
    h = min(v["serie"][-1][0], 24 * 14)
    k = 1 if v["serie"][-1][1] is not None else 2      # vistas; si no hay, «me gusta»
    mia = a_las(v["serie"], h, k)
    ref = [x for x in (a_las(o["serie"], h, k) for o in otros if o["id"] != v["id"] and o["red"] == v["red"]) if x is not None]
    if mia is None or len(ref) < 3 or h < 1:
        return None
    med = statistics.median(ref)
    return round(mia / med, 1) if med else None


def emparejar(videos):
    """El mismo video en las dos redes: texto parecido en menos de cuatro días, o publicados casi juntos."""
    ig, tt = ([v for v in videos if v["red"] == r] for r in ("instagram", "tiktok"))
    pares = []
    for a in ig:
        for b in tt:
            horas = abs((_f(a["fecha"]) - _f(b["fecha"])).total_seconds()) / 3600
            if horas > 96:
                continue
            x, y = norm(a["texto"])[:200], norm(b["texto"])[:200]
            s = SequenceMatcher(None, x, y, autojunk=False).ratio() if x and y else 0
            if s >= .55 or horas <= 1:
                pares.append((s + (1 if horas <= 1 else 0), -horas, a["id"], b["id"]))
    de, usados = {}, set()
    for _, _, a, b in sorted(pares, reverse=True):
        if a not in usados and b not in usados:
            usados |= {a, b}
            de[a] = b
    puestos = set(de.values())
    return [[v["id"], *([de[v["id"]]] if v["id"] in de else [])] for v in sorted(videos, key=lambda v: v["fecha"], reverse=True) if v["id"] not in puestos]


def avisos(m, ahora):
    """Lo que conviene hacer ahora, de lo más urgente a lo menos."""
    out, por = [], {v["id"]: v for v in m["videos"]}
    for g in m["grupos"]:
        vs = [v for v in (por[i] for i in g) if (v.get("x") or 0) >= 1.8 and ahora - _f(v["fecha"]) <= timedelta(hours=72)]
        if vs:
            cuanto = " y ".join(f"{v['x']:g}".replace(".", ",") + f" veces más en {NOMBRE[v['red']]}" for v in vs)
            out.append({"tipo": "sube", "id": vs[0]["id"], "texto": f"Lleva {cuanto} que tus otros videos a esta altura. Responde comentarios ahora y graba una segunda parte."})
    if all(m["redes"].get(r, {}).get("ok") for r in NOMBRE):
        for g in m["grupos"]:
            v = por[g[0]]
            edad = (ahora - _f(v["fecha"])).total_seconds() / 3600
            if len(g) == 1 and 3 <= edad <= 24 * 7 and v["tipo"] == "video":
                otra = "tiktok" if v["red"] == "instagram" else "instagram"
                out.append({"tipo": "falta", "id": v["id"], "texto": f"Está en {NOMBRE[v['red']]} y no lo encuentro en {NOMBRE[otra]}."})
    if m["videos"]:
        d = (ahora - max(_f(v["fecha"]) for v in m["videos"])).days
        if d >= 3:
            out.append({"tipo": "pausa", "texto": f"Llevas {d} días sin publicar."})
    return out[:6]


# ------------------------------------------------------------------ etapa
def etapa(rb):
    cf = almacen.config("perfil.json")
    u, t = cf["usuario"], rb.ahora.isoformat()
    m = almacen.leer("mio.json", {})
    if m.get("usuario") != u:   # primera vez, o cambió de usuario
        m = {"usuario": u, "redes": {}, "serie": {}, "videos": []}
    m.update(nombre=cf["nombre"], meta=cf["meta_semana"], revisado=t)
    viejos = {v["id"]: v for v in m["videos"]}
    if rb.ig.listo and rb.toca("mio:llave", 1):
        try:
            rb.est["mio_ig"] = llave(rb.ig, u)
            rb.hecha("mio:llave")
        except Exception as e:
            print("  llave propia:", red.limpiar(repr(e))[:160])

    def ig():
        yo, extra, dia = rb.est.get("mio_ig"), {}, None
        try:
            if yo:
                d = _graph(rb.ig, yo, fields=f"username,name,biography,followers_count,media_count,media.limit(25){{id,{instagram.CAMPOS_POST}}}")
            else:
                d = rb.ig.perfil(u, 25)
        except Exception as e:
            c, _ = embed(u)
            return {**c, "nota": "cupo agotado: solo seguidores" if isinstance(e, instagram.SinCupo) else "lectura parcial"}, None, {}
        crudos = (d.get("media") or {}).get("data") or []
        if yo:
            extra = privadas(rb.ig, yo, crudos, viejos, rb.ahora)
            try:
                dia = valores(_graph(rb.ig, yo + "/insights", metric="reach,views,profile_views,accounts_engaged", period="day", metric_type="total_value")["data"])
            except red.ErrorHTTP:
                pass
        return ({"nombre": d.get("name"), "bio": d.get("biography"), "seg": d.get("followers_count"), "total": d.get("media_count"), "privadas": bool(yo), **({"dia": dia} if dia else {})},
                [p for p in (instagram.a_post(x, u) for x in crudos) if p], extra)

    fallas = []
    for r, leer in (("instagram", ig), ("tiktok", lambda: (*tiktok(u), {}))):
        try:
            c, ps, extra = leer()
        except Exception as e:
            fallas.append(NOMBRE[r])
            m["redes"].setdefault(r, {}).update(ok=False, nota=red.limpiar(f"{type(e).__name__}: {e}")[:140])
            continue
        m["redes"][r] = {**{k: v for k, v in m["redes"].get(r, {}).items() if k not in ("nota", "dia")}, **c, "ok": True, "leida": t}
        s = m["serie"].setdefault(r, [])
        sumar(s, t, c["seg"])
        m["serie"][r] = aligerar(s, lambda p: (rb.ahora - _f(p[0])).total_seconds() / 3600, [(48, 0), (24 * 14, 6), (1e9, 24)], lambda p: _f(p[0]).timestamp() / 3600)
        if ps is None:
            continue
        for p in ps:
            v = viejos.setdefault(p["id"], {"id": p["id"], "red": r, "serie": []})
            v.update({k: p[k] for k in ("url", "fecha", "tipo", "dur") if p.get(k)}, texto=p["texto"][:300])
            v.update({k: x for k, x in {**{k: p.get(k) for k in CIFRAS}, **extra.get(p["id"], {})}.items() if x is not None})
            if p["media"] and p["media"][0].get("src_mini") and not v.get("m"):
                v["src_mini"] = p["media"][0]["src_mini"]
            h = round((rb.ahora - _f(p["fecha"])).total_seconds() / 3600, 2)
            sumar(v["serie"], h, v.get("vistas"), v.get("likes"), v.get("coment"))
            v["serie"] = aligerar(v["serie"], lambda q: q[0], [(6, 0), (72, 1), (1e9, 24)])
        leidos, desde = {p["id"] for p in ps}, min((p["fecha"] for p in ps), default="")
        for i, v in list(viejos.items()):   # lo que borraste sale a la tercera vuelta sin aparecer, por si fue una lectura incompleta
            if v["red"] != r or i in leidos:
                v.pop("faltas", None) if v["red"] == r else None
            elif c.get("total") == 0 or ps and v["fecha"] >= desde:
                v["faltas"] = v.get("faltas", 0) + 1
                if v["faltas"] >= 3:
                    del viejos[i]
    m["videos"] = sorted(viejos.values(), key=lambda v: v["fecha"], reverse=True)[:200]
    if rb.publicar:
        ped = [(v["src_mini"], f"mio/{v['id']}", v) for v in m["videos"] if v.get("src_mini") and not v.get("m")]
        if ped:
            archivo.fotos(ped, 40, github.publicar_fotos)
    for v in m["videos"]:
        if v.get("m"):
            v.pop("src_mini", None)
        v.pop("x", None)
        x = ritmo(v, m["videos"])
        if x is not None:
            v["x"] = x
    m["grupos"] = emparejar(m["videos"])
    m["avisos"] = avisos(m, rb.ahora)
    almacen.guardar("mio.json", m)
    rb.nota("Mi perfil", not fallas, len(m["videos"]), " · ".join(f"{NOMBRE[r]}: " + ("no respondió" if NOMBRE[r] in fallas else f"{x.get('seg')} seguidores, {x.get('total')} publicaciones") for r, x in m["redes"].items()))
