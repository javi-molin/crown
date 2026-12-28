"""De quién es cada toma. Tres pruebas independientes, y ninguna decide sola si las otras la contradicen:
la cara contra la foto oficial, el país escrito en la banda o en la pantalla, y lo que se vio segundos antes y después."""
import re
from collections import Counter
from difflib import SequenceMatcher

import cv2
import numpy as np

from .. import red
from ..texto import norm

IGUAL, PARECE, VENTAJA, JUNTA = 0.5, 0.33, 0.07, 0.6   # similitud de coseno: la misma persona, probable, cuánto debe ganarle a la segunda, y misma persona la misma noche
OTROS = {"united-states": ["usa", "united states of america"], "united-states-virgin-islands": ["us virgin islands", "u.s. virgin islands", "virgin islands", "us virgin island", "us virgin"], "great-britain": ["great britain", "united kingdom"], "turkey": ["turkiye"],
         "czech-republic": ["czechia", "czech"], "cote-d-ivoire": ["ivory coast", "cote divoire"], "south-korea": ["korea"], "macau": ["macao"], "netherlands": ["holland"], "united-arab-emirates": ["uae"], "myanmar": ["burma"], "bosnia-and-herzegovina": ["bosnia"], "dominican-republic": ["dominican rep", "dominicana"]}
SUYA = 0.45   # dentro de una pieza ya se sabe cómo se ve esa noche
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
    suyas = [(p, q) for p, q in ps if q["huella"] @ ref >= SUYA or parecido(q["huella"], gal) >= IGUAL]
    return suyas, el["sim"]


