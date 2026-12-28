"""Pruebas sin internet: python -m unittest"""
import json
import os
import subprocess
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from crown import agenda, almacen, archivo, chile, github, historias, instagram, looks, marketing, mio, oficial, panel, red, wiki, texto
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
        self.assertEqual(sorted(subidas), ["f/mu-2026/x/a_1.jpg", "m/mu-2026/x/a_1.jpg"])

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


class Sugerencias(unittest.TestCase):
    """Chile y el equipo de marketing."""
    setUp, robot = Vuelta.setUp, Vuelta.robot

    def idear(self):
        self.rb.guardar()
        return almacen.leer("sugerencias.json")["sugerencias"]

    def noticia(self, i, titulo, medio, horas=5, **k):
        return {"id": f"n{i}", "titulo": titulo, "url": f"http://n/{i}", "medio": medio, "fecha": (AHORA - timedelta(hours=horas)).isoformat(), "idioma": "es", "temas": [], "ed": None, "quien": [], "visto": AHORA.isoformat(), **k}

    def test_los_videos_sin_fecha_estan_completos(self):
        d = json.loads(Path(almacen.RAIZ, "assets", "atemporales.json").read_text(encoding="utf-8"))
        vs, grupos = d["videos"], {g["id"] for g in d["grupos"]}
        self.assertEqual(len({v["id"] for v in vs}), len(vs))
        self.assertEqual(sorted(v["orden"] for v in vs if "orden" in v), list(range(1, 10)))
        for v in vs:
            with self.subTest(v["id"]):
                self.assertIn(v["grupo"], grupos)
                self.assertEqual(len(v["ganchos"]), 3)
                self.assertTrue(v["guion"].startswith("{gancho}") and v["guion"].count("{gancho}") == 1)
                self.assertRegex(v["guion"], r"[?]|otro video")   # siempre cierra invitando a comentar
                self.assertTrue(all(u.startswith("https://") for _, u in v["fuentes"]))

    def test_un_look_vence_el_mismo_dia_en_chile(self):
        f = lambda s: datetime.fromisoformat(s)
        self.assertEqual(marketing.mismo_dia(f("2026-12-27T15:00:00+00:00")), f("2026-12-28T02:59:00+00:00"))
        self.assertEqual(marketing.mismo_dia(f("2026-12-28T01:30:00+00:00")), f("2026-12-28T16:00:00+00:00"))  # apareció a las 22:30: hasta la 1 de la tarde siguiente

    def test_nada_vencido_y_todo_con_guion(self):
        for s in self.idear():
            self.assertGreater(datetime.fromisoformat(s["hasta"]), AHORA)
            self.assertNotIn("{", s["guion"])
            self.assertTrue(s["ganchos"] and s["por"] and s["guion"].count(s["ganchos"][0]))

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


if __name__ == "__main__":
    unittest.main()
