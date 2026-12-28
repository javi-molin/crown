"""Calendario de cada concurso: qué pasa cada día. Junta cinco fuentes, de la más a la menos segura:
  mano       config/formatos.json
  oficial    fechas escritas en publicaciones de la cuenta oficial
  afiche     fechas leídas en la imagen de un afiche oficial (tesseract)
  wikipedia  tabla "Schedule of Activities" de la edición
  visto      pruebas ya realizadas, según lo que publicaron las candidatas"""
import io
import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from . import almacen, looks, red
from .texto import norm

MESES = {m[:3]: i for i, m in enumerate("january february march april may june july august september october november december".split(), 1)}
MES = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t|tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"
FECHA = re.compile(rf"\b{MES}\s+(\d{{1,2}})(?:st|nd|rd|th|tm|™)?[^\w\n]{{0,4}}(20\d\d)\b|\b(\d{{1,2}})(?:st|nd|rd|th)?(?: of)?\s+{MES},?\s+(20\d\d)\b", re.I)
HORA = re.compile(r"\b(\d{1,2})(?::(\d\d))?\s*([ap])\.?m\b", re.I)
CUANDO = re.compile(r"^\W*(time|date|when|date and time|date & time)\s*:", re.I)
ABRE = re.compile(r"^\W*(?:voting )?(opens?|starts?)\s*:", re.I)
CIERRA = re.compile(r"^\W*(?:voting )?(closes?|ends?)\s*:", re.I)
VACIO = re.compile(r"^(official( announcement)?|announcement|breaking|highlight|save the date)$|ranking|road closure|votes? reset", re.I)
VOTO = re.compile(r"\bvot(e|es|ing)\b|ambassador|people.?s choice", re.I)
TRAD = [(r"arrival.*(registration|fitting)", "Llegada, registro y pruebas de vestuario"), (r"arrival", "Llegada"), (r"^rehearsals?.*training", "Ensayos y preparación"), (r"^rehearsals?$", "Ensayos"),
        (r"opening ceremony", "Ceremonia de apertura"), (r"sashing", "Entrega de bandas"), (r"press conference", "Conferencia de prensa"), (r"photo.*filming|photo ?shoot", "Fotos y grabaciones"),
        (r"closed.?door|preliminary interview", "Entrevista a puertas cerradas"), (r"welcome (dinner|party|gala)", "Cena de bienvenida"), (r"national costume", "Traje típico"), (r"swim", "Traje de baño"),
        (r"evening gown", "Vestido de gala"), (r"preliminary", "Preliminar"), (r"head.to.head", "Head-to-Head"), (r"talent", "Talento"), (r"fashion show", "Desfile de moda"), (r"gala dinner", "Cena de gala"),
        (r"charity", "Actividad solidaria"), (r"grand final|finale|coronation|final (show|night|gala|competition)", "Final")]


def _iso(m):
    mes, dia, anio = (m[1], m[2], m[3]) if m[1] else (m[5], m[4], m[6])
    try:
        return date(int(anio), MESES[mes[:3].lower()], int(dia)).isoformat()
    except ValueError:
        return None


def fechas(t):
    """Fechas completas (con año) escritas en inglés."""
    return [d for m in FECHA.finditer(t or "") for d in [_iso(m)] if d]


def _momento(linea, dia, z):
    """Hora exacta en UTC si la línea la trae: la hora escrita es la de la sede."""
    h = HORA.search(linea)
    if not h or not 1 <= int(h[1]) <= 12:
        return None
    y, m, d = map(int, dia.split("-"))
    return datetime(y, m, d, int(h[1]) % 12 + (12 if h[3].lower() == "p" else 0), int(h[2] or 0), tzinfo=ZoneInfo(z)).astimezone(timezone.utc).isoformat()


def titular(t):
    """Primera línea de la publicación, sin adornos: 'OFFICIAL | SASHING CEREMONY OF MISS COSMO 2026' → 'Sashing Ceremony'."""
    ln = next((x for x in unicodedata.normalize("NFKC", t or "").splitlines() if re.search(r"\w{3}", x)), "")
    ps = [p.strip(" -:.!✨👑") for p in re.split(r"[|\[\]]", ln)]
    ps = [p for p in ps if p and not VACIO.search(p)]
    s = re.sub(r"\s+(of|at|in)?\s*(the )?miss [\w ]+? 20\d\d\b.*$", "", ps[0], flags=re.I) if ps else ""
    if ps and not re.search(r"[^\W\d]{4}", s):  # el nombre del concurso era parte del evento: "13TH MISS COSMO CHARITY GOLF…"
        s = ps[0]
    s = re.sub(r"[^\w\s'’.,:&()-]", "", s).strip()
    return " ".join(w.capitalize() for w in s.split()) if s.isupper() else s


