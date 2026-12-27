"""python -m crown vuelta [--sin-publicar] | bucle <minutos> | revisar"""
import sys
import time
from datetime import datetime, timezone

from . import almacen, github, instagram, otras, red, wiki
from .ciclo import Robot


def vuelta(publicar):
    if publicar:
        github.traer_datos()
    Robot(publicar).vuelta()


def bucle(minutos):
    """Vueltas seguidas hasta agotar el tiempo. Una vuelta que falla no corta el bucle."""
    fin, cada = time.monotonic() + minutos * 60, almacen.config("ajustes.json")["minutos_entre_vueltas"] * 60
    github.traer_datos()
    while time.monotonic() < fin:
        t = time.monotonic()
        print(f"\n== {datetime.now(timezone.utc):%H:%M}Z", flush=True)
        try:
            Robot(True).vuelta()
        except Exception as e:
            print("vuelta fallida:", red.limpiar(repr(e)), flush=True)
        time.sleep(max(15, cada - (time.monotonic() - t)))


def revisar():
    """Prueba cada fuente con un pedido mínimo, sin escribir nada."""
    def ig():
        c = instagram.Cliente(2)
        d = c.perfil("missuniverse", 12)
        ps = [p for p in (instagram.a_post(m, "missuniverse") for m in d["media"]["data"]) if p]
        v = [m for p in ps for m in p["media"] if m["t"] == "video"]
        return f"{len(ps)} publicaciones · {sum(bool(m['src']) for m in v)} de {len(v)} videos descargables · cupo {c.uso}%"
    pruebas = {"Wikipedia": lambda: f"{len(wiki.candidatas(wiki.bajar('Miss Universe 2026')))} candidatas",
               "Instagram": ig, "TikTok": lambda: f"{len(otras.tiktok('missuniverse', 3)[1])} videos",
               "YouTube": lambda: f"{len(otras.youtube('UCTdxW3Si8aduSuZbzyR2jlw', 'mu'))} videos", "Noticias": lambda: f"{len(otras.noticias('Miss Universe', 'es'))} titulares"}
    for n, f in pruebas.items():
        try:
            print(f"ok   {n}: {f()}")
        except Exception as e:
            print(f"MAL  {n}: {red.limpiar(repr(e))[:300]}")


if __name__ == "__main__":
    a = sys.argv[1:] or ["revisar"]
    if a[0] == "vuelta":
        vuelta("--sin-publicar" not in a)
    elif a[0] == "bucle":
        bucle(int(a[1]))
    elif a[0] == "revisar":
        revisar()
    else:
        sys.exit(__doc__)
