"""Pruebas sin internet: python -m unittest"""
import json
import os
import re
import subprocess
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from crown import agenda, almacen, archivo, avisos, calendario, chile, espacio, github, guiones, historias, instagram, looks, marketing, mio, oficial, panel, red, wiki, texto
from crown.ciclo import Robot
from crown.texto import categorias, pais, patron_nombre, patron_titulo, norm

AQUI = os.path.dirname(__file__)
AHORA = datetime(2026, 12, 27, 22, tzinfo=timezone.utc)
CONC = {c["id"]: c for c in almacen.config("concursos.json")["concursos"]}


def pagina(n):
    with open(f"{AQUI}/fixtures/{n}.wiki", encoding="utf-8") as f:
        return f.read()


class Etiquetas(unittest.TestCase):
    def test_usuario_junto_al_nombre(self):
        f = lambda n, t: instagram.etiquetada({"nombre": n}, t)
        self.assertEqual(f("Naira Castro", "Miss Cosmo Armenia 2026 - Naira Castro nairaa.castro\nMiss Cosmo UAE"), "nairaa.castro")
        self.assertEqual(f("Hannah Cross", "Hannah Cross @han.nahcross."), "han.nahcross")
        self.assertEqual(f("Alexis Johnson", "Alexis Johnson missalexistaylor"), "missalexistaylor")
        for n, t in (("María Berríos", "Maria Berrios experienced a day"), ("Matôma Condé", "Matoma Conde missguinee2026"), ("Milagros López", "Milagros Lopez Villalobos is ready"), ("Vashti Thompson", "Vashti Thompson\nMiss Earth Chile")):
            self.assertIsNone(f(n, t))


class Looks(unittest.TestCase):
    ED = {"id": "mi-2026", "concurso": "mi", "sede": "Tokyo, Japan", "final": "2026-11-25"}

    def post(self, texto, fecha, de="a", **k):
        return {"id": texto[:20] + de, "red": "instagram", "rol": "candidata", "de": de, "quien": ["mi-2026/chile"], "texto": texto, "fecha": fecha, **k}

    def clas(self, texto, fecha="2026-11-15T12:00:00+00:00"):
        d, ev = looks.clasificar(self.post(texto, fecha), looks.pruebas(self.ED), "Asia/Tokyo")
        return d.isoformat(), ev

    def test_prueba_por_texto(self):
        self.assertEqual(self.clas("National Costume Show")[1], ["tipico"])
        self.assertEqual(self.clas("Noche de traje de baño y traje de gala")[1], ["bano", "gala"])
        self.assertEqual(self.clas("Closed-door interview look")[1], ["entrevista"])
        self.assertEqual(self.clas("Buenos días Tokio")[1], [])

    def test_dia_en_la_hora_de_la_sede(self):
        self.assertEqual(self.clas("x", "2026-11-15T17:41:00+00:00")[0], "2026-11-15")  # 02:41 del 16 en Tokio: sigue siendo la noche del 15
        self.assertEqual(self.clas("x", "2026-11-15T22:00:00+00:00")[0], "2026-11-16")
        self.assertEqual(self.clas("Last night at the gala dinner", "2026-11-16T03:00:00+00:00"), ("2026-11-15", ["cena"]))

    def test_la_final_no_se_adelanta(self):
        self.assertEqual(self.clas("Getting ready for the grand finale")[1], [])

    def test_inicio_contado_por_ellas(self):
        ps = [self.post("Day 3!", "2026-11-14T03:00:00+00:00", "a"), self.post("Día 5", "2026-11-16T03:00:00+00:00", "b"), self.post("Day 1", "2026-11-20T03:00:00+00:00", "c")]
        self.assertEqual(looks.inicio(self.ED, ps, "Asia/Tokyo"), (date(2026, 11, 12), "contado por ellas"))
        self.assertEqual(looks.inicio(self.ED, [], "Asia/Tokyo")[1], "estimado")

    def test_concentracion_anunciada(self):
        ed = {"id": "mcosmo-2026", "concurso": "mcosmo", "sede": "Nha Trang, Vietnam", "final": "2027-01-16"}
        self.assertEqual(looks.inicio(ed, [], "UTC"), (date(2026, 12, 25), "anunciado"))
        self.assertEqual({x["id"]: x.get("dia") for x in looks.pruebas(ed)}["entrevista"], "2027-01-13")

    def test_candidata_por_bandera(self):
        f = texto.paises_por_bandera
        self.assertEqual(f("📍 Yamanashi, Japan 🇯🇵\nNational Costume Show\nSpain 🇪🇸", "JP"), ["ES"])
        self.assertEqual(f("📍 Yamanashi, Japan 🇯🇵\nNational Costume Show\nJapan 🇯🇵", "JP"), ["JP"])
        self.assertEqual(f("To Yamanashi! 🇯🇵 what a day", "JP"), [])
        self.assertEqual(f("England 🏴\U000E0067\U000E0062\U000E0065\U000E006E\U000E0067\U000E007F", "JP"), ["gbeng"])


class Agenda(unittest.TestCase):
    ED = {"id": "mcosmo-2026", "concurso": "mcosmo", "anio": 2026, "final": "2027-01-16", "sede": "Nha Trang, Vietnam"}

    def post(self, texto, **k):
        return {"id": "1", "red": "instagram", "url": "u", "de": "o", "tipo": "foto", "rol": "oficial", "quien": [], "fecha": "2026-12-26T10:00:00+00:00", "texto": texto, "media": [], **k}

    def test_fechas_escritas(self):
        self.assertEqual(agenda.fechas("DECEMBER 29TH, 2026 * JANUARY 4™, 2027 * 5 January 2027 * SUMMIT 2026 * February 31, 2027"), ["2026-12-29", "2027-01-04", "2027-01-05"])

    def test_anuncio_con_hora_de_la_sede(self):
        x, y = agenda.de_texto(self.post("COSMO AMBASSADOR | OFFICIAL\nVoting rules\nOpens: 8:00 PM, December 30, 2026 (GMT+7)\nCloses: 8:00 PM, January 5, 2027\nWe met on January 1, 2026"), "Asia/Ho_Chi_Minh")
        self.assertEqual((x["d"], x["titulo"], x["cuando"], y["d"]), ("2026-12-30", "Abre: Cosmo Ambassador", "2026-12-30T13:00:00+00:00", "2027-01-05"))

    def test_el_nombre_del_evento_no_se_recorta_de_mas(self):
        p = self.post("13TH MISS COSMO CHARITY GOLF TOURNAMENT 2026\nDate: December 27, 2026")
        self.assertEqual(agenda.titular(p["texto"]), "13th Miss Cosmo Charity Golf Tournament 2026")
        self.assertEqual([x["via"] for x in agenda.armar(self.ED, [p])["agenda"] if x["d"] == "2026-12-27"], ["mano"])

    def test_tabla_de_wikipedia_cruza_el_anio(self):
        t = '{| class="wikitable"\n! Date !! Event\n|-\n| 30 December – 2 January || Arrival\n|-\n| January 5 || National Costume\n|}\n'
        self.assertEqual([(x["d"], x["h"]) for x in agenda.de_wiki(t, "2027-01-16")], [("2026-12-30", "2027-01-02"), ("2027-01-05", "2027-01-05")])

    def test_afiche_y_prioridades(self):
        ps = [self.post("COSMO GREEN SUMMIT | JUDGES", afiche=["2026-12-29"]), self.post("COSMO GREEN SUMMIT | HOST", id="2", afiche=["2026-12-29", "2020-01-01"]), self.post("GRAND FINALE", id="3", afiche=["2027-01-15"])]
        r = agenda.armar(self.ED, ps)
        por = {x["prueba"]: x for x in r["agenda"] if x.get("prueba")}
        self.assertEqual((por["verde"]["d"], por["verde"]["via"]), ("2026-12-29", "afiche"))
        self.assertEqual([(x["d"], x["via"]) for x in r["agenda"] if x.get("prueba") == "final"], [("2027-01-16", "mano")])  # lo confirmado manda
        self.assertNotIn("Cosmo Green Summit", r["sin_fecha"])

    def test_formatos_completos(self):
        cfg, conc = almacen.config("formatos.json"), {c["id"] for c in almacen.config("concursos.json")["concursos"]}
        self.assertEqual(set(cfg["concursos"]), conc)
        for e in cfg["ediciones"].values():
            for x in e["agenda"]:
                self.assertLessEqual(date.fromisoformat(x["d"]), date.fromisoformat(x.get("h", x["d"])))


