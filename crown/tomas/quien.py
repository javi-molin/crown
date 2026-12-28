"""De quién es cada toma. Tres pruebas independientes, y ninguna decide sola si las otras la contradicen:
la cara contra la foto oficial, el país escrito en la banda o en la pantalla, y lo que se vio segundos antes y después."""
import re
from difflib import SequenceMatcher

import cv2
import numpy as np

from .. import red
from ..texto import norm

IGUAL, PARECE, VENTAJA = 0.42, 0.33, 0.07   # similitud de coseno: la misma persona, probable, y cuánto debe ganarle a la segunda
OTROS = {"united-states": ["usa", "united states of america"], "united-states-virgin-islands": ["us virgin islands", "u.s. virgin islands", "virgin islands", "us virgin island", "us virgin"], "great-britain": ["great britain", "united kingdom"], "turkey": ["turkiye"],
         "czech-republic": ["czechia", "czech"], "cote-d-ivoire": ["ivory coast", "cote divoire"], "south-korea": ["korea"], "macau": ["macao"], "netherlands": ["holland"], "united-arab-emirates": ["uae"], "myanmar": ["burma"], "bosnia-and-herzegovina": ["bosnia"], "dominican-republic": ["dominican rep", "dominicana"]}
_letras = lambda s: re.sub(r"[^a-z]", "", norm(s))


class Paises:
    """Reconoce el país de una candidata en un texto leído por cámara: cortado, con letras cambiadas o pegado a otras palabras."""
    def __init__(self, cands):
        self.de = {c["id"]: sorted({_letras(x) for x in (c["pais"], c.get("es") or "", *OTROS.get(c["slug"], []))} - {""}, key=len, reverse=True) for c in cands}

    def leer(self, textos):
        """textos: [(texto, confianza, …)] → {id: certeza 0..1}. Si caben dos países, gana el que explica más letras."""
        todos, hay = [_letras(x[0]) for x in textos if x[1] >= .6], {}
        junto = [*todos, *(a + b for a, b in zip(todos, todos[1:]))]
        for i, nombres in self.de.items():
            for n in nombres:
                for t in junto:
                    v = self._calce(n, t)
                    if v > hay.get(i, (0, 0))[0]:
                        hay[i] = (v, len(n))
        if not hay:
            return {}
        largo = max(l for v, l in hay.values() if v >= .8) if any(v >= .8 for v, _ in hay.values()) else 0
        # "Guinea" dentro de "Equatorial Guinea", "China" junto a "Hong Kong": manda el nombre más largo leído entero
        out = {i: v for i, (v, l) in hay.items() if not largo or (v >= .8 and l == largo)}
        return out if len(out) == 1 else {}

    @staticmethod
    def _calce(n, t):
        if len(n) <= 3:
            return .9 if t == n else 0
        if n in t and len(n) >= max(4, .4 * len(t)):
            return 1.0
        if len(t) >= 5 and len(t) >= .55 * len(n) and t in n:
            return .82
        r = SequenceMatcher(None, n, t).ratio()
        return .85 if len(t) >= 5 and r >= .84 else 0


def galeria(ojo, cand, posts, base, tope=6):
    """Huellas de una candidata: su foto oficial y las fotos de su cuenta donde sale la misma cara."""
    def caras(ruta):
        im = cv2.imdecode(np.frombuffer(red.pedir(base + ruta, timeout=30, intentos=2)[0], np.uint8), cv2.IMREAD_COLOR)
        return [ojo.huella(im, c) for c in ojo.caras(im)[:3] if c[3] > 50]
    out = []
    of = (cand.get("fotos") or {}).get("oficial") or {}
    try:
        out += caras(of["f"])[:1] if of.get("f") else []
    except Exception:
        pass
    propias = [m["f"] for p in posts if p.get("rol") == "candidata" and p.get("quien") == [cand["id"]] for m in p["media"] if m["t"] == "foto" and m.get("f")][:tope * 2]
    sueltas = []
    for r in propias:
        if len(out) > tope:
            break
        try:
            hs = caras(r)
        except Exception:
            continue
        if out:
            out += [h for h in hs if h @ out[0] >= .38][:1]
        elif len(hs) == 1:
            sueltas.append(hs[0])
    if not out and len(sueltas) >= 3:   # sin foto oficial: la cara que se repite en su cuenta
        s = np.array(sueltas) @ np.array(sueltas).T
        k = int((s > .4).sum(1).argmax())
        out = [h for h, v in zip(sueltas, s[k]) if v > .4] if (s[k] > .4).sum() >= 3 else []
    return np.array(out) if out else None


