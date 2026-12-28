"""Cuida el espacio. Las fotos en alta viven poco en la rama `media`; después pasan a un zip por candidata en Releases, que no pesa en el repositorio.

  recientes  foto en alta (f/) y miniatura (m/) en la rama `media`: se ven y se bajan de a una
  antiguas   miniatura en `media`; la foto en alta, dentro de fotos-AAAA-MM/fotos_<edición>_<país>_<nombre>_<desde>_a_<hasta>_….zip
  vencidas   al salir la publicación de la memoria del robot se quita la miniatura. El zip queda para siempre

El orden evita perder algo: se sube el zip, se comprueba su peso, se publica el dato nuevo y recién entonces la rama suelta la foto.
Git guarda todo lo que alguna vez tuvo, así que quitar archivos no libera nada: la rama se publica de nuevo sin historial."""
import io
import re
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from . import almacen, github
from .texto import slug

IDEAL, TOPE = 5, 10          # GB: lo que GitHub recomienda y lo que pide no pasar
POR_ZIP = 200                # fotos por zip, unos 65 MB: se baja sin drama en el teléfono
ESPERA = 6                   # días que se junta material antes de armar otro zip de la misma candidata
FECHA = re.compile(r"[fm]/.*/(\d{4}-\d\d-\d\d)_[^/]+$")


def dias_en_alta(rb):
    """Si la rama se acerca al límite, las fotos se guardan antes."""
    d = rb.aj["foto_alta_dias"]
    return d if (rb.est.get("espacio") or {}).get("media_gb", 0) <= IDEAL else max(5, d // 2)


def por_guardar(rb):
    """[(carpeta, [(fecha, media)])] listo para un zip, primero lo que más ocupa."""
    corte = rb.ahora - timedelta(days=dias_en_alta(rb))
    limite, urge = corte.isoformat(), (corte - timedelta(days=ESPERA)).isoformat()
    de = {}
    for p in rb.posts.values():
        if p["fecha"] >= limite:
            continue
        for m in p["media"]:
            if (m.get("f") or "").startswith("f/"):
                de.setdefault(m["f"].rsplit("/", 1)[0], []).append((p["fecha"], m))
    out = []
    for carpeta, xs in de.items():
        xs.sort(key=lambda x: x[0])
        if xs[0][0] < urge or len(xs) >= POR_ZIP:
            out += [(carpeta, xs[i:i + POR_ZIP]) for i in range(0, len(xs), POR_ZIP)]
    return sorted(out, key=lambda x: -len(x[1]))


def nombre(rb, carpeta, xs):
    _, ed, pais = carpeta.split("/")
    c = rb.por_id.get(f"{ed}/{pais}")
    quien = f"{c['slug']}_{slug(c['nombre'])}" if c else slug(pais.strip("_"))
    return f"fotos_{ed}_{quien}_{xs[0][0][:10]}_a_{xs[-1][0][:10]}_{rb.ahora:%y%m%d%H%M%S}.zip"


def empacar(fotos):
    """{ruta: bytes} → zip comprobado. Sin comprimir: un JPEG ya lo está."""
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_STORED) as z:
        for r, x in sorted(fotos.items()):
            z.writestr(r.rsplit("/", 1)[1], x)
    with zipfile.ZipFile(b) as z:
        if z.testzip() or len(z.namelist()) != len(fotos):
            raise RuntimeError("el zip no quedó bien armado")
    return b.getvalue()


def archivar(rb, segundos=200):
    """Pasa fotos antiguas a zips durante un rato de cada vuelta. Devuelve (guardadas, quedan)."""
    lotes, t0, ok, mal = por_guardar(rb), time.monotonic(), 0, []
    total = sum(len(xs) for _, xs in lotes)
    if not lotes:
        return 0, 0
    arbol = github.fotos_publicadas()

    def uno(i, carpeta, xs, fotos):
        xs = [(f, m) for f, m in xs if m["f"] in fotos]   # lo que la rama no tiene se deja como está
        if not xs:
            return 0
        z = github.subir_archivo(rb.est["releases"], f"fotos-{rb.ahora:%Y-%m}", nombre(rb, carpeta, xs).replace(".zip", f"-{i}.zip"), empacar({m["f"]: fotos[m["f"]] for _, m in xs}))
        for _, m in xs:
            m["z"] = z
            del m["f"]
        return len(xs)
    for i in range(0, len(lotes), 6):
        if time.monotonic() - t0 > segundos:
            break
        tanda = lotes[i:i + 6]
        fotos = github.leer_fotos({m["f"]: arbol[m["f"]] for _, xs in tanda for _, m in xs if m["f"] in arbol})
        with ThreadPoolExecutor(3) as ex:
            for f in [ex.submit(uno, i + n, c, xs, fotos) for n, (c, xs) in enumerate(tanda)]:
                try:
                    ok += f.result()
                except Exception as e:
                    mal.append(f"{type(e).__name__}: {e}")
        if len(mal) >= 6:   # GitHub pide pausa: sigue en la próxima vuelta
            break
    rb.nota("Fotos antiguas a zip", not mal or ok, ok, f"{total - ok} pendientes" + (f" · {mal[0]}" if mal else ""))
    return ok, total - ok


def sobran(rb, arbol):
    """Rutas de la rama que ya nadie usa: fotos en alta que están en un zip y publicaciones que vencieron."""
    en_zip, usadas = set(), set()
    for p in rb.posts.values():
        for m in p["media"]:
            usadas.update(x for x in (m.get("f"), m.get("m")) if x)
            if m.get("z") and m.get("m"):
                en_zip.add("f/" + m["m"][2:].rsplit(".", 1)[0] + ".jpg")
    corte = f"{rb.hoy - timedelta(days=rb.aj['guardar_publicaciones_dias'] + 7)}"
    vencidas = {r for r in arbol if (x := FECHA.match(r)) and x[1] < corte}
    return ((en_zip & set(arbol)) | vencidas) - usadas


def soltar(rb):
    """Después de publicar los datos: la rama se publica sin lo que sobra y sin historial."""
    if not rb.toca("soltar", 6):
        return 0
    arbol = github.fotos_publicadas()
    quitar = sobran(rb, arbol)
    if len(quitar) < 2000 and not (quitar and rb.toca("soltar", 24)):
        return 0
    if len(quitar) > len(arbol) * .75:
        raise RuntimeError(f"iban a salir {len(quitar)} de {len(arbol)} fotos: parece un error y no se tocó nada")
    github.reescribir_fotos(quitar)
    rb.hecha("soltar")
    return len(quitar)


def medir(rb):
    """Cuánto ocupa todo, una vez al día. Lo muestra el panel."""
    if rb.toca("medir", 20):
        fotos, n = github.peso_fotos()
        rb.est["espacio"] = {"media_gb": round(fotos / 1e9, 2), "fotos": n, "releases": github.peso_releases(), "ideal": IDEAL, "tope": TOPE, "cuando": rb.ahora.isoformat()}
        rb.hecha("medir")
    x = rb.est.get("espacio")
    if x:
        rb.nota("Espacio de fotos", x["media_gb"] < TOPE * .8, x["fotos"], f"{x['media_gb']} GB de {TOPE} GB")


def etapa(rb):
    if rb.publicar:
        archivar(rb)


def despues(rb):
    if rb.publicar:
        n = soltar(rb)
        if n:
            rb.est["hechas"].pop("medir", None)
        medir(rb)
        almacen.guardar("estado.json", rb.est)   # viaja con la próxima vuelta
