"""Guarda copias propias de fotos y videos antes de que caduquen los enlaces de Instagram.

Nombres pensados para encontrarlos sin el panel: <edición>/<país>/<fecha>_<código>_<n>.jpg
y <edición>_<país>_<candidata>_<fecha>_<código>_<n>.mp4"""
import io
import os
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import github, red
from .texto import slug


def _foto(url, ruta, carpeta, alta=True):
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(red.pedir(url, timeout=30, intentos=2)[0])))
    if im.has_transparency_data:  # retratos recortados: sobre gris claro, no sobre negro
        im = im.convert("RGBA")
        im = Image.alpha_composite(Image.new("RGBA", im.size, "#e4e6ea"), im)
    im = im.convert("RGB")
    out = {}
    for pre, ext, ancho, como in (("f", "jpg", 1440, {"format": "JPEG", "quality": 84, "optimize": True, "progressive": True}), ("m", "webp", 640, {"format": "WEBP", "quality": 74, "method": 5})):
        if pre == "f" and not alta:
            continue
        c = im.copy()
        c.thumbnail((ancho, ancho * 2))
        r = f"{pre}/{ruta}.{ext}"
        local = os.path.join(carpeta, r)
        os.makedirs(os.path.dirname(local), exist_ok=True)
        c.save(local, **como)
        out[pre] = (r, local)
    return out


def fotos(pedidos, tope=400, publicar=github.publicar_fotos):
    """pedidos: [(url, ruta sin extensión, destino)]. Escribe en destino 'f' y 'm' solo cuando ya están publicadas.
    De la portada de un video basta la miniatura: 'f' apunta a ella."""
    unicos = list({r: (u, r, x.get("t") != "video") for u, r, x in pedidos}.values())[:tope]
    listos, errores = {}, 0
    with tempfile.TemporaryDirectory() as d:
        with ThreadPoolExecutor(8) as ex:
            fut = {ex.submit(_foto, u, r, d, a): r for u, r, a in unicos}
            for f in as_completed(fut):
                try:
                    listos[fut[f]] = f.result()
                except Exception:
                    errores += 1
        if listos:
            publicar({k: v for x in listos.values() for k, v in x.values()})
    for _, r, destino in pedidos:
        if r in listos:
            x = listos[r]
            destino["f"], destino["m"] = x.get("f", x["m"])[0], x["m"][0]
    return len(listos), errores


def ruta_post(p, quien, n):
    ed, _, pais = (quien or f"{p.get('ed') or 'general'}/_oficial").partition("/")
    return f"{ed}/{pais}/{p['fecha'][:10]}_{p['id'].split('_', 1)[1]}_{n + 1}"


def nombre_video(p, cand, n):
    ini = f"{cand['edicion']}_{cand['slug']}_{slug(cand['nombre'])}" if cand else f"{p.get('ed') or 'general'}_{slug(p['de'])}"
    return f"{ini}_{p['fecha'][:10]}_{p['id'].split('_', 1)[1]}_{n + 1}.mp4"


def videos(pedidos, est, tope=40, mb=200, segundos=240, subir=github.subir_video):
    """pedidos: [(url, mes, nombre, destino)], en orden de prioridad."""
    t0, ok, err = time.monotonic(), 0, 0

    def bajar(x):
        return x, red.pedir(x[0], timeout=90, intentos=2)[0]
    lote = pedidos[:tope]
    for i in range(0, len(lote), 4):  # de a 4 para no llenar la memoria
        if time.monotonic() - t0 > segundos:
            break
        with ThreadPoolExecutor(4) as ex:
            fut = [ex.submit(bajar, x) for x in lote[i:i + 4]]
        for f in fut:
            try:
                (_, mes, nombre, destino), b = f.result()
                if len(b) > mb * 1024 * 1024 or b[4:8] != b"ftyp":
                    destino["omitido"] = "muy pesado" if len(b) > 1000 else "sin archivo"
                    continue
                destino["v"] = subir(est, mes, nombre, b)
                destino["mb"] = round(len(b) / 1048576, 1)
                ok += 1
            except Exception:
                err += 1
    return ok, err
