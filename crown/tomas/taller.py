"""El taller: recorta la cola de piezas oficiales y las transmisiones que se le indiquen, y publica el índice que lee el panel.

En la rama `media`:   tomas/estado.json   memoria del taller (qué hizo, qué falló, dónde guardó)
                      tomas/<edición>.json lo que muestra el panel
                      m/tomas/…            miniaturas
En Releases:          videos-tomas-<edición>  los .mp4

  python -m crown.tomas piezas [--max n]                                      la cola, en GitHub
  python -m crown.tomas pedidos                                               lo que se pidió desde el panel (issues)
  python -m crown.tomas archivo <video o enlace> <edición> [prueba] --en <carpeta>   sin publicar nada: deja los recortes en tu computador"""
import argparse
import json
import multiprocessing
import os
import re
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone

from .. import github, looks, red
from ..texto import slug
from . import fuentes

PROCESOS = os.cpu_count() or 2
FPS_PIEZA, FPS_TRANS, TRAMO = 4, 2, 420
INTENTOS = 3
_ojo = None


def fijar(turno):
    """Un núcleo para cada proceso. Sin esto, cada lector de texto abre un hilo por núcleo y entre todos se estorban: tardaban diez veces más."""
    with turno.get_lock():
        n = turno.value
        turno.value += 1
    if hasattr(os, "sched_setaffinity"):
        libres = sorted(os.sched_getaffinity(0))
        os.sched_setaffinity(0, {libres[n % len(libres)]})


def equipo():
    return ProcessPoolExecutor(PROCESOS, initializer=fijar, initargs=(multiprocessing.Value("i", 0),))


def ojo():
    global _ojo
    if _ojo is None:
        from . import ver
        _ojo = ver.Ojo()
    return _ojo


# ------------------------------------------------------------------ bajar
class NoBaja(RuntimeError):
    pass


def bajar(url, carpeta, nombre="fuente"):
    """Un archivo local, un enlace directo o cualquier página que yt-dlp sepa leer. Sin trucos: si el sitio pide iniciar sesión, se avisa."""
    if os.path.exists(url):
        return url
    if not re.match(r"https?://", url):
        raise NoBaja("no es un archivo ni un enlace")
    import yt_dlp
    mudo = type("Mudo", (), {k: staticmethod(lambda *_: None) for k in ("debug", "info", "warning", "error")})()
    o = {"quiet": True, "no_warnings": True, "noprogress": True, "logger": mudo, "outtmpl": os.path.join(carpeta, nombre + ".%(ext)s"), "socket_timeout": 30, "retries": 3, "noplaylist": True,
         "format": "bv*+ba/b", "format_sort": ["res:1080", "fps:30", "vcodec:h264", "br"], "merge_output_format": "mp4"}
    if "tiktok.com" in url:
        o["format"] = "b[format_note!*=watermarked]/b"   # la versión limpia, sin marca de agua
    try:
        with yt_dlp.YoutubeDL(o) as y:
            y.extract_info(url, download=True)
    except yt_dlp.utils.DownloadError as e:
        raise NoBaja("YouTube pide iniciar sesión" if re.search(r"not a bot|sign in", str(e), re.I) else red.limpiar(str(e))[:160]) from None
    fs = [os.path.join(carpeta, f) for f in os.listdir(carpeta) if f.startswith(nombre + ".") and not f.endswith((".part", ".ytdl"))]
    if not fs:
        raise NoBaja("no llegó ningún video")
    return max(fs, key=os.path.getsize)


