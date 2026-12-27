"""Looks de una concentración: qué día (en la hora local de la sede) y en qué prueba se vio cada publicación."""
import re
from collections import Counter
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from . import almacen
from .texto import norm, pais

ZONAS = {"vietnam": "Asia/Ho_Chi_Minh", "thailand": "Asia/Bangkok", "philippines": "Asia/Manila", "japan": "Asia/Tokyo", "india": "Asia/Kolkata", "indonesia": "Asia/Jakarta",
         "puerto rico": "America/Puerto_Rico", "mexico": "America/Mexico_City", "poland": "Europe/Warsaw", "egypt": "Africa/Cairo", "albania": "Europe/Tirane",
         "tanzania": "Africa/Dar_es_Salaam", "bolivia": "America/La_Paz", "colombia": "America/Bogota", "peru": "America/Lima", "chile": "America/Santiago",
         "united states": "America/New_York", "united kingdom": "Europe/London", "spain": "Europe/Madrid", "turkey": "Europe/Istanbul", "china": "Asia/Shanghai",
         "costa rica": "America/Costa_Rica", "el salvador": "America/El_Salvador", "dominican republic": "America/Santo_Domingo", "united arab emirates": "Asia/Dubai", "south africa": "Africa/Johannesburg"}
DURACION = {"mw": 26, "me": 24, "mcosmo": 22, "mu": 20, "mgi": 20, "ms": 20, "mi": 14, "mcharm": 14, "rh": 12, "meco": 14, "mglobal": 14, "mglobe": 14}
MADRUGADA = 5  # lo publicado antes de las 5 am pertenece a la noche anterior
DIA_N = re.compile(r"\b(?:day|dia) ?#?(\d{1,2})\b")
ANOCHE = re.compile(r"\b(last night|yesterday|anoche|ayer)\b")


def zona(ed):
    sede = norm(ed.get("sede"))
    return next((z for k, z in ZONAS.items() if k in sede), "UTC")


def anfitrion(ed):
    """ISO del país sede."""
    sede = norm(ed.get("sede"))
    return next((pais(k)["iso"] for k in ZONAS if k in sede), None) or pais((ed.get("sede") or "").split(",")[-1])["iso"] or None


def dia_local(iso, z):
    return (datetime.fromisoformat(iso).astimezone(ZoneInfo(z)) - timedelta(hours=MADRUGADA)).date()


def pruebas(ed):
    """Lista ordenada de pruebas de esta edición: las comunes, más las propias (que pueden renombrar o fechar una común)."""
    cfg = almacen.config("pruebas.json")
    propias = {x["id"]: x for x in (cfg["ediciones"].get(ed["id"]) or {}).get("pruebas", [])}
    out = []
    for x in cfg["comunes"]:
        o = propias.pop(x["id"], {})
        out.append({**x, **o, "palabras": "|".join(filter(None, (x["palabras"], o.get("palabras"))))})
    corte = next(i for i, x in enumerate(out) if x["id"] == "entrevista")
    out[corte:corte] = propias.values()
    if ed.get("final"):
        next(x for x in out if x["id"] == "final")["dia"] = ed["final"]
    return [{**x, "rx": re.compile(rf"(?<![a-z])(?:{x['palabras']})(?![a-z])")} for x in out if x.get("palabras")]


def inicio(ed, posts, z):
    """(fecha, cómo se supo). Manda lo escrito a mano; luego lo que cuentan ellas ("Day 3"); si no, la duración habitual."""
    fijo = (almacen.config("pruebas.json")["ediciones"].get(ed["id"]) or {}).get("inicio")
    if fijo:
        return date.fromisoformat(fijo), "anunciado"
    if not ed.get("final"):
        return None, None
    fin = date.fromisoformat(ed["final"])
    estimado = fin - timedelta(days=DURACION.get(ed["concurso"], 18))
    votos = {}
    for p in posts:
        d = dia_local(p["fecha"], z)
        m = DIA_N.search(norm(p["texto"]))
        if m and p["rol"] == "candidata" and 1 <= int(m[1]) <= 30 and d <= fin:
            i = d - timedelta(days=int(m[1]) - 1)
            if abs((i - estimado).days) <= 10:
                votos.setdefault(i, set()).add(p["de"])
    if votos:
        i, quienes = max(votos.items(), key=lambda x: (len(x[1]), x[0]))
        if len(quienes) >= 2:
            return i, "contado por ellas"
    return estimado, "estimado"


def clasificar(p, ed_pruebas, z):
    """(día, [pruebas]) de una publicación."""
    t, d = norm(p["texto"]), dia_local(p["fecha"], z)
    ev = [x["id"] for x in ed_pruebas if x["rx"].search(t)]
    if ev and ANOCHE.search(t):
        d -= timedelta(days=1)
    # antes de la fecha anunciada solo hay promoción o ensayos
    return d, [e for e in ev if not any(x["id"] == e and x.get("dia") and d.isoformat() < x["dia"] for x in ed_pruebas)]


def armar(ed, posts, anunciadas=None):
    """Todo lo publicado durante la concentración, ya fechado. None si la edición no tiene fecha de final."""
    z = zona(ed)
    ini, como = inicio(ed, posts, z)
    if not ini:
        return None
    fin, ps, out = date.fromisoformat(ed["final"]), pruebas(ed), []
    for x in ps:
        if not x.get("dia") and (anunciadas or {}).get(x["id"]):
            x["dia"] = anunciadas[x["id"]]
    for p in posts:
        if p["red"] == "youtube" and p["quien"]:
            continue  # videos de presentación: no son un look del día
        d, ev = clasificar(p, ps, z)
        if ini <= d <= fin + timedelta(days=1):
            out.append((p, d.isoformat(), ev))
    dias, cuentas = {}, {}
    for x in ps:  # el día fuerte de cada prueba, y el segundo solo si pesa de verdad
        top = Counter(d for p, d, ev in out if x["id"] in ev and not p.get("promo")).most_common(2)
        dias[x["id"]] = [d for d, n in top if n >= 0.4 * top[0][1]]
        cuentas[x["id"]] = len({p["de"] for p, d, ev in out if x["id"] in ev and not p.get("promo") and d == top[0][0]}) if top else 0
    return {"id": ed["id"], "inicio": ini.isoformat(), "fin": fin.isoformat(), "como": como, "zona": z, "madrugada": MADRUGADA,
            "pruebas": [{"id": x["id"], "nombre": x["nombre"], **({"dia": x["dia"]} if x.get("dia") else {}), "dias": dias[x["id"]], "cuentas": cuentas[x["id"]]} for x in ps],
            "items": out}