def parecido(h, g):
    """La similitud con las dos huellas más cercanas: una foto muy retocada no arrastra al resto."""
    return float(np.sort(g @ h)[-2:].mean()) if g is not None and len(g) else 0.0


def protagonista(planos, gal=None):
    """Para una pieza dedicada: agrupa las caras y devuelve (pistas suyas, parecido con su galería).
    Es la persona que más se ve; si hay galería, la que más se le parece entre las que se ven bastante."""
    ps = [(p, q) for p in planos for q in p["pistas"]]
    if not ps:
        return [], 0.0
    grupos = []
    peso = lambda q: sum(c[4] * (.3 + c[7]) for c in q["puntos"])
    for p, q in sorted(ps, key=lambda x: -peso(x[1])):
        g = max(grupos, key=lambda g: float(g["h"] @ q["huella"]), default=None)
        if g is not None and g["h"] @ q["huella"] >= .4:
            g["xs"].append((p, q))
            h = sum(y["huella"] * peso(y) for _, y in g["xs"])
            g["h"] = h / np.linalg.norm(h)
        else:
            grupos.append({"h": q["huella"], "xs": [(p, q)]})
    for g in grupos:
        g["peso"], g["sim"] = sum(peso(q) for _, q in g["xs"]), parecido(g["h"], gal)
    tope = max(g["peso"] for g in grupos)
    fuertes = [g for g in grupos if g["peso"] >= .12 * tope]
    el = max(fuertes, key=lambda g: (g["sim"] if gal is not None and g["sim"] >= PARECE else 0, g["peso"]))
    ref = el["h"]
    suyas = [(p, q) for p, q in ps if q["huella"] @ ref >= .36 or parecido(q["huella"], gal) >= IGUAL]
    return suyas, el["sim"]


def asignar(pistas, gals, lecturas, cerca=25):
    """Para una transmisión. pistas: [{t, huella}]; gals: {id: huellas | None}; lecturas: [(id en su banda, id en la pantalla)], None si no se leyó.
    → [(id | None, certeza 0..1, motivo o a quién se parece)]. Dos rondas: lo seguro enseña cómo se ve cada una esa noche, y con eso se resuelve lo demás.
    La pantalla nunca basta sola: detrás de quien anima también se lee el país que viene."""
    ids = list(gals)
    vistas = {i: [] for i in ids}

    def ronda(ya):
        out = []
        for k, (p, (banda, pantalla)) in enumerate(zip(pistas, lecturas)):
            sims = {i: max(parecido(p["huella"], gals[i]), .97 * max((float(p["huella"] @ h) for j, h in vistas[i] if j != k), default=0)) for i in ids}
            orden = sorted(ids, key=lambda i: -sims[i])[:2]
            a, sa = orden[0], sims[orden[0]]
            ventaja = sa - (sims[orden[1]] if len(orden) > 1 else 0)
            if banda and (sims[banda] >= PARECE - .08 or gals[banda] is None):
                out.append((banda, .99 if sims[banda] >= PARECE else .9, "banda y cara" if sims[banda] >= PARECE else "banda"))
            elif sa >= IGUAL and ventaja >= VENTAJA:
                out.append((a, .75 if banda else min(.97, .8 + sa / 4), "cara"))
            elif banda and sa < PARECE:
                out.append((banda, .8, "banda"))
            elif pantalla and sims[pantalla] >= PARECE - .04 and sims[pantalla] >= sa - VENTAJA:
                out.append((pantalla, .9, "pantalla y cara"))
            elif ya and sa >= PARECE and any(o[0] == a and o[1] >= .8 and abs(q["t"] - p["t"]) <= cerca for q, o in zip(pistas, ya) if q is not p):
                out.append((a, .75, "cara y continuidad"))
            else:
                out.append((None, round(sa, 2), banda or (a if sa >= PARECE - .05 else pantalla)))
        return out
    primera = ronda(None)
    for k, (p, (i, c, _)) in enumerate(zip(pistas, primera)):
        if i and c >= .85:
            vistas[i].append((k, p["huella"]))
    return ronda(primera)