def misma(suyas):
    """Cómo se ve ella en este video: promedio de sus apariciones, según cuánto se la ve."""
    h = sum(q["huella"] * len(q["puntos"]) * q["puntos"][len(q["puntos"]) // 2][4] for _, q in suyas)
    return h / np.linalg.norm(h)


def comprobar(ojo, im, x, y, h, ref):
    """¿La cara que está en (x, y) es la suya? → similitud, o None si ahí no se ve una cara (perfil, pelo, movimiento)."""
    e = min(1, 1280 / im.shape[0])
    c = min(ojo.caras(cv2.resize(im, None, fx=e, fy=e, interpolation=cv2.INTER_AREA) if e < 1 else im), key=lambda c: np.hypot(c[0] + c[2] / 2 - x * e, c[1] + c[3] / 2 - y * e), default=None)
    if c is None or np.hypot(c[0] + c[2] / 2 - x * e, c[1] + c[3] / 2 - y * e) > 1.2 * h * e:
        return None
    return float(ojo.huella(cv2.resize(im, None, fx=e, fy=e, interpolation=cv2.INTER_AREA) if e < 1 else im, c) @ ref)


def _grupos(H, marcas, junta=JUNTA):
    """Reúne las apariciones de una misma persona a lo largo de la noche, por parecido promedio entre todas ellas. → [[índices]].
    Dos apariciones con países distintos en la banda no se juntan nunca. Es exigente a propósito: separar de más se arregla después; mezclar, no."""
    S, n = (H @ H.T).astype(np.float32), len(H)
    np.fill_diagonal(S, -9)
    gs, peso, marca = [[k] for k in range(n)], np.ones(n), list(marcas)
    while n > 1:
        a, b = np.unravel_index(int(S.argmax()), S.shape)
        if S[a, b] < junta:
            break
        if marca[a] and marca[b] and marca[a] != marca[b]:
            S[a, b] = S[b, a] = -5
            continue
        S[a] = (S[a] * peso[a] + S[b] * peso[b]) / (peso[a] + peso[b])
        S[:, a] = S[a]
        S[a, a] = S[b] = S[:, b] = -9
        peso[a] += peso[b]
        marca[a] = marca[a] or marca[b]
        gs[a] += gs[b]
        gs[b] = []
    return [g for g in gs if g]


def por_leer(pistas, tope=5):
    """De cada persona, los momentos en que conviene leer la banda y la pantalla: los mejores y separados entre sí. → [índices]"""
    if not pistas:
        return []
    out = []
    for g in _grupos(np.array([p["huella"] for p in pistas]), [None] * len(pistas)):
        g.sort(key=lambda k: -pistas[k]["peso"])
        n = max(tope, len(g) // 4)   # quien aparece toda la noche se lee más: así se nota si acompaña a muchas
        lejos = [k for i, k in enumerate(g) if all(abs(pistas[k]["t"] - pistas[j]["t"]) > 4 for j in g[:i])]
        out += list(dict.fromkeys([*lejos, *g]))[:n]
    return sorted(out)


def asignar(pistas, gals, lecturas, cerca=25):
    """Para una transmisión. pistas: [{t, huella, peso}]; gals: {id: huellas | None}; lecturas: [(id en su banda, id en la pantalla)], None si no se leyó.
    → [(id | None, certeza 0..1, motivo o a quién se parece)].

    Primero se agrupa a cada persona y recién después se decide quién es, con todo lo que se vio de ella: así una mala toma no engaña,
    y quien anima o entrega las bandas queda fuera, porque a su lado se leen muchos países distintos."""
    if not pistas:
        return []
    H, W, ids, gs = np.array([p["huella"] for p in pistas]), np.array([float(p.get("peso", 1)) for p in pistas]), list(gals), []
    for xs in _grupos(H, [l[0] for l in lecturas]):
        c = (H[xs] * W[xs, None]).sum(0)
        gs.append({"xs": xs, "c": c / np.linalg.norm(c)})
    for g in gs:
        bandas, pantallas = (Counter(lecturas[k][j] for k in g["xs"] if lecturas[k][j]) for j in (0, 1))
        sims = {i: parecido(g["c"], gals[i]) for i in ids}
        orden = sorted(ids, key=lambda i: -sims[i])[:2]
        a, sa = orden[0], sims[orden[0]]
        ventaja = sa - (sims[orden[1]] if len(orden) > 1 else 0)
        clara = lambda c: next((i for i, n in c.most_common(1) if n >= .6 * sum(c.values())), None)
        b, s = clara(bandas), clara(pantallas)
        g["sims"], g["de"] = sims, None
        if len(bandas) >= 3 and not b:
            g["duda"] = (None, 0.0)                       # anima, acompaña o entrega
        elif b and (sims[b] >= PARECE or (sims[b] >= PARECE - .08 and a == b)):
            g["de"] = (b, .99, "banda y cara")
        elif b and gals[b] is None and sa < IGUAL + .1:
            g["de"] = (b, .9 if bandas[b] > 1 else .8, "banda")
        elif sa >= IGUAL and ventaja >= VENTAJA and b in (None, a):
            g["de"] = (a, min(.97, .75 + sa / 3), "cara")
        elif s and sims[s] >= PARECE and sims[s] >= sa - VENTAJA and b in (None, s):
            g["de"] = (s, .9, "pantalla y cara")
        else:
            g["duda"] = (b or (a if sa >= PARECE else None), 0.0 if b else round(sa, 2))   # 0: lo dice la banda, pero la cara no acompaña
    # una candidata es una sola persona: si dos grupos la reclaman y no se parecen entre sí, vale el de mejor prueba
    for i in ids:
        suyos = sorted((g for g in gs if g["de"] and g["de"][0] == i), key=lambda g: (g["de"][2] != "banda y cara", -g["sims"][i], -len(g["xs"])))
        for g in suyos[1:]:
            if g["c"] @ suyos[0]["c"] < PARECE:
                g["de"], g["duda"] = None, (i, round(g["sims"][i], 2))
    out = [None] * len(pistas)
    seguros = [g for g in gs if g["de"]]
    for g in gs:
        for k in g["xs"]:
            if g["de"]:
                out[k] = g["de"]
                continue
            out[k] = (None, g["duda"][1], g["duda"][0])
            if len(g["xs"]) > 2 or not seguros:
                continue
            # una toma suelta y difícil (perfil, movimiento), segundos antes o después de una segura
            v = sorted(((float(H[k] @ o["c"]), n) for n, o in enumerate(seguros)), reverse=True)[:2]
            o = seguros[v[0][1]]
            juntas = any(pistas[j].get("ini", 0) < pistas[k].get("fin", 0) and pistas[k].get("ini", 0) < pistas[j].get("fin", 0) for j in o["xs"])   # se ven a la vez: es otra persona
            if not juntas and v[0][0] >= PARECE + .03 and v[0][0] - (v[1][0] if len(v) > 1 else 0) >= VENTAJA and any(abs(pistas[j]["t"] - pistas[k]["t"]) <= cerca for j in o["xs"]):
                out[k] = (o["de"][0], .75, "cara y continuidad")
    return out
