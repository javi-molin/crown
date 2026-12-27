"""Fotos y fichas oficiales, leídas de la web de cada concurso.

Cada lector devuelve una lista de {'pais', 'nombre'?, 'foto', 'pagina', 'alto'?, 'ocupacion'?, 'idiomas'?, 'bio'?}.
`cruzar` la une con la lista maestra por país; si el nombre publicado es de otra persona, descarta la ficha."""
import html
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from . import red
from .texto import pais, partes, plano


def _limpio(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def missinternational(anio, _cs):
    """La única web que publica el Instagram de todas: una ventana emergente por candidata."""
    url = f"https://www.miss-international.org/en/{anio}/contestants/"
    pagina, out = red.texto(url), []
    for b in re.split(r'data-remodal-id="pro_\d+"', pagina)[1:]:
        foto, p, n = re.search(r'class="clPop_L"><img[^>]+src="([^"]+)"', b), re.search(r'clPop_01">(.*?)</h2>', b, re.S), re.search(r'clPop_02">(.*?)</dt>', b, re.S)
        if not (foto and p and n):
            continue
        # el sitio prohíbe algunas fotos grandes (403); la de la lista, algo menor, sí se puede ver
        lista = re.search(rf'src="([^"]+/prof/{anio}374{re.escape(foto[1].split(f"{anio}400")[-1])})"', pagina)
        ig = re.search(r'instagram\.com/([\w.]+)', b.split('class="clClose"')[0])
        dato = lambda k: next((_limpio(x) for x in re.findall(rf'clPop_03">\s*{k}\s*</dt>\s*<dd[^>]*>(.*?)</dd>', b, re.S)), None)
        out.append({"pais": _limpio(p[1]), "nombre": _limpio(n[1]), "foto": urllib.parse.urljoin(url, foto[1]), "foto2": lista and urllib.parse.urljoin(url, lista[1]), "pagina": url,
                    "ocupacion": dato("Occupation"), "alto": (re.search(r"\d{3}", dato("Height") or "") or [None])[0],
                    "instagram": ig[1].lower().strip(".") if ig else None})
    return out


def missearth(anio, _cs):
    url = "https://www.missearth.tv/delegates/"
    t = red.texto(url)
    out = []
    for b in re.split(r'(?=<div class="elementor-image-box-wrapper">)', t)[1:]:
        titulo = re.search(r'image-box-title">(.*?)</', b, re.S)
        foto = re.search(r'src="([^"]+/uploads/(\d{4})/[^"]+)"', b)
        if titulo and foto and foto[2] == str(anio):  # la página no dice el año: se comprueba en la ruta de la foto
            grandes = re.findall(r"(https://\S+) (\d+)w", b)
            mejor = max(grandes, key=lambda x: int(x[1]))[0] if grandes else foto[1]
            out.append({"pais": _limpio(titulo[1]), "foto": mejor, "pagina": url})
    return out


def misssupranational(anio, _cs):
    t = red.texto(f"https://www.misssupranational.com/contestants/{anio}/")
    fichas = re.findall(rf'href="(https://www\.misssupranational\.com/contestant/[^"]+-{anio}/?)"', t)

    def una(u):
        try:
            p = red.texto(u)
        except red.ErrorHTTP:
            return None
        foto = re.search(r'profile__photo">.*?</div>', p, re.S)
        urls = re.findall(r"(https://\S+?\.(?:webp|jpe?g|png)) (\d+)w", foto[0]) if foto else []
        pa, no = re.search(r'profile__country">(.*?)<', p), re.search(r'profile__name">(.*?)<', p)
        bio = re.search(r'profile__bio">(.*?)</div>', p, re.S)
        if not (urls and pa):
            return None
        return {"pais": _limpio(pa[1]), "nombre": _limpio(no[1]) if no else None, "foto": max(urls, key=lambda x: int(x[1]))[0], "pagina": u,
                "bio": re.sub(r"^About .*?\d{4} |Read her full introduction ?", "", plano(bio[1]))[:1500] if bio else None}
    with ThreadPoolExecutor(4) as ex:
        return [x for x in ex.map(una, dict.fromkeys(fichas)) if x]


def misscosmo(anio, _cs):
    url, out = "https://misscosmo.com/competition/", []
    for b in red.texto(url).split("<model-item")[1:]:
        foto, p, n = re.search(r'src="([^"]+/uploads/(\d{4})/[^"]+)"', b), re.search(r'model-country">(.*?)</div>', b, re.S), re.search(r"<h3>(.*?)</h3>", b, re.S)
        if not (foto and p and n) or int(foto[2]) != anio:
            continue
        dato = lambda k: next((_limpio(x) for x in re.findall(rf"<strong>\s*{k}[^<]*:</strong>(.*?)</li>", b, re.S)), None)
        largos = [x for x in map(_limpio, re.findall(r"<li>((?!\s*<strong>).*?)</li>", b, re.S)) if len(x) > 80]
        out.append({"pais": _limpio(p[1]), "nombre": _limpio(n[1]), "foto": foto[1], "pagina": url, "ocupacion": (dato("Education") or "")[:200] or None,
                    "alto": (re.search(r"1\d\d", dato("H?eight") or "") or [None])[0], "bio": largos[0][:1500] if largos else None})
    return out


def missworld(anio, cs):
    def una(c):
        u = f"https://rtb.missworld.com/{c['slug']}/contestants/{c['slug']}-{anio}"
        try:
            p = red.texto(u, intentos=2)
        except red.ErrorHTTP:
            return None
        ti = re.search(r'og:title" content="([^"]+)"', p)
        im = re.search(r'og:image" content="([^"]+)"', p)
        if not (ti and im and str(anio) in ti[1] and " - " in ti[1]):
            return None
        d = {"pais": c["pais"], "nombre": _limpio(ti[1].split(" - ", 1)[1]).title(), "foto": im[1], "pagina": u}
        tx = plano(p)
        for k, rx in (("alto", r"Height: ?(\d{3})\b"), ("ocupacion", r"Occupation: (.{3,140}?) (?:Languages|Hobbies|Age|Height|Education)\b"), ("idiomas", r"Languages: (.{3,70}?)(?= (?:A|An|As|At|Born|From|With|Hobbies|She|[A-Z][a-z]+ is)\b)")):
            m = re.search(rx, tx)
            if m:
                d[k] = m[1].strip()
        return d
    with ThreadPoolExecutor(4) as ex:
        return [x for x in ex.map(una, cs) if x]


LECTORES = {f.__name__: f for f in (missinternational, missearth, misssupranational, misscosmo, missworld)}


def misma_persona(a, b):
    """True si comparten al menos una parte del nombre (los sitios abrevian y cambian el orden)."""
    pa, pb = partes(a), partes(b)
    return not pa or not pb or any(x == y or (len(x) > 4 and len(y) > 4 and (x.startswith(y[:5]) or y.startswith(x[:5]))) for x in pa for y in pb)


def cruzar(cs, fichas):
    """Agrega 'oficial' a cada candidata. Devuelve (asignadas, [descartes])."""
    por_iso, por_slug, n, fuera = {}, {c["slug"]: c for c in cs}, 0, []
    for c in cs:
        por_iso.setdefault(c["iso"] or c["slug"], []).append(c)
    for f in fichas:
        p = pais(f["pais"])
        c = por_slug.get(p["slug"])
        if not c and p["iso"] and len(por_iso.get(p["iso"], [])) == 1:
            c = por_iso[p["iso"]][0]
        if not c:
            fuera.append(f"{f['pais']}: no está en la lista")
        elif f.get("nombre") and not misma_persona(f["nombre"], c["nombre"]):
            fuera.append(f"{f['pais']}: la web dice {f['nombre']} y la lista {c['nombre']}")
        else:
            c["oficial"] = {k: v for k, v in f.items() if v and k != "pais"}
            n += 1
    return n, fuera