class Historias(unittest.TestCase):
    CRUDA = {"pk": "77", "taken_at": "2026-12-27T10:00:00Z", "media_type": 2, "video_url": "https://v/1.mp4", "thumbnail_url": "https://v/1.jpg",
             "mentions": [{"user": {"username": "misscosmo"}}], "hashtags": [], "locations": [{"location": {"name": "Long An"}}]}

    def test_convierte(self):
        p = historias.a_post(self.CRUDA, "ana")
        self.assertEqual((p["id"], p["tipo"], p["texto"], p["media"][0]["src"]), ("st_77", "historia", "📍 Long An @misscosmo", "https://v/1.mp4"))

    def test_errores(self):
        for codigo, espera in ((402, historias.Detener), (404, [])):
            with mock.patch.object(red, "pedir", side_effect=red.ErrorHTTP(codigo, "x")):
                if espera == []:
                    self.assertEqual(historias.leer("ana"), [])
                else:
                    self.assertRaises(espera, historias.leer, "ana")

    def test_solo_concentraciones_y_sin_repetir(self):
        ahora = datetime(2026, 12, 27, 12, tzinfo=timezone.utc)
        cs = {"a": {"tipo": "candidata", "ediciones": ["x"]}, "b": {"tipo": "candidata", "ediciones": ["x"], "historias": "2026-12-27T10:00:00+00:00"},
              "o": {"tipo": "oficial", "ediciones": ["x"]}, "n": {"tipo": "organizacion", "ediciones": ["x"]}, "z": {"tipo": "candidata", "ediciones": ["y"]}}
        self.assertEqual(historias.cola(cs, {"x": 20, "y": 200}.get, ahora, 8), ["o", "a"])


class Wikipedia(unittest.TestCase):
    def test_miss_universe(self):
        e, cs = wiki.leer(CONC["mu"], 2026, pagina("Miss_Universe_2026"))
        self.assertEqual((e["id"], e["final"], len(cs)), ("mu-2026", "2026-11-24", 116))
        pr = next(c for c in cs if c["slug"] == "puerto-rico")
        self.assertEqual((pr["nombre"], pr["lugar"], pr["wp"], pr["iso"]), ("Jennifer Barreto", "Ganadora", "Jennifer Barreto", "PR"))
        self.assertEqual(len({c["id"] for c in cs}), 116)
        self.assertTrue(all(c["iso"] and c["nombre"] and "[" not in c["nombre"] for c in cs))

    def test_rowspan_y_corte_elemental(self):
        _, cs = wiki.leer(CONC["me"], 2026, pagina("Miss_Earth_2026"))
        self.assertEqual(len(cs), 72)
        self.assertEqual({c["slug"]: c["lugar"] for c in cs if c.get("puesto", 9) <= 2}, {"australia": "Ganadora", "chile": "Miss Air"})

    def test_tabla_con_cabeceras_por_fila(self):
        _, cs = wiki.leer(CONC["rh"], 2026, pagina("Reina_Hispanoamericana_2026"))
        self.assertEqual(sorted((c["puesto"], c["slug"]) for c in cs if c.get("puesto", 9) < 4), [(1, "curacao"), (2, "colombia"), (3, "dominican-republic")])

    def test_excluye_menores_de_edad(self):
        t = '==Contestants==\n{| class="wikitable"\n! Country !! Contestant !! Age\n|-\n| {{flagu|Kosovo}} || Ana Uno || 17\n|-\n| {{flagu|Chile}} || Eva Dos || 18\n|}\n'
        self.assertEqual([c["slug"] for c in wiki.candidatas(t)], ["chile"])


class Texto(unittest.TestCase):
    def test_paises(self):
        self.assertEqual(pais("USA")["slug"], pais("United States")["slug"])
        self.assertEqual((pais("KOREA")["iso"], pais("Turkiye")["iso"], pais("England")["iso"]), ("KR", "TR", "gbeng"))

    def test_reconocer_nombre(self):
        rx = patron_nombre("Beatrice Millan-Windorski")
        self.assertTrue(rx.search(norm("La gran Beatrice Luigi Millan-Windorski hoy")))
        self.assertFalse(rx.search(norm("Beatrice Gomez")))
        c = {"pais": "Niger", "es": "Níger"}
        self.assertFalse(patron_titulo(c).search("miss nigeria"))
        self.assertTrue(patron_titulo(c).search("#missuniverseniger"))

    def test_categorias(self):
        self.assertEqual(categorias("Her National Costume at rehearsals"), ["tipico", "ensayo"])


class Oficial(unittest.TestCase):
    def test_no_mezcla_personas(self):
        cs = [{**pais("Chile"), "nombre": "Dominga López"}, {**pais("Peru"), "nombre": "Ana Ruiz"}]
        n, fuera = oficial.cruzar(cs, [{"pais": "CHILE", "nombre": "LOPEZ Dominga", "foto": "a"}, {"pais": "Peru", "nombre": "Carla Soto", "foto": "b"}, {"pais": "Cuba", "foto": "c"}])
        self.assertEqual((n, len(fuera)), (1, 2))
        self.assertNotIn("oficial", cs[1])


class Instagram(unittest.TestCase):
    def perfil(self, u, n, b=""):
        return {"username": u, "name": n, "biography": b}

    def test_es_ella(self):
        c = {**pais("Chile"), "nombre": "Dominga López"}
        self.assertTrue(instagram.es_ella(self.perfil("dominga.lopez", "Dominga López", "Miss Universe Chile"), c))
        self.assertFalse(instagram.es_ella(self.perfil("dominga.lopez", "Dominga López", "Abogada en Madrid"), c))
        self.assertFalse(instagram.es_ella(self.perfil("domingalopez.fanpage", "Dominga López fan page", "Miss Chile"), c))
        self.assertFalse(instagram.es_ella(self.perfil("ana.lopez", "Ana López", "Miss Chile"), c))

    def test_agenda_no_abandona_a_nadie(self):
        """El robot anterior releía siempre las mismas 14 cuentas. Aquí todas deben leerse en pocas vueltas."""
        eds = {"mu-2026": {"final": "2027-01-10", "seguir": 120, "prioridad": 1}}
        cu = {f"u{i}": {"tipo": "candidata", "ediciones": ["mu-2026"]} for i in range(150)}
        t, leidas = AHORA, []
        for _ in range(12):  # dos horas a 24 cuentas por vuelta
            for u in instagram.agenda(cu, eds, t)[:24]:
                cu[u]["leida"] = t.isoformat()
                leidas.append(u)
            t += timedelta(minutes=10)
        self.assertEqual(len(set(leidas)), 150)
        self.assertLessEqual(max(leidas.count(u) for u in cu), 2)

    def test_prioridad_y_retiro(self):
        ed = lambda f: {"final": f, "seguir": 120, "prioridad": 1}
        x, hoy = {"tipo": "candidata"}, date(2026, 12, 27)
        self.assertLess(instagram.intervalo(x, ed("2027-01-05"), hoy), instagram.intervalo(x, ed("2027-08-01"), hoy))
        self.assertIsNone(instagram.intervalo(x, ed("2026-05-01"), hoy))

    def test_limite_de_meta(self):
        c = instagram.Cliente(5, token="EAAsecreto", yo="1")
        err = red.ErrorHTTP(403, json.dumps({"error": {"code": 4, "message": "Application request limit reached"}}), {"x-app-usage": '{"call_count":100}'})
        with mock.patch.object(red, "pedir", side_effect=err), self.assertRaises(instagram.SinCupo):
            c.perfil("x")
        with mock.patch.object(red, "pedir") as p, self.assertRaises(instagram.SinCupo):
            c.perfil("y")
        p.assert_not_called()

    def test_token_nunca_sale(self):
        self.assertNotIn("secreto", red.limpiar("https://x?access_token=EAAsecreto123&a=1 EAAsecreto"))


