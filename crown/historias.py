"""Historias de Instagram, a través de HikerAPI (servicio externo y de pago; no es una vía de Meta).

La API oficial solo entrega las historias propias, no las de otras cuentas. Por eso esto queda apagado hasta que exista el
secreto HIKER_KEY. No usa tu cuenta de Instagram ni salta la privacidad: una cuenta privada simplemente no se lee.
Cada lectura cuesta 1 consulta; el tope mensual está en config/ajustes.json."""
import json
import os
import urllib.parse
from datetime import datetime, timedelta, timezone

from . import red

API = "https://api.hikerapi.com/v1/user/stories/by/username"


class Detener(Exception):
    """Clave mala, sin saldo o demasiadas consultas: no tiene sentido seguir en esta vuelta."""


def clave():
    return os.environ.get("HIKER_KEY") or ""


def leer(usuario):
    """[publicación] con las historias vigentes de una cuenta. [] si no tiene o no es pública."""
    try:
        b, _ = red.pedir(f"{API}?{urllib.parse.urlencode({'username': usuario})}", timeout=40, intentos=1, headers={"x-access-key": clave(), "Accept": "application/json"})
    except red.ErrorHTTP as e:
        if e.codigo in (401, 402, 429):
            raise Detener({401: "la clave no es válida", 402: "se acabó el saldo", 429: "demasiadas consultas seguidas"}[e.codigo]) from None
        if e.codigo in (400, 403, 404):
            return []
        raise
    d = json.loads(b)
    return [p for p in (a_post(x, usuario) for x in (d if isinstance(d, list) else [])) if p]


def a_post(x, usuario):
    if not x.get("pk") or not x.get("taken_at"):
        return None
    f = datetime.fromisoformat(x["taken_at"].replace("Z", "+00:00"))
    f = (f if f.tzinfo else f.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
    video = x.get("media_type") == 2 or bool(x.get("video_url"))
    # las historias no traen texto: lo que etiquetan (lugar, cuentas, temas) sirve para saber de qué evento son
    partes = ["📍 " + y["location"]["name"] for y in x.get("locations") or [] if (y.get("location") or {}).get("name")]
    partes += ["@" + y["user"]["username"] for y in x.get("mentions") or [] if (y.get("user") or {}).get("username")]
    partes += ["#" + y["hashtag"]["name"] for y in x.get("hashtags") or [] if (y.get("hashtag") or {}).get("name")]
    return {"id": f"st_{x['pk']}", "red": "instagram", "url": f"https://www.instagram.com/stories/{usuario}/{x['pk']}/", "de": usuario, "tipo": "historia",
            "fecha": f.isoformat(timespec="seconds"), "texto": " ".join(partes)[:600], "likes": None, "coment": None,
            "media": [{"t": "video" if video else "foto", "src": x.get("video_url") if video else x.get("thumbnail_url"), "src_mini": x.get("thumbnail_url")}]}


def cola(cuentas, dias, ahora, horas):
    """Cuentas de concentraciones en curso cuya última lectura ya cumplió `horas`, la más atrasada primero."""
    corte, out = (ahora - timedelta(hours=horas)).isoformat(), []
    for u, x in cuentas.items():
        if x["tipo"] != "organizacion" and x.get("historias", "") < corte and any(-7 <= dias(e) <= 25 for e in x["ediciones"]):
            out.append((x.get("historias", ""), x["tipo"] != "oficial", u))
    return [u for *_, u in sorted(out)]
