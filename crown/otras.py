"""TikTok, YouTube y noticias. De TikTok y YouTube se guarda la ficha (texto, miniatura, enlace, cifras), no el archivo."""
import hashlib
import html
import re
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from . import red
from .texto import norm


def tiktok(usuario, n=12):
    """→ (nombre visible, [publicaciones]). None si la cuenta no existe."""
    import yt_dlp
    opts = {"quiet": True, "no_warnings": True, "extract_flat": True, "playlistend": n, "socket_timeout": 20, "retries": 1, "extractor_retries": 1,
            "logger": type("Mudo", (), {k: staticmethod(lambda *_: None) for k in ("debug", "info", "warning", "error")})()}
    with yt_dlp.YoutubeDL(opts) as y:
        try:
            d = y.extract_info(f"https://www.tiktok.com/@{usuario}", download=False)
        except yt_dlp.utils.DownloadError as e:
            if re.search(r"private|not exist|unable to find|secondary user ID", str(e), re.I):
                return None, []
            raise RuntimeError(str(e)[:200]) from None
    out, nombre = [], None
    for e in d.get("entries") or []:
        nombre = nombre or e.get("channel")
        if not e.get("timestamp"):
            continue
        minis = [t["url"] for t in e.get("thumbnails") or [] if t.get("url")]
        out.append({"id": f"tt_{e['id']}", "red": "tiktok", "url": f"https://www.tiktok.com/@{usuario}/video/{e['id']}", "de": usuario, "tipo": "video",
                    "fecha": datetime.fromtimestamp(e["timestamp"], timezone.utc).isoformat(), "texto": (e.get("description") or e.get("title") or "")[:2200],
                    "likes": e.get("like_count"), "coment": e.get("comment_count"), "vistas": e.get("view_count"), "compartidos": e.get("repost_count"), "guardados": e.get("save_count"), "dur": e.get("duration"),
                    "media": [{"t": "video", "src": None, "src_mini": minis[0] if minis else None}]})
    return nombre or usuario, out


def tiktok_seguidores(usuario):
    try:
        m = re.search(r'"followerCount":(\d+)', red.texto(f"https://www.tiktok.com/@{usuario}", intentos=1))
    except Exception:
        return None
    return int(m[1]) if m else None


NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "m": "http://search.yahoo.com/mrss/"}


def youtube(canal, usuario):
    r = ET.fromstring(red.texto("https://www.youtube.com/feeds/videos.xml?channel_id=" + canal, headers={"Accept-Encoding": "identity"}))
    out = []
    for e in r.findall("a:entry", NS):
        v = e.findtext("yt:videoId", namespaces=NS)
        st = e.find(".//m:statistics", NS)
        out.append({"id": "yt_" + v, "red": "youtube", "url": "https://www.youtube.com/watch?v=" + v, "de": usuario, "tipo": "video",
                    "fecha": e.findtext("a:published", namespaces=NS),
                    "texto": ((e.findtext("a:title", namespaces=NS) or "") + "\n" + (e.findtext(".//m:description", namespaces=NS) or ""))[:900],
                    "vistas": int(st.get("views", 0)) if st is not None else None,
                    "media": [{"t": "video", "mini_web": f"https://i.ytimg.com/vi/{v}/hqdefault.jpg"}]})
    return out


TEMAS = [
    ("polemica", r"polemic|controvers|escandal|scandal|renunci|resign|withdr|destitu|dethron|denunci|acus|accus|backlash|fraude|rigged|demanda|lawsuit|boicot|boycott|disculp|apolog"),
    ("looks", r"vestido|gown|traje|costume|outfit|atuendo|desfile|pasarela|swimsuit|disenador|designer|maquillaje|makeup|alfombra|red carpet"),
    ("resultados", r"\bgana\b|\bgano\b|winner|\bwins\b|crowned|corona(da|cion)|finalist|semifinal|runner.up|virreina|hot picks?|favorit|predic"),
]


def temas(t):
    t = norm(t)
    return [k for k, rx in TEMAS if re.search(rx, t)]


def noticias(consulta, idioma):
    loc = {"es": "hl=es-419&gl=CL&ceid=CL:es-419", "en": "hl=en-US&gl=US&ceid=US:en"}[idioma]
    r = ET.fromstring(red.texto(f"https://news.google.com/rss/search?q={urllib.parse.quote(consulta + ' when:14d')}&{loc}", intentos=2))
    out = []
    for i in r.iter("item"):
        link, titulo, medio = (i.findtext("link") or "").strip(), html.unescape(i.findtext("title") or "").strip(), i.findtext("source") or ""
        if medio and titulo.endswith(" - " + medio):
            titulo = titulo[:-len(medio) - 3]
        try:
            f = parsedate_to_datetime(i.findtext("pubDate")).astimezone(timezone.utc).isoformat()
        except (TypeError, ValueError):
            continue
        # el mismo titular sale en varias consultas con enlaces distintos
        out.append({"id": hashlib.sha1((norm(titulo) + medio).encode()).hexdigest()[:12], "titulo": titulo, "url": link, "medio": medio, "fecha": f,
                    "idioma": idioma, "temas": temas(titulo)})
    return out
