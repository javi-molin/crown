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
    def ver(v):
        x = json.loads(red.texto(f"https://graph.facebook.com/{v}/{cli.yo}?" + urllib.parse.urlencode({"fields": "business_discovery.username(missuniverse){media.limit(6){media_product_type,view_count,like_count}}", "access_token": cli.token}), intentos=1))
        return [(m["media_product_type"], m.get("view_count")) for m in x["business_discovery"]["media"]["data"]]
    for v in ("v21.0", "v22.0", "v23.0", "v24.0"):
        intento("vistas " + v, lambda: ver(v))
    intento("páginas con Instagram", lambda: [bool(p.get("instagram_business_account")) for p in _graph(cli, "me/accounts", fields="instagram_business_account{username}")["data"]])
    intento("alguna es la nuestra", lambda: any((p.get("instagram_business_account") or {}).get("username") == u for p in _graph(cli, "me/accounts", fields="instagram_business_account{username}")["data"]))

    def met():
        ms = _graph(cli, cli.yo + "/media", fields="id,media_product_type", limit=12)["data"]
        r = [m for m in ms if m["media_product_type"] == "REELS"][:1] or ms[:1]
        return [m["media_product_type"] for m in r], sorted(x["name"] for x in _graph(cli, r[0]["id"] + "/insights", metric="views,reach,saved,shares,ig_reels_avg_watch_time" if r[0]["media_product_type"] == "REELS" else "views,reach,saved,shares")["data"]) if r else "sin publicaciones"
    intento("medidas por video", met)
    intento("medidas de cuenta", lambda: sorted(x["name"] for x in _graph(cli, cli.yo + "/insights", metric="reach,views,profile_views,accounts_engaged", period="day", metric_type="total_value")["data"]))

    def emb():
        b = red.texto("https://www.instagram.com/ramirobarrio/embed/", intentos=1, headers={"User-Agent": "Mozilla/5.0 (compatible; CrownBot/2.0)"})
        d = json.loads(json.loads(re.search(r'"contextJSON":("(?:[^"\\]|\\.)*")', b)[1]))["context"]
        return d.get("followers_count"), [(x.get("shortcode_media") or x).get("video_view_count") for x in d.get("graphql_media") or []]
    intento("embed", emb)

    def tt():
        b = red.texto(f"https://www.tiktok.com/@{u}", intentos=1)
        i = b.find('"webapp.user-detail":') + len('"webapp.user-detail":')
        x = json.JSONDecoder().raw_decode(b[i:])[0]["userInfo"]
        return x["user"]["uniqueId"], x["stats"]
    intento("TikTok", tt)
