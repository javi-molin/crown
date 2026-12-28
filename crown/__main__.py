"""python -m crown vuelta [--sin-publicar] | bucle <minutos> | revisar"""
import sys
import time
from datetime import datetime, timezone

from . import agenda, almacen, github, historias, instagram, mio, otras, red, wiki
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
        sig = c.perfil("missuniverse", 12, d["media"]["paging"]["cursors"]["after"])["media"]["data"]
        atras = sig[0]["timestamp"] <= d["media"]["data"][-1]["timestamp"] and not {m["permalink"] for m in sig} & {m["permalink"] for m in d["media"]["data"]}
        return f"retrocede {'bien' if atras else 'MAL'} ({len(sig)} más) · {len(ps)} publicaciones · {sum(bool(m['src']) for m in v)} de {len(v)} videos descargables · cupo {c.uso}%"
    def oficiales():
        c, mal = instagram.Cliente(15, 95), []
        for k in almacen.config("concursos.json")["concursos"]:
            try:
                c.perfil(k["ig"])
            except instagram.NoVisible:
                mal.append(f"{k['nombre']} @{k['ig']}")
        return "todas existen" if not mal else "NO existen: " + ", ".join(mal)
    def afiche():
        d = agenda.leer_afiche(red.pedir("https://i.ytimg.com/vi/yKsiFDRmmdk/maxresdefault.jpg")[0])
        return "no hay lector de imágenes aquí" if d is None else f"fechas leídas: {d} (esperado 2027-01-04)"
    def propia():
        u, c = almacen.config("perfil.json")["usuario"], instagram.Cliente(1, 95)
        return f"Instagram {c.perfil(u)['followers_count']} seguidores · TikTok {mio.tiktok(u)[0]['seg']} seguidores · respaldo {mio.embed(u)[0]['seg']} · estadísticas privadas: {'sí' if mio.llave(c, u) else 'no'}"
    pruebas = {"Mi perfil": propia, "Wikipedia": lambda: f"{len(wiki.candidatas(wiki.bajar('Miss Universe 2026')))} candidatas",
               "Instagram": ig, "Cuentas oficiales": oficiales, "TikTok": lambda: f"{len(otras.tiktok('missuniverse', 3)[1])} videos",
               "YouTube": lambda: f"{len(otras.youtube('UCTdxW3Si8aduSuZbzyR2jlw', 'mu'))} videos", "Historias": lambda: f"{len(historias.leer('missuniverse'))} historias" if historias.clave() else "apagadas (no hay HIKER_KEY)", "Afiches": afiche, "Noticias": lambda: f"{len(otras.noticias('Miss Universe', 'es'))} titulares"}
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