def api_post(cod, tipo="IMAGE", **k):
    return {"permalink": f"https://www.instagram.com/p/{cod}/", "timestamp": "2026-12-26T10:00:00+0000", "media_type": tipo, "caption": "Hola", "media_url": f"http://m/{cod}", "like_count": 10, **k}


class Vuelta(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        p = mock.patch.object(almacen, "DATA", self.dir.name)
        p.start()
        self.addCleanup(p.stop)
        self.rb = self.robot()
        self.rb.unir_lista(*wiki.leer(CONC["mu"], 2026, pagina("Miss_Universe_2026")))
        self.rb.indexar()
        self.pr = self.rb.por_id["mu-2026/puerto-rico"]
        self.rb.poner_red(self.pr, "instagram", "jenniferbarretopr", "wikidata")

    def robot(self):
        return Robot(False, AHORA)

    def test_confianza_de_cuentas(self):
        rb, c = self.rb, self.pr
        rb.poner_red(c, "instagram", "otra", "api")
        self.assertEqual(c["redes"]["instagram"]["u"], "jenniferbarretopr")
        rb.poner_red(c, "instagram", "correcta", "mano")
        rb.quitar_red(c, "instagram")
        rb.poner_red(c, "instagram", "correcta", "oficial")
        self.assertNotIn("instagram", c["redes"])

    def test_reemplazo_no_hereda_cuentas(self):
        e, l = wiki.leer(CONC["mu"], 2026, pagina("Miss_Universe_2026"))
        next(c for c in l if c["slug"] == "puerto-rico")["nombre"] = "Sofía Marrero"
        self.rb.unir_lista(e, l)
        self.rb.indexar()
        self.assertNotIn("redes", self.rb.por_id["mu-2026/puerto-rico"])

    def test_candidata_nueva_se_busca_en_la_misma_vuelta(self):
        rb = self.rb
        rb.hecha("wikidata"); rb.hecha("ficha:mu-2026")
        rb.cands["mu-2026"] = [c for c in rb.cands["mu-2026"] if c["slug"] != "chile"]
        with mock.patch("crown.wiki.versiones", return_value={"Miss Universe 2026": 1}), mock.patch("crown.wiki.bajar", return_value=pagina("Miss_Universe_2026")):
            rb.candidatas()
        self.assertTrue(rb.toca("wikidata", 24) and rb.toca("ficha:mu-2026", 96))
        rb.hecha("wikidata"); rb.est["wiki"].clear()
        with mock.patch("crown.wiki.versiones", return_value={"Miss Universe 2026": 2}), mock.patch("crown.wiki.bajar", return_value=pagina("Miss_Universe_2026")):
            rb.candidatas()
        self.assertFalse(rb.toca("wikidata", 24))  # nadie nueva: no se repite

    def test_foto_oficial_prohibida_usa_la_alternativa(self):
        c = {"oficial": {"foto": "http://a", "foto2": "http://b"}}
        self.assertEqual(self.rb.foto_web(c), "http://a")
        self.rb.est["fotos_mal"]["http://a"] = 1
        self.assertEqual(self.rb.foto_web(c), "http://b")

    def test_releer_da_enlace_a_lo_importado(self):
        rb = self.rb
        base = {"id": "ig_Z", "red": "instagram", "url": "u", "de": "x", "tipo": "video", "fecha": AHORA.isoformat(), "texto": ""}
        rb.sumar({**base, "media": [{"t": "video", "f": "ig/Z.jpg"}]}, "oficial")
        self.assertNotIn("src", rb.posts["ig_Z"]["media"][0])
        rb.sumar({**base, "media": [{"t": "video", "src": None, "src_mini": "m"}]}, "oficial")
        self.assertIsNone(rb.posts["ig_Z"]["media"][0]["src"])
        rb.sumar({**base, "media": [{"t": "video", "src": "v", "src_mini": "m"}]}, "oficial")
        rb.sumar({**base, "media": [{"t": "video", "src": None, "src_mini": None}]}, "oficial")
        self.assertEqual(rb.posts["ig_Z"]["media"][0], {"t": "video", "f": "ig/Z.jpg", "src": "v", "src_mini": "m"})

    def test_la_concentracion_en_curso_va_primero(self):
        rb = self.rb
        rb.eds["mu-2026"]["final"] = "2027-01-10"   # en concentración
        rb.cuentas()
        leidas, probadas = [], []
        rb.ig = mock.Mock(listo=True, quedan=20, uso=10, uso_maximo=80)
        def perfil(u, posts=0):
            rb.ig.quedan -= 1
            (leidas if posts else probadas).append(u)
            return {"username": u, "media": {"data": []}}
        rb.ig.perfil = perfil
        rb.instagram()
        self.assertEqual(leidas[0], "missuniverse")
        self.assertGreaterEqual(len(probadas), 8)
        self.assertEqual(rb.ig.uso_maximo, 65)

    def test_retrocede_hasta_cubrir_lo_que_falta(self):
        rb = self.rb
        rb.cuentas()
        rb.eds["mu-2026"]["final"] = "2027-01-10"
        def pagina_(cod, dia, sigue):
            return {"media": {"data": [{**api_post(cod), "timestamp": f"{dia}T10:00:00+0000"}], "paging": {"cursors": {"after": sigue}}}}
        pags = [pagina_("A", "2026-12-27", "c1"), pagina_("B", "2026-12-23", "c2"), pagina_("A", "2026-12-27", "c1"), pagina_("C", "2026-12-15", "c3")]
        with mock.patch.object(rb.ig, "perfil", side_effect=pags) as f:
            rb.leer_cuenta("missuniverse")
            rb.leer_cuenta("missuniverse")
        self.assertEqual([c.args[2] for c in f.call_args_list if len(c.args) > 2], ["c1", "c2"])
        self.assertTrue(rb.est["cuentas"]["missuniverse"]["completa"])
        self.assertIn("ig_C", rb.posts)

    def test_wikipedia_vandalizada(self):
        e, l = wiki.leer(CONC["mu"], 2026, pagina("Miss_Universe_2026"))
        self.rb.unir_lista(e, l[:10])
        self.assertEqual(len(self.rb.cands["mu-2026"]), 116)

    def test_publicaciones_de_punta_a_punta(self):
        rb = self.rb
        rb.cuentas()
        d = {"username": "jenniferbarretopr", "followers_count": 5, "media": {"data": [
            api_post("AAA", "VIDEO", thumbnail_url="http://m/t"), api_post("BBB", "CAROUSEL_ALBUM", children={"data": [{"media_type": "IMAGE", "media_url": "http://m/1"}, {"media_type": "VIDEO", "media_url": "http://m/2", "thumbnail_url": "http://m/3"}]})]}}
        with mock.patch.object(rb.ig, "perfil", return_value=d):
            self.assertEqual(rb.leer_cuenta("jenniferbarretopr"), 2)
            self.assertEqual(rb.leer_cuenta("jenniferbarretopr"), 0)  # no duplica
            oficial_ = {**d, "media": {"data": [api_post("CCC", caption="Our queen Jennifer Barreto with Miss Universe Chile")]}}
            with mock.patch.object(rb.ig, "perfil", return_value=oficial_):
                rb.leer_cuenta("missuniverse")
        self.assertEqual(rb.posts["ig_CCC"]["quien"], ["mu-2026/chile", "mu-2026/puerto-rico"])
        self.assertEqual([m["t"] for m in rb.posts["ig_BBB"]["media"]], ["foto", "video"])
        rb.guardar()
        ficha = almacen.leer("c/mu-2026/puerto-rico.json")
        self.assertEqual(len(ficha["posts"]), 3)
        self.assertNotIn("http://m/", json.dumps(ficha))  # los enlaces que caducan no llegan al panel
        self.assertEqual(len(self.robot().posts), 3)

    def test_historias_de_punta_a_punta(self):
        rb = self.rb
        rb.cuentas()
        with mock.patch.dict(os.environ, {"HIKER_KEY": "secreta123"}), mock.patch.object(rb, "dias", lambda e: 5), \
             mock.patch.object(historias, "leer", lambda u: [historias.a_post({**Historias.CRUDA, "taken_at": "2026-11-22T15:00:00Z"}, u)] if u == "jenniferbarretopr" else []):
            rb.historias()
            n = sum(rb.est["historias_mes"].values())
            rb.historias()  # recién leídas: no vuelve a gastar consultas
            self.assertEqual(sum(rb.est["historias_mes"].values()), n)
            self.assertNotIn("secreta123", red.limpiar("clave secreta123"))
            rb.guardar()
        self.assertEqual(rb.posts["st_77"]["quien"], [self.pr["id"]])
        self.assertNotIn("st_77", [p["id"] for p in almacen.leer("recientes.json")["posts"]])
        dias = almacen.leer("indice.json")["historias"]
        self.assertTrue(dias["activas"])
        (d, n), = dias["dias"]["mu-2026"].items()
        self.assertEqual((n, almacen.leer(f"historias/mu-2026/{d}.json")["items"][0]["id"]), (1, "st_77"))
        rb.ahora += timedelta(days=60)
        rb.limpieza()
        self.assertNotIn("st_77", rb.posts)

    def test_archivo_con_fallas(self):
        from io import BytesIO
        from PIL import Image
        b = BytesIO()
        Image.new("RGB", (2000, 2500)).save(b, "PNG")
        bien, mal, subidas = {}, {}, {}

        def pedir(u, **_):
            if "mal" in u:
                raise red.ErrorHTTP(403)
            return b.getvalue(), {}
        with mock.patch.object(red, "pedir", pedir):
            r = archivo.fotos([("http://ok", "mu-2026/x/a_1", bien), ("http://mal", "mu-2026/x/b_1", mal)], publicar=subidas.update)
        self.assertEqual((r, bien["f"], mal), ((1, 1), "f/mu-2026/x/a_1.jpg", {}))
        self.assertEqual(sorted(subidas), ["f/mu-2026/x/a_1.jpg", "m/mu-2026/x/a_1.webp"])
        portada = {"t": "video"}
        with mock.patch.object(red, "pedir", pedir):
            archivo.fotos([("http://ok", "mu-2026/x/v_1", portada)], publicar=lambda _: None)
        self.assertEqual((portada["f"], portada["m"]), ("m/mu-2026/x/v_1.webp",) * 2)   # de un video basta la miniatura

    def test_videos(self):
        a, b = {}, {}
        with mock.patch.object(red, "pedir", lambda u, **_: ((b"\0\0\0\x18ftypmp42" if "ok" in u else b"<html>"), {})):
            r = archivo.videos([("ok", "2026-12", "a.mp4", a), ("no", "2026-12", "b.mp4", b)], {}, subir=lambda e, m, n, d: f"videos-{m}/{n}")
        self.assertEqual((r, a["v"], b), ((1, 0), "videos-2026-12/a.mp4", {"omitido": "sin archivo"}))

    def test_edicion_de_una_publicacion_oficial(self):
        t = pagina("Miss_Universe_2026")
        self.rb.unir_lista(*wiki.leer(CONC["mu"], 2027, t.replace("24 November 2026", "20 November 2027")))
        self.rb.indexar()
        self.assertEqual([self.rb.edicion_de("mu", f) for f in ("2026-11-01", "2026-12-20", "2027-02-01")], ["mu-2026", "mu-2026", "mu-2027"])

    def test_json_roto_no_se_pisa(self):
        with open(os.path.join(self.dir.name, "candidatas.json"), "w") as f:
            f.write('{"mu-')
        with self.assertRaises(ValueError):
            self.robot()

    def test_impulso(self):
        ps = [{"id": str(i), "red": "ig", "de": "a", "likes": 100} for i in range(6)] + [{"id": "x", "red": "ig", "de": "a", "likes": 400}]
        self.assertEqual(panel.impulso(ps)["x"], 4.0)


class Git(unittest.TestCase):
    def test_ramas_de_datos_y_fotos(self):
        """Contra un repositorio real local: `data` no acumula historial y `media` conserva lo que ya tenía."""
        with tempfile.TemporaryDirectory() as d:
            sh = lambda *a, cwd=d: subprocess.run(a, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()
            sh("git", "init", "-q", "--bare", "o.git")
            sh("git", "-C", "o.git", "config", "uploadpack.allowFilter", "true")
            sh("git", "clone", "-q", "file://" + d + "/o.git", "r")
            datos, r = d + "/datos", d + "/r"
            os.makedirs(r + "/datos")
            Path(r + "/datos/a.json").write_text("semilla")
            with mock.patch.object(almacen, "RAIZ", r), mock.patch.object(almacen, "DATA", datos):
                github.traer_datos()
                self.assertEqual(Path(datos + "/a.json").read_text(), "semilla")
                for i in range(3):
                    Path(datos + "/a.json").write_text(str(i))
                    github.publicar_datos("v")
                    Path(d + "/x").write_text(f"foto{i}")
                    github.publicar_fotos({f"f/{i}.jpg": d + "/x"})
                Path(datos + "/a.json").write_text("viejo")
                github.traer_datos()
            self.assertEqual(Path(datos + "/a.json").read_text(), "2")
            self.assertEqual(sh("git", "-C", "o.git", "rev-list", "--count", "data"), "1")
            self.assertEqual(sh("git", "-C", "o.git", "ls-tree", "-r", "--name-only", "media").split(), ["f/0.jpg", "f/1.jpg", "f/2.jpg"])
            self.assertEqual(sh("git", "-C", "o.git", "show", "media:f/1.jpg"), "foto1")


class Prensa(unittest.TestCase):
    def test_solo_entran_titulares_de_certamenes(self):
        from crown.texto import de_certamen
        for t in ("Vietnam's representative to bring fireworks-inspired costume to Miss Cosmo 2026", "Ex-Rockette crowned Miss America 2027 says faith saved her",
                  "Miss Universo Ecuador 2027 abre inscripciones", "Belem, Para’s Ian Aguiar wins Mister Brasil Universo 2026", "MISS EARTH 2026-CORONATION NIGHT",
                  "Miss Paraguay Celeste Cibils competirá próximamente", "Thailand beauty pageant makes contestants remove makeup on stage"):
            self.assertTrue(de_certamen(t), t)
        for t in ("Super Falcons at the World Cup: all 30 results before they miss out in 2027", "Nico Schlotterbeck Expected to Miss Rest of World Cup",
                  "Who is Mack Leftwich? Ole Miss reportedly set to hire Texas Tech offensive coordinator", "Swedish skiing standout could miss world champs",
                  "K's Queen Camilla to miss Christmas service due to flu", "20 must-see concerts not to miss in 2027",
                  "Joven de Vicuña representará al Valle del Elqui en Miss 17 2027", "Nine-year-old to represent Zimbabwe at Mini International pageant"):
            self.assertFalse(de_certamen(t), t)


class Espacio(unittest.TestCase):
    """Las fotos antiguas pasan a zip sin perder ninguna y la rama queda liviana."""
    setUp, robot = Vuelta.setUp, Vuelta.robot

    def test_de_punta_a_punta(self):
        import io, zipfile
        rb = self.robot()
        rb.publicar, c = True, {"id": "mu-2026/chile", "slug": "chile", "nombre": "Ana Paz"}
        rb.por_id[c["id"]] = c
        dia = lambda n: (rb.ahora - timedelta(days=n)).isoformat()
        base = f"{c['id']}/"
        def post(i, dias, **m):
            f = dia(dias)
            r = f"{base}{f[:10]}_{i}_1"
            rb.posts[f"ig_{i}"] = {"id": f"ig_{i}", "fecha": f, "media": [{"t": "foto", "f": f"f/{r}.jpg", "m": f"m/{r}.jpg", **m}]}
            return r
        vieja, media, nueva = post("A", 40), post("B", 16), post("C", 3)
        vencida, ficha, toma = f"{c['id']}/{dia(170)[:10]}_Z_1", f"f/{base}ficha_oficial.jpg", "m/tomas/x/2020-01-01.jpg"
        with tempfile.TemporaryDirectory() as d:
            sh = lambda *a, cwd=d: subprocess.run(a, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()
            sh("git", "init", "-q", "--bare", "o.git")
            for k in ("allowFilter", "allowAnySHA1InWant"):
                sh("git", "-C", "o.git", "config", "uploadpack." + k, "true")
            sh("git", "clone", "-q", "file://" + d + "/o.git", "r")
            Path(d + "/r/a").write_text("a")
            sh("git", "-C", "r", "add", "a"), sh("git", "-C", "r", "-c", "user.name=a", "-c", "user.email=a@a", "commit", "-qm", "a"), sh("git", "-C", "r", "push", "-q", "origin", "HEAD:main")
            sh("git", "clone", "-q", "--depth", "1", "-b", "main", "file://" + d + "/o.git", "s")   # como en GitHub: copia sin historial
            rutas = [f"{k}/{r}.jpg" for r in (vieja, media, nueva, vencida) for k in "fm"] + [ficha, toma]
            subidos = {}
            def subir(ruta, metodo="GET", crudo=None, **_):
                if ruta.startswith("releases/tags/"):
                    return {"id": 9}
                n = ruta.split("name=")[1]
                subidos[n] = crudo
                return {"size": len(crudo), "state": "uploaded", "name": n}
            with mock.patch.object(almacen, "RAIZ", d + "/s"), mock.patch.object(github, "api", side_effect=subir):
                for i in range(2):   # dos envíos: queda historial que soltar
                    fs = {}
                    for n, r in enumerate(rutas[i::2]):
                        Path(f"{d}/{i}{n}").write_text("foto " + r)
                        fs[r] = f"{d}/{i}{n}"
                    github.publicar_fotos(fs)
                self.assertEqual(espacio.archivar(rb), (2, 0))      # la del día 16 aprovecha el viaje de la del día 40
                (n, b), = subidos.items()
                with zipfile.ZipFile(io.BytesIO(b)) as z:
                    self.assertEqual({x: z.read(x).decode() for x in z.namelist()}, {r.rsplit("/", 1)[1] + ".jpg": f"foto f/{r}.jpg" for r in (vieja, media)})
                self.assertIn(c["slug"], n)
                m = rb.posts["ig_A"]["media"][0]
                self.assertEqual((m.get("f"), m["z"], "f" in rb.posts["ig_C"]["media"][0]), (None, f"fotos-{rb.ahora:%Y-%m}/{n}", True))
                self.assertEqual(espacio.archivar(rb), (0, 0))
                self.assertEqual(espacio.soltar(rb), 4)
                self.assertEqual(espacio.soltar(rb), 0)             # no se repite en la misma tanda
                Path(d + "/y").write_text("y")
                github.publicar_fotos({"f/despues.jpg": d + "/y"})  # y se puede seguir agregando
            quedan = set(sh("git", "-C", "o.git", "ls-tree", "-r", "--name-only", "media").split())
            self.assertEqual(quedan, {f"m/{vieja}.jpg", f"m/{media}.jpg", f"f/{nueva}.jpg", f"m/{nueva}.jpg", ficha, toma, "f/despues.jpg"})
            self.assertEqual(sh("git", "-C", "o.git", "rev-list", "--count", "media"), "2")
            self.assertEqual(sh("git", "-C", "o.git", "show", f"media:m/{vieja}.jpg"), f"foto m/{vieja}.jpg")

    def test_si_algo_falla_la_foto_no_se_toca(self):
        rb = self.robot()
        c = "mu-2026/_oficial"
        m = {"t": "foto", "f": f"f/{c}/2020-01-01_A_1.jpg", "m": f"m/{c}/2020-01-01_A_1.jpg"}
        rb.posts = {"ig_A": {"id": "ig_A", "fecha": (rb.ahora - timedelta(days=30)).isoformat(), "media": [dict(m)]}}
        for r in ({"size": 1, "state": "uploaded", "name": "x"}, {"size": 10 ** 9, "state": "starter", "name": "x"}, red.ErrorHTTP(422, "")):
            with mock.patch.object(github, "fotos_publicadas", return_value={m["f"]: "1"}), mock.patch.object(github, "leer_fotos", return_value={m["f"]: b"x"}), \
                    mock.patch.object(github, "_release", return_value={"id": 1}), mock.patch.object(github, "api", side_effect=[r]):
                self.assertEqual(espacio.archivar(rb), (0, 1))
            self.assertEqual(rb.posts["ig_A"]["media"][0], m)
            self.assertEqual(espacio.sobran(rb, {m["f"]: "1", m["m"]: "2"}), set())
        rb.posts = {}
        with mock.patch.object(github, "fotos_publicadas", return_value={f"f/a/b/2020-01-01_{i}_1.jpg": "1" for i in range(3000)}), mock.patch.object(github, "reescribir_fotos") as f, self.assertRaises(RuntimeError):
            espacio.soltar(rb)   # quitar casi todo es señal de error
        self.assertFalse(f.called)

    def test_limpieza_no_borra_las_fotos(self):
        rb = self.robot()
        rb.publicar, rb.est["releases"] = True, {t: {"id": 1, "n": 1} for t in ("videos-2020-01", "videos-2020-01-2", "fotos-2020-01", "videos-tomas-mcosmo-2026")}
        with mock.patch.object(github, "borrar_mes") as f:
            rb.limpieza()
        self.assertEqual([x.args[1] for x in f.call_args_list], ["videos-2020-01", "videos-2020-01-2"])


class Sugerencias(unittest.TestCase):
    """Chile y el equipo de marketing."""
    setUp, robot = Vuelta.setUp, Vuelta.robot

    def idear(self):
        self.rb.guardar()
        return almacen.leer("sugerencias.json")["sugerencias"]

    def noticia(self, i, titulo, medio, horas=5, **k):
        return {"id": f"n{i}", "titulo": titulo, "url": f"http://n/{i}", "medio": medio, "fecha": (AHORA - timedelta(hours=horas)).isoformat(), "idioma": "es", "temas": [], "ed": None, "quien": [], "visto": AHORA.isoformat(), **k}

    def guion_completo(self, v, minimo):
        """Punteo, y partes largas con qué mostrar y qué decir, que se puedan leer en el teleprompter."""
        ps, todo = v["partes"], "\n".join(p["x"] for p in v["partes"])
        self.assertGreaterEqual(len(v["resumen"]), 4)
        self.assertGreaterEqual(len(ps), 5)
        self.assertGreaterEqual(guiones.palabras(ps), minimo)
        self.assertEqual(len({p["t"] for p in ps}), len(ps))   # el panel recuerda por título lo que se desmarca
        self.assertTrue(all(p["t"] and p["m"] and p["x"] for p in ps))
        self.assertNotRegex(todo + "".join(v["resumen"] + v["ganchos"]), r"[{}]|https?:|None|[\U0001F1E6-\U0001F1FF]")
        self.assertEqual(todo.count("["), todo.count("]"))
        self.assertRegex(ps[-1]["x"] if v.get("tipo") != "plantilla" else todo, r"(?i)[?]|video|dime|deja|escr[ií]b|comentarios")   # cierra invitando a comentar

    def test_el_banco_tiene_guiones_completos(self):
        eq = marketing.Equipo(self.rb, {}, {}, {})
        for x in almacen.config("banco.json")["ideas"]:
            with self.subTest(x["id"]):
                resumen, partes = eq.guion.banco(x, ["Miss Mundo 2026: Ana, de Perú."])
                self.guion_completo({"ganchos": [], "resumen": resumen, "partes": partes}, 200)

    def test_los_videos_sin_fecha_estan_completos(self):
        d = json.loads(Path(almacen.RAIZ, "assets", "atemporales.json").read_text(encoding="utf-8"))
        vs, grupos = d["videos"], {g["id"] for g in d["grupos"]}
        self.assertEqual(len({v["id"] for v in vs}), len(vs))
        self.assertEqual(sorted(v["orden"] for v in vs if "orden" in v), list(range(1, 10)))
        for v in vs:
            with self.subTest(v["id"]):
                self.assertIn(v["grupo"], grupos)
                self.assertEqual(len(v["ganchos"]), 3)
                self.guion_completo(v, 300)
                self.assertTrue(all(u.startswith("https://") for _, u in v["fuentes"]))

    def test_un_look_vence_el_mismo_dia_en_chile(self):
        f = lambda s: datetime.fromisoformat(s)
        self.assertEqual(marketing.mismo_dia(f("2026-12-27T15:00:00+00:00")), f("2026-12-28T02:59:00+00:00"))
        self.assertEqual(marketing.mismo_dia(f("2026-12-28T01:30:00+00:00")), f("2026-12-28T16:00:00+00:00"))  # apareció a las 22:30: hasta la 1 de la tarde siguiente

    def test_nada_vencido_y_todo_con_guion(self):
        for s in self.idear():
            self.assertGreater(datetime.fromisoformat(s["hasta"]), AHORA)
            self.assertTrue(s["ganchos"] and s["por"])
            self.guion_completo(s, 150)
            self.assertRegex(s["formato"], r" · \d:\d\d–\d:\d\d min$")

    def test_votacion_solo_mientras_esta_abierta(self):
        eq = marketing.Equipo(self.rb, {}, {}, {})
        voto = lambda a, c: {"zona": "UTC", "agenda": [{"d": x[:10], "h": x[:10], "titulo": f"{q}: Voto del público", "tipo": "voto", "cuando": x} for q, x in (("Abre", a), ("Cierra", c))]}
        for abre, cierra, n in ((-48, 72, 1), (24, 72, 0), (-72, -1, 0), (-72, 6, 0)):
            eq.out, eq.agendas = [], {"mu-2026": voto(*((AHORA + timedelta(hours=h)).isoformat() for h in (abre, cierra)))}
            eq.calendario()
            self.assertEqual(sum("votar" in s["titulo"] for s in eq.out), n, (abre, cierra))

    def test_temas_delicados_no_son_ideas(self):
        self.rb.chile = [self.noticia(i, t, m, nombra=["Dominga López"]) for i, (t, m) in enumerate((("Dominga López presenta querella por amenazas", "A"), ("La denuncia de Dominga López", "B"), ("Dominga López y la demanda", "C")))]
        self.assertFalse([s for s in self.idear() if "Dominga" in s["titulo"]])
        self.assertTrue(almacen.leer("sugerencias.json")["temas"][0]["delicado"])
        self.rb.chile = [self.noticia(i, f"Dominga López será jurado {i}", m, nombra=["Dominga López"]) for i, m in enumerate("ABC")]
        self.assertTrue([s for s in self.idear() if s["puesto"] == "chile" and "Dominga" in s["titulo"]])

    def test_chile_filtra_homonimas_y_menores(self):
        p = chile.patrones()
        self.assertFalse(chile.es_local("Catalina Vallejos, 37 años, revela la propuesta que recibió", "Clarin.com", p))
        self.assertTrue(chile.es_local("Catalina Vallejos vuelve a Miss Universo Chile", "BioBioChile", p))
        self.assertTrue(chile.es_local("Josefa Plaza: «Me gustaría visibilizar el autismo»", "El Diario de Antofagasta", p))
        self.assertFalse(chile.es_local("Miss 17 Chile elige a su nueva reina", "Mega", p))
        self.assertFalse(chile.es_local("NFL Universe codes", "X", p))

    def test_nombres_nuevos_piden_dos_medios(self):
        t = "Camila Rojas quiere ser candidata a Miss Universo Chile"
        self.assertEqual(chile.nombres_nuevos([self.noticia(1, t, "A")], set()), [])
        self.assertEqual([x["nombre"] for x in chile.nombres_nuevos([self.noticia(1, t, "A"), self.noticia(2, t, "B")], set())], ["Camila Rojas"])
        self.assertEqual(chile.nombres_nuevos([self.noticia(1, t, "A"), self.noticia(2, t, "B")], {"camila rojas"}), [])

    def test_ficha_de_chile_completa(self):
        c = chile.conf()
        for g, k in chile.gente(c):
            if "nivel" in g:
                self.assertIn(g["nivel"], c["niveles"])
                self.assertTrue(g["url"].startswith("https://") and g["fecha"], g["nombre"])
        self.assertTrue(all(f["tipo"] in ("confirmado", "estimado") for k in c["concursos"] for f in k["fechas"]))
        self.rb.guardar()
        self.assertEqual(len(almacen.leer("chile.json")["concursos"]), len(c["concursos"]))

    def test_cuentas_nacionales_no_ensucian_novedades(self):
        d = {"username": "missuniversechileof", "followers_count": 5, "media": {"data": [api_post("NAC")]}}
        with mock.patch.object(type(self.rb.ig), "listo", new=True, create=True), mock.patch.object(self.rb.ig, "perfil", return_value=d) as f:
            chile.cuentas(self.rb, {"cuentas": ["missuniversechileof"]})
            chile.cuentas(self.rb, {"cuentas": ["missuniversechileof"]})
            self.assertEqual(f.call_count, 1)
        self.rb.guardar()
        self.assertEqual([p["id"] for p in almacen.leer("chile.json")["posts"]], ["ig_NAC"])
        self.assertNotIn("ig_NAC", [p["id"] for p in almacen.leer("recientes.json")["posts"]])

    def test_referentes_miden_contra_su_mediana(self):
        vs = [{"id": f"tt_{i}", "url": "u", "fecha": (AHORA - timedelta(hours=10 + i)).isoformat(), "vistas": 100, "likes": 1, "texto": "Miss", "dur": 40} for i in range(9)] + [{"id": "tt_x", "url": "u", "fecha": (AHORA - timedelta(hours=3)).isoformat(), "vistas": 500, "likes": 1, "texto": "Top 5 Miss Universe", "dur": 50}]
        with mock.patch.object(marketing.otras, "tiktok", return_value=(None, vs)), mock.patch.object(marketing.otras, "tiktok_seguidores", return_value=9):
            marketing.leer(self.rb)
        r = marketing.resumen(self.rb)[0]
        self.assertEqual((r["mediana"], max(v["x"] for v in r["videos"])), (100, 5.0))
        self.assertTrue([s for s in self.idear() if s["puesto"] == "referentes"])


class MiPerfil(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        for x in (mock.patch.object(almacen, "DATA", d.name), mock.patch("builtins.print")):
            x.start()
            self.addCleanup(x.stop)
        self.rb = Robot(False, AHORA)
        self.rb.ig = mock.Mock(listo=False)
        self.ig, self.tt = [], []

    def video(self, red_, i, horas, texto, vistas=0):
        """`vistas` por hora de vida."""
        f = AHORA + timedelta(hours=horas)
        if red_ == "ig":
            return self.ig.append({"permalink": f"https://www.instagram.com/reel/{i}/", "timestamp": f.strftime("%Y-%m-%dT%H:%M:%S+0000"), "media_type": "VIDEO", "caption": texto, "ritmo": vistas})
        self.tt.append({"id": f"tt_{i}", "red": "tiktok", "url": f"https://www.tiktok.com/@x/video/{i}", "fecha": f.isoformat(), "tipo": "video", "texto": texto, "media": [{"t": "video"}], "ritmo": vistas})

    def leer(self, horas, tt_cae=False, ig_cae=False):
        self.rb.ahora = AHORA + timedelta(hours=horas)
        vida = lambda iso: (self.rb.ahora - datetime.fromisoformat(iso.replace("+0000", "+00:00"))).total_seconds() / 3600
        ig = [{**m, "like_count": round(m["ritmo"] * vida(m["timestamp"])), "comments_count": 1} for m in self.ig if vida(m["timestamp"]) >= 0]
        tt = [{**p, "vistas": round(p["ritmo"] * vida(p["fecha"])), "likes": 1, "coment": 0} for p in self.tt if vida(p["fecha"]) >= 0]
        self.rb.ig.perfil = mock.Mock(side_effect=instagram.SinCupo("x") if ig_cae else None, return_value={"name": "N", "followers_count": int(horas), "media_count": len(ig), "media": {"data": ig}})
        with mock.patch.object(mio, "tiktok", side_effect=RuntimeError("caída") if tt_cae else None, return_value=({"seg": 2 * int(horas), "total": len(tt), "likes": 0}, tt)), mock.patch.object(mio, "embed", return_value=({"seg": 7, "total": 1}, [])):
            mio.etapa(self.rb)
        return almacen.leer("mio.json")

    def test_cuenta_nueva_y_vacia(self):
        m = self.leer(0)
        self.assertEqual((m["usuario"], m["videos"], m["avisos"], m["redes"]["tiktok"]["seg"]), ("segunjavi", [], [], 0))

    def test_historia_ritmo_y_pares(self):
        for i in range(4):
            self.video("tt", i, 24 * i, f"Coronómetro de la prueba número {i}, ¿quién ganó?", 10)
            self.video("ig", f"R{i}", 24 * i + 2, f"Coronómetro de la prueba número {i}, ¿quién ganó? #misscosmo", 3)
        self.video("tt", 9, 100, "La reina que duró 119 días", 40)
        for h in range(1, 24 * 5):
            m = self.leer(h)
        nuevo = m["videos"][0]
        self.assertEqual((nuevo["id"], nuevo["x"]), ("tt_9", 4.0))
        self.assertIn(["tt_3", "ig_R3"], [sorted(g, reverse=True) for g in m["grupos"]])
        self.assertEqual([a["tipo"] for a in m["avisos"]], ["sube", "falta"])
        self.assertEqual(mio.a_las(nuevo["serie"], 10), 400)
        viejo = next(v for v in m["videos"] if v["id"] == "tt_0")
        self.assertLess(len(viejo["serie"]), 82)      # después de tres días, un punto diario
        self.assertEqual(m["serie"]["tiktok"][0][1], 2)
        self.assertGreater(len(m["serie"]["tiktok"]), 48)

    def test_el_historial_se_adelgaza_una_sola_vez(self):
        for h in range(1, 24 * 40, 3):
            m = self.leer(h)
        s = [datetime.fromisoformat(p[0]) for p in m["serie"]["instagram"]]
        self.assertLess(len(s), 100)
        self.assertLessEqual(max(b - a for a, b in zip(s, s[1:])), timedelta(hours=30))

    def test_una_caida_no_borra_nada(self):
        self.video("tt", 1, 0, "Uno", 10)
        self.video("ig", "A", 0, "Uno", 10)
        self.leer(5)
        m = self.leer(6, tt_cae=True, ig_cae=True)
        self.assertEqual(len(m["videos"]), 2)
        self.assertEqual((m["redes"]["tiktok"]["ok"], m["redes"]["tiktok"]["seg"], m["redes"]["instagram"]["seg"]), (False, 10, 7))
        self.assertEqual(m["avisos"], [])
        self.tt.clear()
        self.assertEqual([len(self.leer(h)["videos"]) for h in (7, 8, 9)], [2, 2, 1])

    def test_estadisticas_privadas(self):
        self.assertEqual(mio.valores([{"name": "reach", "values": [{"value": 5}]}, {"name": "views", "total_value": {"value": 9}}, {"name": "x", "values": []}]), {"reach": 5, "views": 9})
        m = {"id": "1", "permalink": "https://www.instagram.com/reel/A/", "timestamp": "2026-12-27T20:00:00+0000", "media_type": "VIDEO", "media_product_type": "REELS"}
        with mock.patch.object(mio, "_graph", return_value={"data": [{"name": "views", "values": [{"value": 50}]}, {"name": "ig_reels_avg_watch_time", "values": [{"value": 8240}]}]}):
            self.assertEqual(mio.privadas(None, "9", [m], {}, AHORA)["ig_A"], {"vistas": 50, "retencion": 8.2, "priv": AHORA.isoformat()})
        with mock.patch.object(mio, "_graph", return_value={"data": [{"id": "p"}, {"instagram_business_account": {"id": "7", "username": "SegunJavi"}}]}):
            self.assertEqual((mio.llave(None, "segunjavi"), mio.llave(None, "otra")), ("7", None))


class Avisos(unittest.TestCase):
    """Qué interrumpe, cuándo suena y que el cifrado sea el del estándar."""
    def robot(self, ahora=datetime(2026, 12, 28, 18, 0, tzinfo=timezone.utc), **k):
        rb = mock.Mock(ahora=ahora, hoy=ahora.date(), noticias=[], chile=[], posts={}, cands={}, eds={}, conc={"mcosmo": {"nombre": "Miss Cosmo"}}, est={"avisos": {"vistos": {}, "pend": [], "listo": True}}, publicar=True)
        for a, b in k.items():
            setattr(rb, a, b)
        return rb

    def nota(self, t, medio="A", h=1, quien=()):
        return {"titulo": t, "medio": medio, "fecha": (datetime(2026, 12, 28, 18, tzinfo=timezone.utc) - timedelta(hours=h)).isoformat(), "url": "https://x.y/" + medio, "quien": list(quien)}

    def claves(self, rb, ideas=None, fechas=(), mio=None):
        return avisos.candidatos(rb, {"temas": [], "sugerencias": [], **(ideas or {})}, list(fechas), mio or {}, marketing.SENSIBLE.search)

    def test_un_hecho_grave_basta_y_una_critica_no(self):
        xs = [self.nota("Yariela García fue destituida, Honduras queda fuera de Miss Cosmo International 2027"), self.nota("Retiran a la representante de Honduras y el país queda fuera de Miss Cosmo 2027", "B", 3), self.nota("Miss Universe: critics question the pageant", "C")]
        out = self.claves(self.robot(noticias=xs))
        self.assertEqual([(x[1], x[4]) for x in out], [("polemica", "https://x.y/A")])
        self.assertIn("A y 1 más", out[0][3])
        self.assertEqual(self.claves(self.robot(noticias=[self.nota("Ecuador queda fuera de las semifinalistas de Miss Earth 2026"), self.nota("Opinión | Renuncia en Miss Universe"), self.nota("Miss Cosmo: destituida", h=40)])), [])
        self.assertEqual(len(self.claves(self.robot(noticias=[self.nota("Polémica en Miss Universe Perú", "A"), self.nota("Controversia por Miss Universe Perú", "B")]))), 1)

    def test_la_misma_polemica_se_avisa_una_vez(self):
        a, b = self.nota("Yariela García fue destituida como Miss Cosmo Honduras", "A"), self.nota("Yariela García queda fuera de Miss Cosmo International 2027", "B")
        with tempfile.TemporaryDirectory() as d, mock.patch.object(almacen, "DATA", d):
            rb = self.robot(noticias=[a])
            avisa = lambda: len(avisos.armar(rb, {"temas": [], "sugerencias": []}, [], {}, marketing.SENSIBLE.search))
            self.assertEqual(avisa(), 1)
            rb.noticias = [a, b]                # otro medio, mismo hecho
            self.assertEqual(avisa(), 1)
            rb.ahora += timedelta(days=4)       # días después, un hecho nuevo
            rb.noticias = [a, b, {**self.nota("Yariela García renuncia a Miss Cosmo Honduras", "D"), "fecha": rb.ahora.isoformat()}]
            self.assertEqual(avisa(), 2)

    def test_una_hora_antes_o_la_noche_anterior(self):
        ev = lambda c, tipo="evento": {"id": "e", "t": "Gala", "tipo": tipo, "conc": "mcosmo", "via": "mano", "d": c[:10], "h": c[:10], "cuando": c}
        self.assertEqual([x[2] for x in self.claves(self.robot(), fechas=[ev("2026-12-28T18:50:00+00:00")])], ["Gala de Miss Cosmo a las 15:50"])
        self.assertEqual(self.claves(self.robot(), fechas=[ev("2026-12-28T19:30:00+00:00")]), [])
        madrugada = ev("2026-12-29T08:00:00+00:00")     # 5:00 en Chile
        self.assertEqual(self.claves(self.robot(), fechas=[madrugada]), [])
        self.assertEqual(len(self.claves(self.robot(datetime(2026, 12, 29, 1, 10, tzinfo=timezone.utc)), fechas=[madrugada])), 1)

    def test_no_se_repite_y_de_noche_espera(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(almacen, "DATA", d), mock.patch.object(avisos.github, "api") as api:
            rb = self.robot(datetime(2026, 12, 29, 4, 0, tzinfo=timezone.utc), noticias=[self.nota("Destituida la reina de Miss Cosmo Perú", h=0)])
            nada = {"temas": [], "sugerencias": []}
            for _ in range(2):
                self.assertEqual(len(avisos.armar(rb, nada, [], {}, marketing.SENSIBLE.search)), 1)
            avisos.despachar(rb)
            api.assert_not_called()
            rb.ahora = datetime(2026, 12, 29, 11, 5, tzinfo=timezone.utc)
            avisos.despachar(rb)
            avisos.despachar(rb)
            self.assertEqual(api.call_count, 1)
            self.assertEqual(rb.est["avisos"]["pend"], [])

    def test_al_estrenar_no_suena_lo_viejo(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(almacen, "DATA", d):
            rb = self.robot(noticias=[self.nota("Destituida la reina de Miss Cosmo Perú")], est={})
            avisos.armar(rb, {"temas": [], "sugerencias": []}, [], {}, marketing.SENSIBLE.search)
            self.assertEqual(rb.est["avisos"]["pend"], [])
            rb.noticias.append(self.nota("Renuncia Miss Universe Colombia", "B"))
            avisos.armar(rb, {"temas": [], "sugerencias": []}, [], {}, marketing.SENSIBLE.search)
            self.assertEqual(len(rb.est["avisos"]["pend"]), 1)

    def test_cifrado_del_estandar(self):
        """Ejemplo del RFC 8291, sección 5."""
        c = avisos.cifrar(b"When I grow up, I want to be a watermelon", "BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4", "BTBZMqHH6r4Tts7J_aSIgg",
                          avisos._b("DGv6ra1nlYgDCS1FRnbzlw"), avisos._privada("yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw"))
        self.assertEqual(c[:86], avisos._b("DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A8"))
        self.assertEqual(c[86:], avisos._b("8pfeW0KbunFT06SuDKoJH9Ql87S1QUrdirN6GcG7sFz1y1sqLgVi1VhjVkHsUoEsbI_0LpXMuGvnzQ"))

    def test_sin_clave_no_falla_y_nunca_la_muestra(self):
        with mock.patch.dict(os.environ, {"AVISOS": ""}):
            self.assertEqual((avisos.main("a"), avisos.main("prueba")), (0, 1))
        with mock.patch.dict(os.environ, {"AVISOS": "no-es-una-clave"}), mock.patch("builtins.print") as p:
            self.assertEqual(avisos.main("prueba"), 1)
            self.assertNotIn("no-es-una-clave", str(p.call_args_list))


class Vencidas(unittest.TestCase):
    AHORA = datetime(2026, 12, 28, 18, 0, tzinfo=timezone.utc)

    def idea(self, i, tipo, horas, titulo=None, puesto="looks", ed="mcosmo-2026"):
        return {"id": i, "tipo": tipo, "puesto": puesto, "titulo": titulo or i, "hasta": (self.AHORA - timedelta(hours=horas)).isoformat(), "guion": "Hola. Sigue.", "ganchos": ["Hola.", "Otro"], "ed": ed, "puntos": 1, "posts": []}

    def test_dice_hasta_cuando_se_rescata(self):
        rb = mock.Mock(ahora=self.AHORA, eds={"mcosmo-2026": {"final": "2027-01-16"}, "x": {"final": "2026-12-27"}})
        v = {s["id"]: s for s in marketing.vencidas(rb, [self.idea("a", "looks", 5), self.idea("b", "previa", 5, puesto="calendario"), self.idea("c", "looks", 5, ed="x"), self.idea("viva", "looks", -3), self.idea("vieja", "ref", 24 * 9)], [], [])}
        self.assertEqual(set(v), {"a", "b", "c"})
        self.assertEqual(v["a"]["tarde"], (self.AHORA + timedelta(hours=37)).isoformat())
        self.assertTrue(v["a"]["guion"].startswith(v["a"]["ganchos"][0]))
        self.assertNotEqual(v["a"]["ganchos"][0], "Hola.")
        self.assertNotIn("tarde", v["b"])
        self.assertNotIn("tarde", v["c"])      # el concurso ya terminó
        otra = marketing.vencidas(rb, [], [self.idea("n", "looks", -9, "a")], list(v.values()))
        self.assertEqual({s["id"] for s in otra}, {"b", "c"})   # la misma idea volvió a estar vigente

    def test_cada_tipo_de_idea_tiene_su_criterio(self):
        fuente = Path(marketing.__file__).read_text("utf-8")
        claves = set(re.findall(r'self\.sumar\([^\n]*?f?"(\w+)\|', fuente))
        self.assertGreater(len(claves), 6)
        self.assertEqual(claves - set(marketing.RESCATE), set())


class Calendario(unittest.TestCase):
    def test_hora_de_chile(self):
        rb = mock.Mock(hoy=date(2026, 12, 28), ahora=datetime(2026, 12, 28, 18, tzinfo=timezone.utc), eds={"mcosmo-2026": {"concurso": "mcosmo", "nombre": "Miss Cosmo 2026", "sede": "Nha Trang, Vietnam", "final": "2027-01-16"}})
        ag = {"mcosmo-2026": {"zona": "Asia/Ho_Chi_Minh", "sin_fecha": ["Traje típico"], "agenda": [{"d": "2027-01-16", "h": "2027-01-16", "titulo": "Final", "tipo": "evento", "prueba": "final", "cuando": "2027-01-17T01:00:00+00:00", "via": "mano"}, {"d": "2027-01-05", "h": "2027-01-06", "titulo": "Desfile, gala; y más", "tipo": "evento", "via": "afiche"}]}}
        f = calendario.armar(rb, ag)
        x = {y["t"]: y for y in f}
        self.assertEqual((x["Final"]["d"], x["Final"]["tipo"]), ("2027-01-16", "final"))      # 22:00 en Chile
        d = x["Desfile, gala; y más"]
        self.assertEqual((d["d"], d["h"], d["noche"], "cuando" in d), ("2027-01-05", "2027-01-06", "10:00", False))
        self.assertFalse([y for y in f if y["t"].startswith("Final de Miss Cosmo")])      # no se repite por Chile
        t = calendario.ics(rb, f)
        self.assertIn("DTSTART:20270117T010000Z", t)
        self.assertIn("SUMMARY:Desfile\\, gala\\; y más", t)
        self.assertIn("DTEND;VALUE=DATE:20270107", t)
        self.assertLessEqual(max(len(l.encode()) for l in t.split("\r\n")), 75)
        self.assertEqual(calendario.pendientes(rb, ag)[0]["que"], ["Traje típico"])


if __name__ == "__main__":
    unittest.main()
