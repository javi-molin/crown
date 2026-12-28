"""Mi perfil: mide la cuenta propia en Instagram y TikTok en cada vuelta."""
import json
import re
import urllib.parse

from . import instagram, red


def _graph(cli, ruta, **q):
    return red.obj(f"{instagram.API}{ruta}?{urllib.parse.urlencode({**q, 'access_token': cli.token})}", intentos=1)


def probar(u="segunjavi"):
    cli = instagram.Cliente(10, 95)

    def intento(n, f):
        try:
            print("   ", n, "→", f(), flush=True)
        except red.ErrorHTTP as e:
            print("   ", n, "→ ERROR", red.limpiar(str(e.cuerpo))[:260], flush=True)
        except Exception as e:
            print("   ", n, "→ ERROR", red.limpiar(repr(e))[:260], flush=True)

    def bd(quien, campos):
        d = _graph(cli, cli.yo, fields=f"business_discovery.username({quien}){{{campos}}}")["business_discovery"]
        d.pop("id", None)
        return json.dumps(d, ensure_ascii=False)[:420]
    intento("cuenta por la API", lambda: bd(u, "username,name,biography,followers_count,follows_count,media_count"))
    intento("vistas ajenas", lambda: bd("missuniverse", "media.limit(3){media_type,media_product_type,view_count,like_count}"))
    intento("la llave es de esta cuenta", lambda: _graph(cli, cli.yo, fields="username").get("username") == u)
    intento("permisos", lambda: sorted(x["permission"] for x in _graph(cli, "me/permissions")["data"] if x["status"] == "granted"))
    intento("estadísticas propias", lambda: bool(_graph(cli, cli.yo + "/insights", metric="reach", period="day").get("data")))
    intento("embed", lambda: (lambda b: (len(b), re.findall(r'followers_count\\*":(\d+)', b)[:1]))(red.texto(f"https://www.instagram.com/{u}/embed/", intentos=1)))

    def tt():
        b = red.texto(f"https://www.tiktok.com/@{u}", intentos=1)
        i = b.find('"webapp.user-detail":') + len('"webapp.user-detail":')
        x = json.JSONDecoder().raw_decode(b[i:])[0]["userInfo"]
        return x["user"]["uniqueId"], x["stats"]
    intento("TikTok", tt)
