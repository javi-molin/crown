"""Qué hay por procesar. No usa nada pesado: también lo consulta el robot principal en cada vuelta.

Dos clases de video oficial:
  pieza         el concurso publicó un video de una sola candidata en una prueba. El título dice quién es; la imagen lo confirma.
  transmisión   el programa completo, con todas. Hay que descubrir quién sale en cada momento."""
import json
import re

from .. import agenda, almacen, github, looks, red
from ..texto import norm

BASE = f"https://raw.githubusercontent.com/{github.REPO}/media/"
EN_VIVO = re.compile(r"\blive\b|en vivo|full show|full performance|transmision|broadcast|livestream")
NO_ES = re.compile(r"introduction video|self.introduction|video de presentacion|trailer|teaser|highlight|recap|coronation of|crowning of|rehears|behind the scenes|vote|voting|livestream sale")


def _pruebas(rb, e):
    ps = [p for p in rb.posts.values() if p.get("ed") == e]
    return looks.armar(rb.eds[e], ps, agenda.anunciadas(rb.eds[e], ps))


def cola(rb, hechas=()):
    """[{id, ed, cand, prueba, nombre, dia, fecha, url, v}] de lo más nuevo a lo más viejo, sin lo ya hecho."""
    out = []
    for e in rb.vigentes():
        lk = _pruebas(rb, e)
        if not lk:
            continue
        nombres = {x["id"]: x["nombre"] for x in lk["pruebas"]}
        for p, d, ev in lk["items"]:
            v = next((m.get("v") for m in p["media"] if m["t"] == "video"), None)
            if p["id"] in hechas or p["rol"] != "oficial" or len(p["quien"]) != 1 or not ev or p["tipo"] == "historia" or not any(m["t"] == "video" for m in p["media"]):
                continue
            if NO_ES.search(norm(p["texto"])) or not (p["red"] == "tiktok" or v) or (p.get("dur") or 99) < 8:
                continue
            out.append({"id": p["id"], "ed": e, "cand": p["quien"][0], "prueba": ev[0], "nombre": nombres[ev[0]], "dia": d, "fecha": p["fecha"], "url": p["url"], "v": v})
    return sorted(out, key=lambda x: (x["dia"], x["fecha"]), reverse=True)


def transmisiones(rb):
    """[{id, ed, titulo, prueba, nombre, dia, fecha, url}] de los programas completos en los canales oficiales."""
    out = []
    for e in rb.vigentes():
        lk = _pruebas(rb, e)
        if not lk:
            continue
        nombres = {x["id"]: x["nombre"] for x in lk["pruebas"]}
        for p, d, ev in lk["items"]:
            t = p["texto"].split("\n")[0]
            if p["red"] == "youtube" and p["rol"] == "oficial" and not p["quien"] and EN_VIVO.search(norm(t)) and not NO_ES.search(norm(t)):
                propio = [x["id"] for x in looks.pruebas(rb.eds[e]) if x["rx"].search(norm(t))]
                k = (propio or ev or ["programa"])[0]
                out.append({"id": p["id"], "ed": e, "titulo": t.title() if t.isupper() else t, "prueba": k, "nombre": nombres.get(k, "Programa completo"), "dia": d, "fecha": p["fecha"], "url": p["url"]})
    return sorted(out, key=lambda x: x["fecha"], reverse=True)


def estado(fresco=0):
    try:
        return json.loads(red.pedir(f"{BASE}tomas/estado.json?t={fresco}", timeout=20, intentos=2)[0])
    except red.ErrorHTTP as x:
        if x.codigo == 404:
            return {}
        raise


def etapa(rb):
    """En cada vuelta del robot: publica qué falta por recortar y, si el taller está desocupado, lo pone a trabajar."""
    est = estado(int(rb.ahora.timestamp()))
    faltan = cola(rb, est.get("hechas", {}))
    almacen.guardar("tomas.json", {"cola": [{k: x[k] for k in ("id", "ed", "cand", "prueba", "nombre", "url")} for x in faltan[:200]], "transmisiones": transmisiones(rb), "eds": est.get("eds", {})})
    if not rb.publicar or not faltan:
        return
    corre = any(github.api(f"actions/workflows/tomas.yml/runs?status={s}&per_page=1")["total_count"] for s in ("in_progress", "queued"))
    if not corre:
        github.api("actions/workflows/tomas.yml/dispatches", "POST", {"ref": "main"})
    rb.nota("Tomas de candidatas", True, len(faltan), f"{len(est.get('hechas', {}))} videos oficiales ya recortados · " + ("el taller está trabajando" if corre else "se avisó al taller"))
