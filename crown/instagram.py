"""Instagram por la API oficial de Meta (Business Discovery).

Lo que esta vía permite: fotos, carruseles, reels, textos y cifras de cualquier cuenta profesional (creador o empresa).
Lo que no: cuentas personales y privadas, y las historias. No hay forma autorizada de leerlas, y el panel lo dice.

La API da un presupuesto por hora. `Agenda` lo reparte: siempre se lee primero la cuenta más atrasada respecto de su
ritmo, así que ninguna queda abandonada aunque haya cientos."""
import json
import os
import re
import urllib.parse
from datetime import datetime, timedelta, timezone

from . import red
from .texto import norm, partes, patron_nombre, terminos_pais

API = "https://graph.facebook.com/v21.0/"
CAMPOS_POST = ("caption,media_url,thumbnail_url,permalink,timestamp,like_count,comments_count,media_type,media_product_type,"
               "children{media_url,media_type,thumbnail_url}")
PERFIL = "username,name,biography,website,followers_count,media_count,profile_picture_url"


class SinCupo(Exception):
    """Se acabó el presupuesto de la API: hay que esperar a la próxima vuelta."""


class NoVisible(Exception):
    """La cuenta no existe, cambió de nombre o es personal/privada."""


class Cliente:
    def __init__(self, llamadas, uso_maximo=80, token=None, yo=None):
        self.token, self.yo = token or os.environ.get("IG_TOKEN"), yo or os.environ.get("IG_USER_ID")
        self.quedan, self.uso_maximo, self.uso, self.hechas = llamadas, uso_maximo, 0, 0

    @property
    def listo(self):
        return bool(self.token and self.yo)

    def perfil(self, usuario, posts=0, desde=None):
        """Datos de la cuenta y, si se pide, sus últimas publicaciones (o las que siguen al cursor `desde`)."""
        if not self.listo or self.quedan <= 0 or self.uso >= self.uso_maximo:
            raise SinCupo("sin credenciales" if not self.listo else f"uso {self.uso}%")
        self.quedan -= 1
        self.hechas += 1
        campos = PERFIL + (f",media{f'.after({desde})' if desde else ''}.limit({posts}){{{CAMPOS_POST}}}" if posts else "")
        q = urllib.parse.urlencode({"fields": f"business_discovery.username({usuario}){{{campos}}}", "access_token": self.token})
        try:
            cuerpo, h = red.pedir(f"{API}{self.yo}?{q}", timeout=40, intentos=2)
        except red.ErrorHTTP as e:
            self._medir(e.headers)
            try:
                err = json.loads(e.cuerpo)["error"]
            except (ValueError, KeyError, TypeError):
                raise e
            cod, sub = err.get("code"), err.get("error_subcode")
            if cod in (4, 17, 32, 613) or 80000 <= (cod or 0) < 80010:
                self.uso = 100
                raise SinCupo(err.get("message", "")[:160]) from None
            if cod in (24, 100, 110) or sub in (2207013, 2207006):
                raise NoVisible(err.get("error_user_msg") or err.get("message", "")[:160]) from None
            raise RuntimeError(red.limpiar(f"código {cod}: {err.get('message', '')[:200]}")) from None
        self._medir(h)
        return json.loads(cuerpo)["business_discovery"]

    def _medir(self, h):
        """Meta informa en cada respuesta qué porcentaje del cupo va usado."""
        for k in ("x-app-usage", "x-business-use-case-usage"):
            try:
                v = json.loads((h or {}).get(k) or "{}")
            except ValueError:
                continue
            grupos = [v] if k == "x-app-usage" else [g for lst in v.values() for g in lst]
            for g in grupos:
                self.uso = max(self.uso, *(g.get(x) or 0 for x in ("call_count", "total_time", "total_cputime")))


def a_post(m, usuario):
    """Publicación de la API → ficha propia. 'src' son enlaces que caducan: solo sirven para archivar."""
    cod = re.search(r"/(?:p|reel|tv)/([\w-]+)", m.get("permalink") or "")
    if not cod:
        return None
    items = []
    for x in (m.get("children") or {}).get("data") or [m]:
        video = x.get("media_type") == "VIDEO"
        items.append({"t": "video" if video else "foto", "src": x.get("media_url"), "src_mini": x.get("thumbnail_url") if video else x.get("media_url")})
    tipo = "carrusel" if m.get("media_type") == "CAROUSEL_ALBUM" else "video" if m.get("media_type") == "VIDEO" else "foto"
    return {"id": "ig_" + cod[1], "red": "instagram", "url": m["permalink"], "de": usuario, "tipo": tipo,
            "fecha": m["timestamp"].replace("+0000", "+00:00"), "texto": (m.get("caption") or "")[:2200],
            "likes": m.get("like_count"), "coment": m.get("comments_count"), "media": items[:20]}


