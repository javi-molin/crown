"""HTTP: un solo lugar con identificación, ritmo por sitio y reintentos."""
import gzip
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

# Wikimedia bloquea a los robots que se disfrazan de navegador; hay que identificarse como robot.
UA_ROBOT = "PageantResearchBot/2.0 (python-urllib)"
UA_WEB = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
PAUSA = {"wikipedia.org": 1.0, "wikidata.org": 1.0, "wikimedia.org": 1.0, "news.google.com": 2.5, "tiktok.com": 2.0, "youtube.com": 0.6,
         "missworld.com": 0.4, "misssupranational.com": 0.4}

_ultimo, _candado = {}, threading.Lock()


class ErrorHTTP(Exception):
    def __init__(self, codigo, cuerpo="", headers=None):
        super().__init__(f"HTTP {codigo} {limpiar(cuerpo)[:200]}")
        self.codigo, self.cuerpo, self.headers = codigo, cuerpo, headers or {}


def limpiar(txt):
    """Nunca dejar un token en un mensaje de error: los datos son públicos."""
    txt = str(txt)
    for k in ("HIKER_KEY", "IG_TOKEN", "AVISOS"):
        if len(os.environ.get(k) or "") > 5:
            txt = txt.replace(os.environ[k], "***")
    return re.sub(r"(access_token=|EAA)[\w%.-]+", r"\1***", txt)


def _turno(host):
    pausa = next((p for h, p in PAUSA.items() if host.endswith(h)), 0)
    if not pausa:
        return
    with _candado:
        ahora = time.monotonic()
        listo = max(ahora, _ultimo.get(host, 0) + pausa)
        _ultimo[host] = listo
    time.sleep(max(0, listo - ahora))


def pedir(url, timeout=25, intentos=4, headers=None, data=None, metodo=None):
    """Devuelve (bytes, headers). Reintenta solo lo pasajero (429, 5xx, cortes) y respeta Retry-After."""
    host = urllib.parse.urlsplit(url).netloc
    wiki = host.endswith(("wikipedia.org", "wikidata.org", "wikimedia.org"))
    h = {"User-Agent": UA_ROBOT if wiki else UA_WEB, "Accept-Encoding": "gzip", "Accept-Language": "en,es;q=0.8", **(headers or {})}
    for i in range(intentos):
        _turno(host)
        espera = 2 ** (i + 1)
        try:
            req = urllib.request.Request(url, headers=h, data=data, method=metodo)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                b = r.read()
                return (gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b), r.headers
        except urllib.error.HTTPError as e:
            cuerpo = e.read()
            if cuerpo[:2] == b"\x1f\x8b":
                cuerpo = gzip.decompress(cuerpo)
            err = ErrorHTTP(e.code, cuerpo.decode("utf-8", "replace")[:1500], e.headers)
            if e.code != 429 and e.code < 500:
                raise err from None
            ra = e.headers.get("Retry-After") or ""
            if ra.isdigit():
                espera = max(espera, int(ra))
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            err = ErrorHTTP(0, repr(e))
        if i == intentos - 1 or espera > 60:
            raise err
        time.sleep(espera)


def texto(url, **kw):
    return pedir(url, **kw)[0].decode("utf-8", "replace")


def obj(url, **kw):
    return json.loads(texto(url, **kw))
