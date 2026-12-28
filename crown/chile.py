"""El camino chileno: nacionales, regionales, candidatas confirmadas y nombres que suenan.

Lo revisado a mano, con fuente y nivel de certeza, vive en config/chile.json. El robot le suma cada vuelta titulares,
publicaciones de las cuentas nacionales y nombres nuevos que la prensa asocia a una candidatura (siempre «sin revisar»)."""
import re
from datetime import timedelta

from . import almacen, instagram, otras
from .texto import norm, patron_nombre

# certámenes de menores: no se siguen
MENORES = re.compile(r"\bmiss (?:17|teen|juvenil|infantil|petit|chiquitita)|\bteen\b|infantil|\bninas?\b")
LOCAL = re.compile(r"\bmiss (?:(?:universo|universe|mundo|world|grand|earth|tierra|cosmo|charm|internacional|international|supranational|eco) )?chile\b|reina (?:de|del festival de) vina|gala de vina"
                   r"|\bmiss (?:universo|mundo|grand) (?:antofagasta|calama|iquique|arica|copiapo|coquimbo|la serena|valparaiso|vina|rancagua|talca|linares|curico|chillan|concepcion|los angeles|temuco|valdivia|osorno|puerto montt|punta arenas|santiago)")
CONTEXTO = re.compile(r"\bmiss\b|\breinas?\b|corona|certamen|gala de|candidat|\bvina\b")
POSTULA = re.compile(r"candidat|postul|competir|participar|quiere ser|suena|iria por|va por la corona|representante|coronad")
NOMBRE = re.compile(r"\b[A-ZÁÉÍÓÚÑ][a-záéíóúñü]{2,}(?: (?:de |del |la )?[A-ZÁÉÍÓÚÑ][a-záéíóúñü]{2,}){1,2}\b")
NO_NOMBRE = set(norm("""miss universo universe mundo world grand earth tierra cosmo charm chile reina gala vina festival mar canal radio diario mega chilevision final semifinal internacional international
    antofagasta calama iquique arica copiapo coquimbo serena valparaiso rancagua talca linares curico chillan concepcion angeles temuco valdivia osorno puerto montt punta arenas santiago condes barnechea
    vitacura providencia plan perfecto region ciudad ministra presidente colombia venezuela mexico peru argentina ecuador bolivia puerto rico tailandia vietnam filipinas quien como estas estos esta este conoce revisa
    video fotos gran hermano fiebre baile navidad hollywood talento nueva nuevo supranational nacional joven modelo actriz animadora periodista""").split())


def conf():
    return almacen.config("chile.json")


def gente(c=None):
    return [(g, k) for k in (c or conf())["concursos"] for g in k["gente"] + ([k["reina"]] if k.get("reina") else [])]


def patrones(c=None):
    """(expresión, nombre, si basta el nombre, medio local). Hay homónimas: «Catalina Vallejos» también es una actriz argentina."""
    out = {}
    for g, k in gente(c):
        out.setdefault(g["nombre"], (patron_nombre(g["nombre"]), g["nombre"], bool(g.get("unico")), k.get("medio")))
    return list(out.values())


def nombradas(titulo, medio, pats):
    t = norm(titulo)
    ctx = bool(CONTEXTO.search(t))
    return [n for rx, n, solo, m in pats if rx and rx.search(t) and (solo or ctx or m and m in medio)]


def es_local(titulo, medio, pats):
    t = norm(titulo)
    return not MENORES.search(t) and bool(LOCAL.search(t) or nombradas(titulo, medio, pats))


def nombres_nuevos(noticias, conocidas):
    """Personas que un titular asocia a una candidatura y que aún no están en la lista. Exige dos medios distintos."""
    vistos = {}
    for x in noticias:
        t = norm(x["titulo"])
        if not (LOCAL.search(t) and POSTULA.search(t)):
            continue
        for n in NOMBRE.findall(x["titulo"]):
            if set(norm(n).split()) & NO_NOMBRE or norm(n) in conocidas:
                continue
            vistos.setdefault(n, {})[x["medio"]] = x
    return [{"nombre": n, "medios": len(m), "titulo": (y := max(m.values(), key=lambda x: x["fecha"]))["titulo"], "url": y["url"], "fecha": y["fecha"]} for n, m in vistos.items() if len(m) >= 2]


def etapa(rb):
    """Dos búsquedas y dos cuentas por vuelta: alcanza para revisar todo varias veces al día sin restarle cupo a la concentración."""
    c = conf()
    prensa(rb, c)
    cuentas(rb, c)