# ------------------------------------------------------------------ a quién leer ahora
def intervalo(cuenta, ed, hoy):
    """Horas entre lecturas según qué tan cerca está la final y si la cuenta está publicando. None = ya no se sigue."""
    final = ed.get("final")
    dias = (datetime.fromisoformat(final).date() - hoy).days if final else 200
    if dias < -ed.get("seguir", 120):
        return None
    if -4 <= dias <= 25:
        h = 2.0
    elif dias < 0:
        h = 24.0 if dias < -30 else 8.0
    else:
        h = 6.0 if dias <= 90 else 12.0
    if cuenta["tipo"] == "oficial":
        h = min(h, 8) / 4
    elif cuenta["tipo"] == "organizacion":
        h *= 2
    if ed.get("prioridad", 1) > 1:
        h *= 1.5
    ult = cuenta.get("ultimo_post")
    if ult and (hoy - datetime.fromisoformat(ult).date()).days > 21:
        h *= 2  # cuenta dormida
    return h


def agenda(cuentas, eds, ahora):
    """Cuentas que toca leer, de la más atrasada a la menos atrasada (en múltiplos de su propio intervalo)."""
    cola = []
    for u, c in cuentas.items():
        h = min((x for e in c["ediciones"] if e in eds for x in [intervalo(c, eds[e], ahora.date())] if x), default=None)
        if h is None:
            continue
        if c.get("fallos"):
            h = max(h, min(24 * 2 ** (c["fallos"] - 1), 24 * 14))  # no visible: se reintenta a 1, 2, 4… días
        leida = datetime.fromisoformat(c["leida"]) if c.get("leida") else None
        atraso = (ahora - leida).total_seconds() / 3600 / h if leida else 50 / h
        if atraso >= 1:
            cola.append((-atraso, u))
    return [u for _, u in sorted(cola)]


# ------------------------------------------------------------------ encontrar la cuenta de cada candidata
AJENO = re.compile(r"design|couture|atelier|make ?up|\bmua\b|hair|photograph|studio|jewel|boutique|bridal|fan ?(page|club)|updates|backup|parody", re.I)
REINA = re.compile(r"\bmiss\b|miss[a-z]*(?:univers|world|earth|grand|international|supra|cosmo|charm)|univers|reina|queen|pageant|beauty|model", re.I)


def adivinar(c):
    p = partes(c["nombre"], 2)
    if len(p) < 2:
        return []
    f, l = p[0], p[-1]
    out = [f + l, f"{f}.{l}", f"{f}_{l}", f + l + "_", f"_{f}{l}", f"{f}{l}official", f"{f}{l}oficial", f"{f}.{l}_", f"{l}{f}", f"{f}__{l}"]
    if len(p) > 2:
        out += [f + p[1], f"{f}.{p[1]}", f"{f}_{p[1]}", "".join(p)]
    return [u for u in dict.fromkeys(out) if 4 <= len(u) <= 30]


def menciones(c, posts):
    """Usuarios con el nombre de la candidata que aparecen en publicaciones donde sale ella. Meta quita la '@' del texto."""
    ps, cuenta = partes(c["nombre"], 4), {}
    for p in posts:
        for u in re.findall(r"(?<![#\w.])@?([a-z0-9][a-z0-9_.]{4,29})", p["texto"].lower()):
            u = u.strip(".")
            n = sum(x in u for x in ps)
            if n >= 2 or (n == 1 and re.search(r"[_.\d]", u)):
                cuenta[u] = cuenta.get(u, 0) + n
    return sorted(cuenta, key=lambda u: -cuenta[u])


def etiquetada(c, texto):
    """'Miss Cosmo Armenia 2026 - Naira Castro nairaa.castro' → nairaa.castro. El usuario debe ir justo tras el nombre y parecérsele."""
    rx, t, raices = patron_nombre(c["nombre"]), norm(texto), {x[:4] for x in partes(c["nombre"], 4)}
    for m in rx.finditer(t) if rx else ():
        h = re.match(r"[\s(:,|–-]*@?([a-z0-9_][a-z0-9_.]{5,29})(?![a-z0-9_.])", t[m.end():])
        u = h[1].rstrip(".") if h else ""
        junto = re.sub(r"[^a-z]", "", u)
        n = sum(x in junto for x in raices)
        if n >= 2 or n and (re.search(r"[_.\d]", u) or junto.startswith("miss") or len(junto) >= 9):
            return u
    return None


def es_ella(d, c):
    """¿El perfil devuelto por la API es de esta candidata? Exige nombre y apellido, y además una señal de país o de concurso."""
    usuario, nombre, bio = norm(d.get("username")), norm(d.get("name")), norm(d.get("biography"))
    if AJENO.search(f"{usuario} {nombre}"):
        return False
    ps = partes(c["nombre"])
    if len(ps) < 2:
        return False
    junto = usuario + " " + nombre
    apellido_y_nombre = ps[0] in junto and any(p in junto for p in ps[1:])
    senal = REINA.search(f"{usuario} {nombre} {bio}") or any(t in f"{nombre} {bio}" for t in terminos_pais(c))
    return bool(apellido_y_nombre and senal)


def vencida(iso, dias, ahora=None):
    return not iso or (ahora or datetime.now(timezone.utc)) - datetime.fromisoformat(iso) > timedelta(days=dias)
