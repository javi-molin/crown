"""Candidatas, fechas y resultados desde Wikipedia. Es la lista maestra: todo lo demás se cruza contra ella."""
import html
import re
import urllib.parse
from datetime import date, datetime, timezone

from . import agenda, red
from .texto import pais, slug

MESES = {m: i for i, m in enumerate("january february march april may june july august september october november december".split(), 1)}


API = "https://en.wikipedia.org/w/api.php?action=query&redirects=1&prop=revisions&format=json&formatversion=2&maxlag=5"


def _consulta(titulos, extra):
    """{título pedido: revisión}. Las páginas que no existen no aparecen."""
    d = red.obj(API + extra + "&titles=" + urllib.parse.quote("|".join(titulos)))
    if "query" not in d:
        raise RuntimeError(str(d.get("error"))[:200])
    alias, q = {}, d["query"]
    for r in q.get("normalized", []) + q.get("redirects", []):
        alias[r["to"]] = alias.pop(r["from"], r["from"])
    return {alias.get(p["title"], p["title"]): p["revisions"][0] for p in q["pages"] if p.get("revisions")}


def versiones(titulos):
    """{título: número de revisión}, hasta 50 páginas en un solo pedido liviano."""
    return {t: r["revid"] for i in range(0, len(titulos), 50) for t, r in _consulta(titulos[i:i + 50], "&rvprop=ids").items()}


def bajar(titulo):
    r = _consulta([titulo], "&rvprop=content&rvslots=main").get(titulo)
    return r["slots"]["main"]["content"] if r else ""


def _sin_ruido(s):
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"<ref[^>/]*/>", "", s)
    s = re.sub(r"<ref.*?</ref>", "", s, flags=re.S)
    return s