# ------------------------------------------------------------------ recortar
def recortar(ruta, m, planos, suyas, fps, carpeta, base, por_tipo=1):
    """Elige, comprueba, exporta y numera. Si en una toma aparece otra persona o un corte de cámara escondido, se descarta y se busca otra."""
    from . import corte, quien, ver
    listas, vetos, ref = [], [], quien.misma(suyas) if suyas else None

    def es_ella(v):
        """Última comprobación, sobre los cuadros que se van a publicar: que al centro esté ella de principio a fin."""
        lin = [(t, c) for t, c, _, _ in corte.linea(suyas, m) if v["a"] - .6 <= t <= v["b"] + .6]
        s = []
        for f in (.08, .35, .65, .92):
            t = v["a"] + f * (v["b"] - v["a"])
            im, (_, c) = ver.cuadro(ruta, m, t), min(lin, key=lambda x: abs(x[0] - t))
            s.append(quien.comprobar(ojo(), im, *c[1:3], c[4], ref) if im is not None else None)
        s = [x for x in s if x is not None]
        return len(s) >= 2 and sum(s) / len(s) >= quien.PARECE and sum(x < .15 for x in s) == 0
    for _ in range(3):
        faltan = [v for v in corte.ventanas(planos, suyas, m, fps, [*vetos, *((t["a"], t["b"]) for t in listas)], por_tipo) if sum(t["tipo"] == v["tipo"] for t in listas) < por_tipo]
        if not faltan:
            break
        for v in faltan:
            n = sum(t["tipo"] == v["tipo"] for t in listas) + 1
            if n > por_tipo:
                continue
            f = os.path.join(carpeta, f"{base}_{v['tipo']}{n if n > 1 else ''}.mp4")
            if es_ella(v) and corte.exportar(ruta, m, planos, suyas, v, f, f[:-3] + "jpg"):
                listas.append({**v, "ruta": f, "mini": f[:-3] + "jpg", "dur": round(v["b"] - v["a"], 1)})
            else:
                vetos.append((v["a"], v["b"]))
    orden = list(corte.TIPOS)
    listas.sort(key=lambda t: (orden.index(t["tipo"]), -t["nota"]))
    junto = None
    if len(listas) > 1:
        f = os.path.join(carpeta, base + "_todo.mp4")
        junto = {"ruta": f, "dur": corte.montaje([next(t for t in listas if t["tipo"] == k) for k in orden if any(t["tipo"] == k for t in listas)], f)}
    return listas, junto


def leer_textos(o, paises, pistas, tope=3):
    """Lo que dicen la banda y la pantalla en los mejores momentos: ([ids en la banda], [ids en la pantalla])."""
    import cv2
    banda, pantalla = [], []
    for q in pistas[:tope]:
        torso, cuadro = q["vista"]
        if torso is not None:
            banda += paises.leer(o.banda(cv2.imdecode(torso, cv2.IMREAD_COLOR)))
        pantalla += paises.leer(o.texto(cv2.imdecode(cuadro, cv2.IMREAD_COLOR)))
    return banda, pantalla


def confirmar(cand, propia, otra, banda, pantalla):
    """¿Es quien dice el título? → (certeza, motivo, sugerida). Con certeza None queda por revisar."""
    from .quien import IGUAL, PARECE, VENTAJA
    texto = "banda" if cand in banda else "pantalla" if cand in pantalla else None
    distinta = next((x for x in banda if x != cand and banda.count(x) > 1 and cand not in banda), None)
    if distinta and propia < IGUAL:
        return None, "La banda dice otro país", distinta
    if otra[1] >= IGUAL and otra[1] - propia >= VENTAJA and not texto:
        return None, "La cara se parece más a otra candidata", otra[0]
    if texto and propia >= PARECE:
        return .99, f"Título, {texto} y cara", None
    if propia >= IGUAL:
        return .97, "Título y cara", None
    if texto:
        return .95, f"Título y {texto}", None
    if propia >= PARECE:
        return .85, "Título y parecido con su foto", None
    return None, "Solo lo dice el título", cand