def prensa(rb, c):
    pats, ult = patrones(c), rb.est.setdefault("prensa_cl", {})
    ya, n, mal = {x["id"]: x for x in rb.chile}, 0, 0
    cola = sorted(c["noticias"], key=lambda q: ult.get(q, ""))[:2]
    for q in cola:
        ult[q] = rb.ahora.isoformat()
        try:
            for x in otras.noticias(q, "es"):
                if x["id"] not in ya and es_local(x["titulo"], x["medio"], pats):
                    ya[x["id"]] = {**x, "nombra": nombradas(x["titulo"], x["medio"], pats)}
                    n += 1
        except Exception:
            mal += 1
    corte = (rb.ahora - timedelta(days=30)).isoformat()
    rb.chile = sorted((x for x in ya.values() if x["fecha"] >= corte), key=lambda x: x["fecha"], reverse=True)[:300]
    rb.nota("Chile · titulares", mal < len(cola), n, f"{len(rb.chile)} titulares del último mes · {len(c['noticias'])} búsquedas en rotación" + (f" · {mal} rechazadas" if mal else ""))


def cuentas(rb, c):
    if not rb.ig.listo:
        return
    # las que ya se leen por ser candidata u organización de una edición vigente no se piden dos veces
    propias = [u for u in c["cuentas"] if u not in rb.est["cuentas"]]
    est, n, leidas = rb.est.setdefault("cuentas_cl", {}), 0, 0
    corte = (rb.ahora - timedelta(days=rb.aj["guardar_publicaciones_dias"])).isoformat()
    for u in sorted((u for u in propias if rb.toca("cl:" + u, 8)), key=lambda u: est.get(u, {}).get("leida", ""))[:2]:
        x = est.setdefault(u, {})
        try:
            d = rb.ig.perfil(u, 15)
        except instagram.SinCupo:
            break
        except Exception:
            x.update(leida=rb.ahora.isoformat(), fallos=x.get("fallos", 0) + 1)
            rb.hecha("cl:" + u)
            continue
        rb.hecha("cl:" + u)
        x.update(leida=rb.ahora.isoformat(), seguidores=d.get("followers_count"), nombre=d.get("name"), fallos=0)
        leidas += 1
        for m in (d.get("media") or {}).get("data", []):
            p = instagram.a_post(m, u)
            if p and p["fecha"] >= corte:
                n += rb.sumar(p, "nacional")
    if leidas:
        rb.nota("Chile · cuentas nacionales", True, n, f"{leidas} leídas · {len(propias)} en seguimiento")


def armar(rb, post):
    """Lo que lee el panel. `post` convierte una publicación guardada a su versión liviana."""
    c, desde = conf(), (rb.ahora - timedelta(days=14)).isoformat()
    conocidas, menciones = {norm(g["nombre"]) for g, _ in gente(c)}, {}
    for x in rb.chile:
        if x["fecha"] >= desde:
            for n in x["nombra"]:
                menciones[n] = menciones.get(n, 0) + 1
    conocidas |= {norm(x["nombre"]) for cs in rb.cands.values() for x in cs}
    cuentas_cl = rb.est.get("cuentas_cl", {})
    for k in c["concursos"]:
        for g in k["gente"]:
            g["titulares"] = menciones.get(g["nombre"], 0)
        k["seg"] = (cuentas_cl.get(k.get("ig")) or rb.est["cuentas"].get(k.get("ig")) or {}).get("seguidores")
    # la representante chilena más reciente de cada concurso internacional
    bandas = {}
    for e, cs in rb.cands.items():
        for x in cs:
            if x["slug"] == "chile" and e in rb.eds and (rb.eds[e]["anio"], e) > bandas.get(rb.eds[e]["concurso"], (0, ""))[:2]:
                bandas[rb.eds[e]["concurso"]] = (rb.eds[e]["anio"], e, x)
    vig = set(rb.vigentes())
    apodo = {k["reina"]["id"]: k["reina"]["nombre"] for k in c["concursos"] if k.get("reina", {}).get("id")}
    return {"revisado": c["revisado"], "niveles": c["niveles"], "concursos": c["concursos"], "noticias": rb.chile[:120], "nuevos": nombres_nuevos(rb.chile, conocidas)[:12],
            "bandas": [{"ed": rb.eds[e]["nombre"], "conc": k, "final": rb.eds[e]["final"], "nombre": apodo.get(x["id"], x["nombre"]), "ciudad": x.get("ciudad"), "lugar": x.get("lugar"), **({"id": x["id"]} if e in vig else {})}
                       for k, (_, e, x) in sorted(bandas.items(), key=lambda b: rb.eds[b[1][1]]["final"] or "9", reverse=True)],
            "posts": [post(p) for p in sorted((p for p in rb.posts.values() if p.get("rol") == "nacional"), key=lambda p: p["fecha"], reverse=True)[:60]]}