def de_texto(p, z):
    """Fechas anunciadas en una publicación oficial. Solo líneas rotuladas (Time:, Opens:, Closes:): el resto suele ser relato."""
    out, tit = [], titular(p["texto"])
    for ln in p["texto"].splitlines():
        ds = fechas(ln)
        tipo = "voto" if ABRE.match(ln) or CIERRA.match(ln) else "evento" if CUANDO.match(ln) else None
        if not ds or not tipo or tipo == "evento" and not tit or tipo == "voto" and not VOTO.search(p["texto"]):
            continue
        if len(tit) > 60 or not tit:
            if tipo == "evento":
                continue
            tit = "votación del público"
        pre = "" if tipo == "evento" else "Abre: " if ABRE.match(ln) else "Cierra: "
        out.append({"d": ds[0], "titulo": pre + tit, "tipo": tipo, "cuando": _momento(ln, ds[0], z), "via": "oficial", "url": p["url"]})
    return out


# ------------------------------------------------------------------ afiches
def leer_afiche(b):
    """Fechas que aparecen escritas en una imagen. None si no se puede leer imágenes aquí."""
    if not shutil.which("tesseract"):
        return None
    from PIL import Image
    im, out = Image.open(io.BytesIO(b)).convert("RGB"), set()
    if im.width < 1200:
        im = im.resize((1200, im.height * 1200 // im.width))
    with tempfile.TemporaryDirectory() as d:
        for modo in ("RGB", "L"):  # hay afiches que solo se leen en color y otros solo en gris
            f = os.path.join(d, modo + ".png")
            im.convert(modo).save(f)
            r = subprocess.run(["tesseract", f, "-", "--psm", "11"], capture_output=True, text=True, timeout=40, env={**os.environ, "OMP_THREAD_LIMIT": "2"})
            out |= set(fechas(r.stdout))
    return sorted(out)


def pendientes_de_leer(posts, final, hoy):
    """Imágenes fijas de la cuenta oficial cerca de la concentración, que aún no se han leído. Las más nuevas primero."""
    f = date.fromisoformat(final)
    if not -1 <= (f - hoy).days <= 60:
        return []
    ini = (f - timedelta(days=75)).isoformat()
    return sorted((p for p in posts if p["rol"] == "oficial" and "afiche" not in p and p["fecha"] >= ini
                   and (p["red"] == "youtube" and not p["quien"] or p["red"] == "instagram" and p["tipo"] in ("foto", "carrusel"))), key=lambda p: p["fecha"], reverse=True)


def imagen(p, base_foto):
    if p["red"] == "youtube":
        for t in ("maxresdefault", "hqdefault"):
            try:
                return red.pedir(f"https://i.ytimg.com/vi/{p['id'][3:]}/{t}.jpg", intentos=1)[0]
            except red.ErrorHTTP:
                continue
        return None
    m = p["media"][0]
    u = base_foto + m["f"] if m.get("f") else m.get("src_mini")
    return red.pedir(u, intentos=1)[0] if u else None


# ------------------------------------------------------------------ Wikipedia
def _tramo(t, final):
    """'16–17 November', '30 October – 1 November', 'November 5' → (desde, hasta)."""
    fin, ps = date.fromisoformat(final), re.split(r"\s*(?:[–—-]|\bto\b)\s*", t.strip())[:2]
    ms = [re.search(MES, p, re.I) for p in ps]
    ds = [re.search(r"\b\d{1,2}\b", p) for p in ps]
    if not any(ms) or not all(ds):
        return None
    out = []
    for i, d in enumerate(ds):
        mes = MESES[(ms[i] or next(m for m in ms if m))[1][:3].lower()]
        try:
            f = date(fin.year, mes, int(d[0]))
        except ValueError:
            return None
        out.append(f if f <= fin + timedelta(days=10) else f.replace(year=fin.year - 1))
    return out[0].isoformat(), out[-1].isoformat()


def de_wiki(t, final):
    """Tabla con columnas Date y Event de la página de la edición."""
    from . import wiki  # wiki también usa este módulo
    if not final:
        return []
    t = wiki._sin_ruido(t)
    for m in re.finditer(r"^\{\|", t, re.M):
        f = wiki.filas(t[m.start():t.find("\n|}", m.start())])
        cab = [wiki.limpio(c).lower().strip() for c in f[0][1]] if f and f[0][0] else []
        if cab[:1] != ["date"] or len(cab) < 2 or cab[1] not in ("event", "events", "activity", "activities"):
            continue
        out = []
        for es_cab, c in f[1:]:
            tr = None if es_cab or len(c) < 2 else _tramo(wiki.limpio(c[0]), final)
            if tr and wiki.limpio(c[1]):
                out.append({"d": tr[0], "h": tr[1], "titulo": wiki.limpio(c[1])[:140]})
        return out
    return []


def traducir(t):
    return next((es for rx, es in TRAD if re.search(rx, t, re.I)), t)


# ------------------------------------------------------------------ todo junto
def armar(ed, posts, lk=None):
    """{'agenda': [...], 'sin_fecha': [...]} ordenada por día."""
    cfg = almacen.config("formatos.json")["ediciones"].get(ed["id"]) or {}
    z, ps, out = looks.zona(ed), looks.pruebas(ed), []
    propias = [x["id"] for x in (almacen.config("pruebas.json")["ediciones"].get(ed["id"]) or {}).get("pruebas", [])]
    nombres = {x["id"]: x["nombre"] for x in ps}

    def prueba(t):
        ids = [x["id"] for x in ps if x["rx"].search(norm(t))] or [i for i, n in nombres.items() if re.match(rf"{re.escape(norm(n))}\b", norm(t))]
        return next((i for i in ids if i in propias), ids[0] if ids else None)

    def poner(x):
        x.setdefault("h", x["d"])
        x.setdefault("tipo", "evento")
        for y in out:
            if y["tipo"] == x["tipo"] and y["d"] <= x["h"] and x["d"] <= y["h"] and (y["titulo"] == x["titulo"] or x["tipo"] == "voto" and x.get("cuando") and x["cuando"] == y.get("cuando") and x["titulo"].split(":")[0] == y["titulo"].split(":")[0] or x.get("prueba") and x["prueba"] == y.get("prueba")):
                if not y.get("cuando") and x.get("cuando") and y["d"] == x["d"]:
                    y["cuando"] = x["cuando"]
                return
        out.append({k: v for k, v in x.items() if v is not None})

    for x in cfg.get("agenda", []):
        poner({**x, "prueba": x.get("prueba") or prueba(x["titulo"]), "via": "mano"})
    if ed.get("final"):
        ini, fin = (looks.inicio(ed, [], z)[0] - timedelta(days=12)).isoformat(), (date.fromisoformat(ed["final"]) + timedelta(days=2)).isoformat()
        ofi = sorted((p for p in posts if p["rol"] == "oficial" and p["tipo"] != "historia"), key=lambda p: p["fecha"], reverse=True)  # lo último anunciado manda
        for p in ofi:
            for x in de_texto(p, z):
                if ini <= x["d"] <= fin and x["d"] >= p["fecha"][:10]:
                    q = prueba(x["titulo"]) if x["tipo"] == "evento" else None
                    poner({**x, "titulo": nombres[q] if q else x["titulo"], "prueba": q, "nota": x["titulo"] if q and norm(x["titulo"]) != norm(nombres[q]) else None})
        carteles = {}
        for p in ofi:
            q = prueba(p["texto"].split("\n\n")[0])
            for d in p.get("afiche") or [] if q else ():
                if ini <= d <= fin and d >= p["fecha"][:10]:
                    carteles.setdefault(q, []).append((d, p["url"]))
        for q, v in carteles.items():
            if not any(y.get("prueba") == q and y["via"] in ("mano", "oficial") for y in out):
                d = Counter(d for d, _ in v).most_common(1)[0][0]
                poner({"d": d, "titulo": nombres[q], "prueba": q, "via": "afiche", "url": next(u for e, u in v if e == d)})
        ocupados = [(y["d"], y["h"]) for y in out if y["via"] == "mano" and y["tipo"] == "evento"]
        for x in ed.get("agenda") or []:
            if not any(a <= x["h"] and x["d"] <= b for a, b in ocupados):
                es = traducir(x["titulo"])
                poner({**x, "titulo": es, "nota": x["titulo"] if es != x["titulo"] else None, "prueba": prueba(x["titulo"]), "via": "wikipedia"})
        ocupados = [(y["d"], y["h"]) for y in out if y["tipo"] == "evento"]
        for x in (lk or {}).get("pruebas", []):  # lo detectado solo completa días sin nada confirmado, y con varias cuentas de acuerdo
            if x["dias"] and x.get("cuentas", 0) >= 3 and x["id"] != "llegada" and not any(y.get("prueba") == x["id"] for y in out) and not any(a <= x["dias"][0] <= b for a, b in ocupados):
                poner({"d": x["dias"][0], "titulo": x["nombre"], "prueba": x["id"], "via": "visto"})
        if not any(y.get("prueba") == "final" for y in out):
            poner({"d": ed["final"], "titulo": "Final", "prueba": "final", "via": "wikipedia"})
    hechas = {y.get("prueba") for y in out}
    return {"agenda": sorted(out, key=lambda y: (y["d"], y.get("cuando") or "", y["tipo"] == "voto")),
            "sin_fecha": [nombres[i] for i in propias if i in nombres and i not in hechas] + cfg.get("sin_fecha", [])}


def anunciadas(ed, posts):
    """{prueba: día} según los anuncios: antes de ese día, lo que se publique sobre ella es promoción y no un look."""
    out = {}
    for x in armar(ed, posts)["agenda"]:
        if x.get("prueba") and x["tipo"] == "evento" and x["via"] in ("mano", "oficial", "afiche"):
            out[x["prueba"]] = min(out.get(x["prueba"], "9"), x["d"])
    return out