def _pieza(x, cand, cands, gals, carpeta):
    from . import quien, ver
    o, base = ojo(), nombre(x, cand)
    ruta = bajar(github.BASE_VIDEO + x["v"] if x["v"] else x["url"], carpeta, x["id"])
    m = ver.medidas(ruta)
    planos = ver.mirar(o, ruta, m, FPS_PIEZA, 1280)
    suyas, propia = quien.protagonista(planos, gals.get(cand["id"]))
    if not suyas:
        return {"tomas": [], "motivo": "No se distingue ninguna cara"}
    pistas = sorted((q for _, q in suyas), key=lambda q: -len(q["puntos"]) * q["puntos"][len(q["puntos"]) // 2][4])
    otra = max(((i, quien.parecido(pistas[0]["huella"], g)) for i, g in gals.items() if i != cand["id"] and g is not None), key=lambda z: z[1], default=(None, 0))
    banda, pantalla = leer_textos(o, quien.Paises(cands), pistas)
    certeza, motivo, sugerida = confirmar(cand["id"], propia, otra, banda, pantalla)
    tomas, junto = recortar(ruta, m, planos, suyas, FPS_PIEZA, carpeta, base)
    return {"certeza": certeza, "motivo": motivo, "sugerida": sugerida, "tomas": tomas, "todo": junto}


def nombre(x, c):
    return f"{x['ed']}_{c['slug']}_{slug(c['nombre'])}_{x['prueba']}_{x['id'].split('_', 1)[-1][-10:]}"


def _galeria(c, posts):
    from . import quien
    return c["id"], quien.galeria(ojo(), c, posts, github.BASE_FOTO)


def galerias(ex, rb, ed):
    ps = sorted((p for p in rb.posts.values() if p.get("rol") == "candidata" and p.get("ed") == ed), key=lambda p: p["fecha"], reverse=True)
    de = {}
    for p in ps:
        if len(p["quien"]) == 1 and len(de.setdefault(p["quien"][0], [])) < 12:
            de[p["quien"][0]].append(p)
    return dict(ex.map(_galeria, rb.cands[ed], [de.get(c["id"], []) for c in rb.cands[ed]]))


# ------------------------------------------------------------------ transmisión completa
def _tramo(ruta, m, ini, dur, alto):
    """Un tramo de la transmisión: planos con sus caras, y lo que se lee en la banda y la pantalla de cada una."""
    from . import ver
    planos = ver.mirar(ojo(), ruta, m, FPS_TRANS, alto, ini, dur)
    for p in planos:
        p["pistas"] = [q for q in p["pistas"] if len(q["puntos"]) >= 1.5 * FPS_TRANS and max(c[4] for c in q["puntos"]) >= .033 * m["h"]]   # en un plano abierto la cara mide un 3,5 % del alto
        for q in p["pistas"]:
            q["ini"], q["fin"], q["peso"] = q["puntos"][0][0], q["puntos"][-1][0], sum(c[4] * (.3 + c[5]) for c in q["puntos"])
    return planos


def _leer(cands, vistas):
    from . import quien
    P, out = quien.Paises(cands), []
    for v in vistas:
        b, s = leer_textos(ojo(), P, [{"vista": v}])
        out.append((b[0] if b else None, s[0] if s else None))
    return out


def transmision(ex, ruta, x, cands, gals, carpeta, decir=print):
    """Recorre el programa completo y devuelve [{cand, certeza, motivo, tomas, todo}] más lo dudoso con cand None."""
    from . import quien, ver
    m = ver.medidas(ruta)
    tramos = [(i * TRAMO, min(TRAMO, m["dur"] - i * TRAMO)) for i in range(int(m["dur"] // TRAMO) + 1) if m["dur"] - i * TRAMO > 1]
    planos = [p for ps in ex.map(_tramo, *zip(*[(ruta, m, a, d, 720 if m["w"] > m["h"] else 1280) for a, d in tramos])) for p in ps]
    pistas = sorted((q for p in planos for q in p["pistas"]), key=lambda q: q["t"])
    decir(f"{m['dur'] / 60:.0f} min · {len(planos)} planos · {len(pistas)} apariciones")
    leer = quien.por_leer(pistas)   # leer es lo más lento: basta con los mejores momentos de cada persona
    lotes = [leer[i:i + 6] for i in range(0, len(leer), 6)]
    lect = [(None, None)] * len(pistas)
    if lotes:
        for l, ys in zip(lotes, ex.map(_leer, *zip(*[(cands, [pistas[k]["vista"] for k in l]) for l in lotes]))):
            for k, y in zip(l, ys):
                lect[k] = y
    dictamen = quien.asignar(pistas, gals, lect)
    for q in pistas:
        del q["vista"]   # ya no hace falta, y pesa al repartir el trabajo
    de, dudas = {}, {}
    plano_de = {id(q): p for p in planos for q in p["pistas"]}
    for q, (i, c, por) in zip(pistas, dictamen):
        (de if i else dudas).setdefault(i or por, []).append((plano_de[id(q)], q, c, por))
    decir(f"{len(de)} candidatas reconocidas · {sum(len(v) for v in dudas.values())} apariciones sin dueña segura")
    por_id, trabajos = {c["id"]: c for c in cands}, []
    dudas = {k: v for k, v in ((k, [x for x in v if x[2] == 0 or x[2] >= .42]) for k, v in dudas.items() if k and k not in de) if v}
    for i, xs in [*de.items(), *dudas.items()]:
        segura = i in de and xs is de[i]
        base = nombre(x, por_id[i]) + ("" if segura else "_revisar")
        cerca = {id(p): p for p, *_ in xs}
        trabajos.append(((ruta, m, list(cerca.values()), [(p, q) for p, q, *_ in xs], FPS_TRANS, carpeta, base, 2 if segura else 1),
                         {"cand": i if segura else None, "sugerida": None if segura else i, "certeza": round(sorted(c for *_, c, _ in xs)[len(xs) // 2], 2) if segura else None,
                          "motivo": (max({p for *_, p in xs}, key=[p for *_, p in xs].count).capitalize() if segura else "Se parece, pero no lo suficiente")}))
    out = []
    fut = {ex.submit(recortar_plano, *a): d for a, d in trabajos}
    for f in as_completed(fut):
        tomas, junto = f.result()
        if tomas:
            out.append({**fut[f], "tomas": tomas, "todo": junto})
    return out


def recortar_plano(ruta, m, planos, suyas, *r):
    """Al viajar entre procesos se pierde la identidad de los objetos: se vuelve a enlazar cada cara con su plano."""
    enlace = {(p["ini"], q["t"], tuple(q["puntos"][0])): (p, q) for p in planos for q in p["pistas"]}
    return recortar(ruta, m, planos, [enlace[(p["ini"], q["t"], tuple(q["puntos"][0]))] for p, q in suyas], *r)


# ------------------------------------------------------------------ publicar
class Mesa:
    """Lo ya hecho y lo que se publica. Se sube por tandas para que el panel se llene mientras el taller trabaja."""
    def __init__(self, publicar=True):
        self.publicar = publicar
        self.est = (github.leer_media("tomas/estado.json") if publicar else None) or {}
        for k in ("hechas", "fallas", "releases", "eds"):
            self.est.setdefault(k, {})
        self.indices, self.minis, self.sucio = {}, {}, set()

    def indice(self, ed):
        if ed not in self.indices:
            self.indices[ed] = github.leer_media(f"tomas/{ed}.json") or {"ed": ed, "items": []}
        return self.indices[ed]

    def anotar(self, x, cand, r, origen="pieza"):
        def sube(ruta):
            with open(ruta, "rb") as f:
                b = f.read()
            return {"v": github.subir_video(self.est["releases"], f"tomas-{x['ed']}", os.path.basename(ruta), b), "mb": round(len(b) / 1e6, 1)}
        it = {k: x.get(k) for k in ("ed", "prueba", "nombre", "dia", "fecha", "url")}
        it |= {"id": x["id"] if origen == "pieza" else f"{x['id']}_{(r['cand'] or r['sugerida']).split('/')[1]}{'' if r['cand'] else '_duda'}", "origen": origen, "cand": cand if r["certeza"] else None, "sugerida": r.get("sugerida"),
               "certeza": r["certeza"], "motivo": r["motivo"], "tomas": []}
        for t in r["tomas"]:
            mini = f"m/tomas/{x['ed']}/{os.path.basename(t['mini'])}"
            self.minis[mini] = t["mini"]
            it["tomas"].append({"tipo": t["tipo"], "dur": t["dur"], "seg": round(t["a"], 1), "nota": round(t["nota"], 2), "m": mini, **sube(t["ruta"])})
        if r.get("todo"):
            it["todo"] = {"dur": r["todo"]["dur"], **sube(r["todo"]["ruta"])}
        i = self.indice(x["ed"])
        i["items"] = [y for y in i["items"] if y["id"] != it["id"]] + [it]
        self.sucio.add(x["ed"])
        return it

    def corregir(self, ed, item, cand):
        """Una corrección hecha desde el panel: cambia de dueña o se descarta."""
        i = self.indice(ed)
        for it in i["items"]:
            if it["id"] == item:
                it.update({"cand": cand, "sugerida": None, "certeza": 1, "motivo": "Corregida a mano"} if cand else {"descartada": True})
                self.sucio.add(ed)
                return True
        return False

    def subir(self):
        with tempfile.TemporaryDirectory() as d:
            archivos = dict(self.minis)
            for ed in self.sucio:
                i = self.indices[ed]
                i["act"] = datetime.now(timezone.utc).isoformat()
                i["items"].sort(key=lambda y: (y["dia"] or "", y["fecha"] or ""), reverse=True)
                self.est["eds"][ed] = len([y for y in i["items"] if y["cand"] and not y.get("descartada")])
                archivos[f"tomas/{ed}.json"] = os.path.join(d, ed + ".json")
                with open(archivos[f"tomas/{ed}.json"], "w", encoding="utf-8") as f:
                    json.dump(i, f, ensure_ascii=False, separators=(",", ":"))
            archivos["tomas/estado.json"] = os.path.join(d, "estado.json")
            with open(archivos["tomas/estado.json"], "w", encoding="utf-8") as f:
                json.dump(self.est, f, ensure_ascii=False, separators=(",", ":"))
            github.publicar_fotos(archivos)
        self.minis, self.sucio = {}, set()


# ------------------------------------------------------------------ mandos
def piezas(rb, mesa, ex, tope, fin):
    cola = [x for x in fuentes.cola(rb, mesa.est["hechas"])][:tope]
    print(f"{len(cola)} piezas en la cola", flush=True)
    gals, hechas, noBaja, ultima = {}, 0, 0, time.monotonic()
    with tempfile.TemporaryDirectory() as raiz:
        for ed in dict.fromkeys(x["ed"] for x in cola):
            gals = galerias(ex, rb, ed)
            xs = [x for x in cola if x["ed"] == ed]
            fut = {}
            for x in xs:
                d = os.path.join(raiz, x["id"])
                os.makedirs(d, exist_ok=True)
                fut[ex.submit(_pieza, x, rb.por_id[x["cand"]], rb.cands[ed], gals, d)] = (x, d)
            for f in as_completed(fut):
                x, d = fut[f]
                if f.cancelled():
                    continue
                try:
                    r = f.result()
                    if r["tomas"]:
                        mesa.anotar(x, x["cand"], r)
                    mesa.est["hechas"][x["id"]] = len(r["tomas"])
                    mesa.est["fallas"].pop(x["id"], None)
                    hechas += 1
                    print(f"ok   {x['cand']} · {x['nombre']} · {len(r['tomas'])} tomas · {r['motivo']}", flush=True)
                except Exception as e:
                    n = mesa.est["fallas"][x["id"]] = mesa.est["fallas"].get(x["id"], 0) + 1
                    noBaja += isinstance(e, NoBaja)
                    if n >= INTENTOS:
                        mesa.est["hechas"][x["id"]] = 0
                    print(f"MAL  {x['cand']} · {red.limpiar(str(e) or repr(e))[:200]}", flush=True)
                if time.monotonic() > fin or (noBaja >= 6 and not hechas):
                    for g in fut:
                        g.cancel()
                if mesa.publicar and time.monotonic() - ultima > 150:
                    mesa.subir()
                    ultima = time.monotonic()
                for a in os.listdir(d):   # lo ya subido no ocupa disco; las miniaturas esperan a la próxima tanda
                    if os.path.join(d, a) not in mesa.minis.values():
                        os.remove(os.path.join(d, a))
        if mesa.publicar and (hechas or mesa.est["fallas"]):
            mesa.subir()
    if noBaja >= 6 and not hechas:
        raise SystemExit("La red social no deja bajar los videos en este momento.")


PEDIDO = re.compile(r"toma ([\w-]+) (\S+) ([\w-]+/[\w-]+|-)")
TRANS = re.compile(r"transmision ([\w-]+) ([\w-]+)")


def pedidos(rb, mesa, ex):
    """Issues abiertas por la dueña del repo desde el panel: correcciones y transmisiones por recortar."""
    for i in github.api("issues?state=open&per_page=100") or []:
        t = i["title"].strip()
        if i.get("pull_request") or i.get("author_association") != "OWNER" or not t.startswith(("toma ", "transmision ")):
            continue
        m = PEDIDO.fullmatch(t)
        if m and m[1] in rb.eds and (m[3] == "-" or m[3] in rb.por_id):
            mesa.corregir(m[1], m[2], None if m[3] == "-" else m[3])
            mesa.subir()
            github.cerrar_issue(i["number"])
            continue
        m, u = TRANS.fullmatch(t), re.search(r"https?://\S+", i.get("body") or "")
        if not (m and u and m[1] in rb.cands):
            continue
        try:
            with tempfile.TemporaryDirectory() as d:
                una_transmision(rb, mesa, ex, u[0].rstrip(").,>"), m[1], m[2], d, f"tr{i['number']}")
            texto = f"Listo: {len([y for y in mesa.indice(m[1])['items'] if y['id'].startswith('tr%d_' % i['number'])])} entradas en la pestaña Tomas del panel."
        except NoBaja as e:
            texto = f"No pude bajar ese video: {e}. Prueba con un enlace de Google Drive abierto a «cualquier persona con el enlace»."
        github.api(f"issues/{i['number']}/comments", "POST", {"body": texto})
        github.cerrar_issue(i["number"])


def una_transmision(rb, mesa, ex, url, ed, prueba, carpeta, ident="tr"):
    ps = {x["id"]: x for x in looks.pruebas(rb.eds[ed])}
    ruta = bajar(url, carpeta, "transmision")
    ahora = datetime.now(timezone.utc).isoformat()
    oficial = next((t for t in fuentes.transmisiones(rb) if t["ed"] == ed and t["prueba"] == prueba), {})
    x = {"id": ident, "ed": ed, "prueba": prueba if prueba in ps else "programa", "nombre": ps[prueba]["nombre"] if prueba in ps else "Programa completo",
         "dia": oficial.get("dia") or looks.dia_local(ahora, looks.zona(rb.eds[ed])).isoformat(), "fecha": oficial.get("fecha") or ahora, "url": oficial.get("url")}
    gals = galerias(ex, rb, ed)
    rs = transmision(ex, ruta, x, rb.cands[ed], gals, carpeta)
    if mesa.publicar:
        for r in rs:
            mesa.anotar(x, r["cand"], r, "transmision")
        mesa.subir()
    return rs


def robot(datos=True):
    from ..ciclo import Robot
    if datos:
        github.traer_datos()
    return Robot(False)


def main(a=None):
    p = argparse.ArgumentParser(prog="python -m crown.tomas")
    p.add_argument("orden", choices=("piezas", "pedidos", "todo", "archivo"))
    p.add_argument("resto", nargs="*")
    p.add_argument("--max", type=int, default=400)
    p.add_argument("--minutos", type=int, default=300)
    p.add_argument("--en", default="Tomas")
    a = p.parse_args(a)
    fin = time.monotonic() + a.minutos * 60
    from . import ver
    for n in ver.MODELOS:   # una sola vez, antes de repartir el trabajo
        ver.modelo(n)
    rb = robot()
    with equipo() as ex:
        if a.orden == "archivo":
            if len(a.resto) < 2 or a.resto[1] not in rb.cands:
                raise SystemExit("Uso: archivo <video o enlace> <edición> [prueba] --en <carpeta>. Ediciones: " + ", ".join(rb.vigentes()))
            os.makedirs(a.en, exist_ok=True)
            for r in sorted(una_transmision(rb, Mesa(False), ex, a.resto[0], a.resto[1], (a.resto + ["programa"])[2], a.en), key=lambda r: r["cand"] or "~"):
                print(f"{r['cand'] or 'POR REVISAR, ¿' + r['sugerida'] + '?'}: {len(r['tomas'])} tomas · {r['motivo']}")
            return
        mesa = Mesa()
        if a.orden in ("pedidos", "todo"):
            pedidos(rb, mesa, ex)
        if a.orden in ("piezas", "todo"):
            piezas(rb, mesa, ex, a.max, fin)