def limpio(s):
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"\{\{sortname\|([^|{}]*)\|([^|{}]*)[^{}]*\}\}", r"\1 \2", s, flags=re.I)
    s = re.sub(r"\{\{(?:flagu|flag|flagcountry|noflag)\|([^|{}]+)[^{}]*\}\}", r"\1", s, flags=re.I)
    s = re.sub(r"\{\{(?:hlist|ubl|ublist|plainlist|unbulleted list)\s*\|([^{}]*)\}\}", lambda m: m[1].replace("|", ", "), s, flags=re.I)
    for _ in range(3):
        s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\[https?://\S+ ([^\]]+)\]", r"\1", s)
    s = re.sub(r"'{2,}|<[^>]+>", "", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip(" ,\u200b")


def seccion(t, nombres):
    m = re.search(rf"^(==+)\s*(?:{nombres})\s*\1\s*$", t, re.M | re.I)
    if not m:
        return ""
    resto = t[m.end():]
    fin = re.search(rf"^={{2,{len(m[1])}}}[^=]", resto, re.M)
    return resto[:fin.start()] if fin else resto


def _partir(linea, sep):
    """Separa por `sep` ignorando lo que está dentro de [[ ]] o {{ }}."""
    out, nivel, act, i = [], 0, "", 0
    while i < len(linea):
        dos = linea[i:i + 2]
        if dos in ("[[", "{{"):
            nivel, act, i = nivel + 1, act + dos, i + 2
        elif dos in ("]]", "}}"):
            nivel, act, i = nivel - 1, act + dos, i + 2
        elif nivel == 0 and linea.startswith(sep, i):
            out.append(act)
            act, i = "", i + len(sep)
        else:
            act, i = act + linea[i], i + 1
    return out + [act]


def _celda(c):
    p = _partir(c, "|")
    return p[1] if len(p) == 2 and "=" in p[0] else c


def filas(tabla):
    """[[celda cruda…]…] con la cabecera primero; expande rowspan."""
    out, pend = [], {}
    for trozo in re.split(r"^\s*\|-.*$", tabla, flags=re.M):
        celdas, cab, datos = [], False, False
        for ln in trozo.splitlines():
            s = ln.strip()
            if not s or s.startswith(("{|", "|}", "|+")):
                continue
            if s[0] == "!":
                cab = True
                celdas += re.split(r"!!|\|\|", s[1:])
            elif s[0] == "|":
                datos = True
                celdas += _partir(s[1:], "||")
            elif celdas:
                celdas[-1] += "\n" + ln
        if not celdas:
            continue
        fila, i, col = [], 0, 0
        while i < len(celdas) or col in pend:
            if col in pend:
                n, val = pend.pop(col)
                fila.append(val)
                if n > 1:
                    pend[col] = (n - 1, val)
            else:
                m = re.search(r'rowspan\s*=\s*"?(\d+)', celdas[i].split("{{")[0])
                fila.append(_celda(celdas[i]))
                if m and int(m[1]) > 1:
                    pend[col] = (int(m[1]) - 1, fila[-1])
                i += 1
            col += 1
        out.append((cab and not datos, fila))
    return out


def _articulo(cruda):
    """Título de Wikipedia de la candidata, si tiene artículo propio."""
    m = re.search(r"\{\{sortname\|([^|{}]*)\|([^|{}]*)((?:\|[^{}]*)?)\}\}", cruda, re.I)
    if m:
        if "nolink" in m[3]:
            return None
        extra = [x for x in m[3].split("|") if x and "=" not in x]
        return (extra[0] if extra else f"{m[1]} {m[2]}").strip()
    m = re.search(r"\[\[([^|\]#]+)", cruda)
    return m[1].strip() if m else None


def candidatas(t):
    """Lista de candidatas de la página de una edición."""
    b = _sin_ruido(seccion(t, "Contestants|Candidates|Delegates|Confirmed contestants|Participants"))
    i = b.find("{|")
    if i < 0:
        return []
    f = filas(b[i:b.find("\n|}", i)])
    cab = next((c for es, c in f if es), [])
    col = {}
    for n, h in enumerate(cab):
        h = limpio(_celda(h)).lower()
        for k, rx in (("pais", r"countr|territor|region"), ("nombre", r"contestant|candidate|delegate|name"), ("edad", r"^age"), ("ciudad", r"hometown|city|residence")):
            if k not in col and re.search(rx, h):
                col[k] = n
    if "pais" not in col or "nombre" not in col:
        return []
    out, vistos = [], set()
    for es_cab, c in f:
        if es_cab or len(c) <= max(col["pais"], col["nombre"]):
            continue
        nombre, p = limpio(c[col["nombre"]]), limpio(c[col["pais"]])
        if not p or not re.search(r"[^\W\d_]{2}", nombre) or nombre.upper() in ("TBA", "TBD", "VACANT"):
            continue
        val = lambda k: limpio(c[col[k]]) if k in col and len(c) > col[k] else ""
        edad = re.match(r"\d{2}\b", val("edad"))
        d = {**pais(p), "nombre": nombre, "edad": int(edad[0]) if edad else None, "ciudad": val("ciudad") or None, "wp": _articulo(c[col["nombre"]])}
        if (d["edad"] or 99) < 18 or d["slug"] in vistos:  # solo mayores de edad
            continue
        vistos.add(d["slug"])
        out.append(d)
    return out


def _campo(t, nombre):
    m = re.search(rf"^\s*\|\s*{nombre}\s*=(.*?)(?=^\s*\|\s*\w+\s*=|^\}}\}})", t[:12000], re.M | re.S)
    return limpio(_sin_ruido(m[1])) if m else ""


def fecha(txt):
    t = txt.lower()
    m = re.search(r"(\d{1,2})\s+([a-z]+)\s+(\d{4})", t)
    if m and m[2] in MESES:
        return date(int(m[3]), MESES[m[2]], int(m[1])).isoformat()
    m = re.search(r"([a-z]+)\s+(\d{1,2}),?\s+(\d{4})", t)
    if m and m[1] in MESES:
        return date(int(m[3]), MESES[m[1]], int(m[2])).isoformat()
    return None


def _pais_de(linea):
    m = re.search(r"\{\{(?:flagu|flag|flagcountry|noflag|flagicon|flagdeco)\|([^|{}]+)", linea, re.I)
    if not m:
        return None
    if re.match(r"\{\{(flagicon|flagdeco)", m[0], re.I):  # el código no sirve: el nombre viene después
        resto = limpio(linea[m.end():].split("}}", 1)[-1])
        return re.split(r"\s+[–—-]\s+", resto)[0].strip() or None
    return m[1].strip()


ES = [(r"1st runner", "1.ª finalista"), (r"2nd runner", "2.ª finalista"), (r"3rd runner", "3.ª finalista"), (r"4th runner", "4.ª finalista"),
      (r"5th runner", "5.ª finalista"), (r"miss earth\W+air", "Miss Air"), (r"miss earth\W+water", "Miss Water"), (r"miss earth\W+fire", "Miss Fire"),
      (r"^virreina", "Virreina")]


def resultados(t):
    """{slug_país: {'puesto': n, 'lugar': texto}} en el orden de la tabla de posiciones."""
    b = _sin_ruido(seccion(t, "Placements|Final results|Results"))
    i = b.find("{|")
    if i < 0:
        return {}
    out, n = {}, 0
    for es_cab, c in filas(b[i:b.find("\n|}", i)]):
        if es_cab or len(c) < 2:
            continue
        lugar = limpio(c[0])
        paises = [p for ln in "\n".join(c[1:]).splitlines() for p in [_pais_de(ln)] if p]
        if not lugar or not paises:
            continue
        n += 1
        lugar = "Ganadora" if n == 1 else next((es for rx, es in ES if re.search(rx, lugar.lower())), lugar)
        for p in paises:
            out.setdefault(pais(p)["slug"], {"puesto": n, "lugar": lugar})
    return out


def edicion(conc, anio, t):
    sede = _campo(t, "venue")
    return {"id": f"{conc['id']}-{anio}", "concurso": conc["id"], "anio": anio, "nombre": f"{conc['nombre']} {anio}",
            "final": fecha(_campo(t, "date")), "sede": sede or None, "wiki": conc["wiki"].format(y=anio),
            "transmision": _campo(t, "broadcaster") or None}


def paginas(concursos, hoy=None):
    """{título: (concurso, año)} del año pasado, este y el siguiente."""
    y = (hoy or datetime.now(timezone.utc).date()).year
    return {c["wiki"].format(y=a).replace("_", " "): (c, a) for c in concursos for a in (y - 1, y, y + 1)}


def leer(conc, anio, t):
    """→ (edición, [candidatas]) de una página."""
    e, cs, res = edicion(conc, anio, t), candidatas(t), resultados(t)
    e["agenda"] = agenda.de_wiki(t, e["final"])
    for x in cs:
        x.update(id=f"{e['id']}/{x['slug']}", edicion=e["id"], **res.get(x["slug"], {}))
    return e, cs
