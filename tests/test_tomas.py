"""Pruebas del taller de tomas, sin internet. Las que miran video se saltan si no están las bibliotecas (requirements-tomas.txt)."""
import os
import shutil
import subprocess
import tempfile
import unittest
from datetime import datetime, timezone
from unittest import mock

from crown import github, red
from crown.tomas import fuentes, taller

try:
    import numpy as np
    from crown.tomas import corte, quien, ver
except ImportError:
    np = None

ED = {"id": "mcosmo-2026", "concurso": "mcosmo", "nombre": "Miss Cosmo 2026", "sede": "Nha Trang, Vietnam", "final": "2027-01-16"}


def cand(slug, pais, es):
    return {"id": "mcosmo-2026/" + slug, "slug": slug, "pais": pais, "es": es, "nombre": "Ana Paz", "edicion": "mcosmo-2026", "iso": ""}


CANDS = [cand("guinea", "Guinea", "Guinea"), cand("equatorial-guinea", "Equatorial Guinea", "Guinea Ecuatorial"), cand("united-states", "United States", "Estados Unidos"),
         cand("united-states-virgin-islands", "United States Virgin Islands", "Islas Vírgenes de EE. UU."), cand("chile", "Chile", "Chile"), cand("china", "China", "China"), cand("colombia", "Colombia", "Colombia"),
         cand("turkey", "Turkey", "Turquía"), cand("slovakia", "Slovakia", "Eslovaquia"), cand("great-britain", "Great Britain", "Gran Bretaña")]


class Cola(unittest.TestCase):
    def post(self, i, texto, quien=("mcosmo-2026/chile",), **k):
        return {"id": i, "red": "tiktok", "rol": "oficial", "de": "misscosmo.unimedia", "tipo": "video", "ed": "mcosmo-2026", "quien": list(quien), "texto": texto, "fecha": "2026-12-28T13:00:00+00:00", "url": "u" + i, "dur": 50, "media": [{"t": "video"}], **k}

    def rb(self, *ps):
        return mock.Mock(posts={p["id"]: p for p in ps}, eds={"mcosmo-2026": ED}, vigentes=lambda: ["mcosmo-2026"])

    def test_solo_piezas_de_una_candidata_en_una_prueba(self):
        t = "Miss Cosmo Chile 2026 - Ana Paz | The Sashing Ceremony"
        rb = self.rb(self.post("si", t), self.post("dos", t, ("mcosmo-2026/chile", "mcosmo-2026/china")), self.post("nadie", t, ()), self.post("suya", t, rol="candidata"), self.post("hecha", t), self.post("corta", t, dur=4),
                     self.post("intro", "Introduction video Ana Paz, sashing ceremony soon"), self.post("sinprueba", "Ana Paz is here"), self.post("ig", t, red="instagram"), self.post("ig2", t, red="instagram", media=[{"t": "video", "v": "tag/x.mp4"}]),
                     self.post("foto", t, media=[{"t": "foto"}]))
        with mock.patch.object(fuentes.agenda, "anunciadas", return_value={}):
            c = {x["id"]: x for x in fuentes.cola(rb, {"hecha": 4})}
        self.assertEqual(set(c), {"si", "ig2"})
        self.assertEqual((c["si"]["cand"], c["si"]["prueba"], c["ig2"]["v"]), ("mcosmo-2026/chile", "bienvenida", "tag/x.mp4"))

    def test_transmisiones(self):
        y = lambda i, t, **k: self.post(i, t, (), red="youtube", **k)
        with mock.patch.object(fuentes.agenda, "anunciadas", return_value={}):
            t = fuentes.transmisiones(self.rb(y("a", "LIVE | SASHING CEREMONY OF MISS COSMO 2026\nBest of Vietnam"), y("b", "Highlight | Sashing Ceremony Live"), y("c", "Gala tips")))
        self.assertEqual([(x["id"], x["prueba"]) for x in t], [("a", "bienvenida")])

    def test_el_robot_avisa_al_taller_una_sola_vez(self):
        rb = self.rb(self.post("si", "Miss Cosmo Chile 2026 | The Sashing Ceremony"))
        rb.ahora, rb.publicar = datetime(2026, 12, 28, tzinfo=timezone.utc), True
        for corriendo, veces in ((0, 1), (1, 0)):
            pedidos = []
            with mock.patch.object(fuentes.agenda, "anunciadas", return_value={}), mock.patch.object(fuentes.github, "leer_media", return_value={"hechas": {}, "eds": {"mcosmo-2026": 3}}), mock.patch.object(fuentes.almacen, "guardar") as g, \
                 mock.patch.object(fuentes.github, "api", side_effect=lambda r, *a: pedidos.append(r) or {"total_count": corriendo}):
                fuentes.etapa(rb)
            self.assertEqual(sum("dispatches" in r for r in pedidos), veces)
            self.assertEqual((len(g.call_args.args[1]["cola"]), g.call_args.args[1]["eds"]), (1, {"mcosmo-2026": 3}))

    def test_sin_estado_todavia(self):
        with mock.patch.object(github, "api", side_effect=red.ErrorHTTP(404, "")):
            self.assertIsNone(github.leer_media("tomas/estado.json"))
        with mock.patch.object(github, "api", side_effect=[[{"name": "otro", "sha": "0"}, {"name": "estado.json", "sha": "1"}], {"content": "eyJhIjoxfQ==\n"}]) as a:
            self.assertEqual(github.leer_media("tomas/estado.json"), {"a": 1})
            self.assertEqual(a.call_args.args, ("git/blobs/1",))


class Pedidos(unittest.TestCase):
    def issue(self, titulo, cuerpo="", quien="OWNER"):
        return {"number": 7, "title": titulo, "body": cuerpo, "author_association": quien}

    def correr(self, *issues):
        rb, mesa = mock.Mock(eds={"mcosmo-2026": ED}, cands={"mcosmo-2026": CANDS}, por_id={c["id"]: c for c in CANDS}), mock.Mock()
        with mock.patch.object(taller.github, "api", side_effect=lambda r, *a: list(issues) if r.startswith("issues?") else None), mock.patch.object(taller.github, "cerrar_issue") as cerrar, mock.patch.object(taller, "una_transmision") as tr:
            mesa.indice.return_value = {"items": []}
            taller.pedidos(rb, mesa, None)
        return mesa, cerrar, tr

    def test_corregir_y_descartar(self):
        mesa, cerrar, _ = self.correr(self.issue("toma mcosmo-2026 tt_1 mcosmo-2026/chile"), self.issue("toma mcosmo-2026 tt_2 -"))
        self.assertEqual([c.args for c in mesa.corregir.call_args_list], [("mcosmo-2026", "tt_1", "mcosmo-2026/chile"), ("mcosmo-2026", "tt_2", None)])
        self.assertEqual(cerrar.call_count, 2)

    def test_ajenos_o_mal_escritos_no_hacen_nada(self):
        mesa, cerrar, tr = self.correr(self.issue("toma mcosmo-2026 tt_1 mcosmo-2026/chile", quien="NONE"), self.issue("toma mcosmo-2026 tt_1 mcosmo-2026/marte"), self.issue("transmision mcosmo-2026 bano", "sin enlace"), self.issue("transmision mcosmo-2026 bano", "https://x.y/z", "NONE"))
        self.assertFalse(mesa.corregir.called or cerrar.called or tr.called)

    def test_transmision(self):
        _, cerrar, tr = self.correr(self.issue("transmision mcosmo-2026 bano", "https://drive.google.com/file/d/abc/view\n\nToca Create"))
        self.assertEqual(tr.call_args.args[3:6], ("https://drive.google.com/file/d/abc/view", "mcosmo-2026", "bano"))
        self.assertTrue(cerrar.called)

    def test_corregir_cambia_el_indice(self):
        m = taller.Mesa(False)
        m.indices["e"] = {"ed": "e", "items": [{"id": "a", "cand": None, "sugerida": "e/x"}, {"id": "b", "cand": "e/x"}]}
        self.assertTrue(m.corregir("e", "a", "e/y") and m.corregir("e", "b", None))
        self.assertFalse(m.corregir("e", "zz", None))
        a, b = m.indices["e"]["items"]
        self.assertEqual((a["cand"], a["sugerida"], b["descartada"]), ("e/y", None, True))


@unittest.skipIf(np is None, "faltan opencv y numpy")
class Quien(unittest.TestCase):
    def test_leer_paises(self):
        p = quien.Paises(CANDS)
        f = lambda *t: [i.split("/")[1] for i in p.leer([(x, .9, None) for x in t])]
        self.assertEqual(f("MISS COSMO 2026", "COLOMBIA"), ["colombia"])
        self.assertEqual(f("COLOMBlA"), ["colombia"])                       # letra confundida
        self.assertEqual(f("EQUATORIAL GUINEA"), ["equatorial-guinea"])     # no es Guinea
        self.assertEqual(f("EQUATORIAL", "GUINEA"), ["equatorial-guinea"])  # en dos líneas
        self.assertEqual(f("GUINEA"), ["guinea"])
        self.assertEqual(f("USA"), ["united-states"])
        self.assertEqual(f("UNITED STATES"), ["united-states"])
        self.assertEqual(f("UNITED STATES VIRGIN ISLANDS"), ["united-states-virgin-islands"])
        self.assertEqual(f("TÜRKIYE"), ["turkey"])
        self.assertEqual(f("SLOVAK"), ["slovakia"])
        for nada in ("COSMO", "CHI", "UNIMEDIA", "SASHING CEREMONY", "NESTLE"):
            self.assertEqual(f(nada), [], nada)
        self.assertEqual(p.leer([("CHILE", .4, None)]), {})                 # lectura mala

    def v(self, *x):   # lo que falta para largo 1 va en una dimensión propia: no se parece a nadie más
        a, self.n = np.zeros(40), getattr(self, "n", 9) + 1
        for i, w in x:
            a[i] = w
        a[self.n] = max(0, 1 - (a ** 2).sum()) ** .5
        return a

    def noche(self, *xs):
        """xs: (segundo, huella, banda, pantalla)"""
        g = {"a": np.array([self.v((0, 1))]), "b": np.array([self.v((1, 1))]), "c": np.array([self.v((2, 1))]), "sinfoto": None}
        return quien.asignar([{"t": x[0], "huella": x[1]} for x in xs], g, [(*x[2:], None, None)[:2] for x in xs])

    def test_asignar_lo_seguro_y_lo_dudoso(self):
        r = self.noche((0, self.v((0, .8))), (5, self.v((0, .47))), (500, self.v((0, .3))), (600, self.v((1, .52), (0, .5))), (700, self.v((3, .9)), "sinfoto"), (800, self.v((4, .5))), (900, self.v((1, .1)), None, "b"))
        self.assertEqual([x[0] for x in r], ["a", "a", None, None, "sinfoto", None, None])
        self.assertEqual(r[1][2], "cara y continuidad")   # poco parecida, pero segundos después de una segura
        self.assertEqual(self.noche((0, self.v((0, .4)), "a"))[0], ("a", .99, "banda y cara"))
        self.assertEqual(self.noche((0, self.v((0, .4)), None, "a"))[0], ("a", .9, "pantalla y cara"))
        self.assertEqual(self.noche(), [])

    def test_dos_a_la_vez_no_son_la_misma(self):
        g, ps = {"a": np.array([self.v((0, 1))])}, [{"t": 0, "ini": 0, "fin": 9, "huella": self.v((0, .8))}, {"t": 5, "ini": 4, "fin": 6, "huella": self.v((0, .47))}]
        self.assertEqual([x[0] for x in quien.asignar(ps, g, [(None, None)] * 2)], ["a", None])

    def test_quien_entrega_las_bandas_no_es_candidata(self):
        r = self.noche(*[(i * 100, self.v((5, .95), (0, .2)), b, b) for i, b in enumerate(["a", "b", "c", None, None])], (510, self.v((0, .8)), "a"))
        self.assertEqual([x[0] for x in r[3:]], [None, None, "a"])

    def test_lee_solo_lo_necesario(self):
        h, o = self.v((0, .95)), self.v((1, .95))
        ps = [{"t": i * 10, "huella": h, "peso": i} for i in range(12)] + [{"t": 500, "huella": o, "peso": 1}]
        self.assertEqual(quien.por_leer(ps), [7, 8, 9, 10, 11, 12])
        self.assertEqual(quien.por_leer([]), [])

    def test_dos_personas_distintas_no_son_la_misma_candidata(self):
        r = self.noche((0, self.v((0, .7)), "a"), (300, self.v((0, .5), (6, .8))))
        self.assertEqual([x[0] for x in r], ["a", "a"])
        x, y = self.v((0, .75), (6, .66)), self.v((0, .55), (6, -.83))
        self.assertEqual([z[0] for z in self.noche((0, x, "a"), (300, y))], ["a", None])

    def test_confirmar(self):
        c = taller.confirmar
        self.assertEqual(c("a", .7, ("b", .3), ["a"], [])[::2], (.99, None))
        self.assertEqual(c("a", .7, ("b", .3), [], [])[0], .97)
        self.assertEqual(c("a", 0, ("b", .3), ["a"], [])[0], .95)      # sin foto oficial, pero con banda
        self.assertEqual(c("a", .1, ("b", .6), [], [])[::2], (None, "b"))
        self.assertEqual(c("a", .1, ("b", .2), ["b", "b"], [])[::2], (None, "b"))
        self.assertEqual(c("a", .1, ("b", .2), [], [])[::2], (None, "a"))


@unittest.skipIf(np is None or not shutil.which("ffmpeg"), "faltan opencv o ffmpeg")
class Corte(unittest.TestCase):
    """Una "persona" que cruza un video horizontal de dos planos."""
    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.mkdtemp()
        cls.f = os.path.join(cls.d, "a.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=960x540:r=30:d=8", "-f", "lavfi", "-i", "color=c=navy:s=960x540:r=30:d=8", "-f", "lavfi", "-i", "sine=d=16", "-filter_complex", "[0][1]concat=n=2:v=1[v]", "-map", "[v]", "-map", "2:a", "-pix_fmt", "yuv420p", cls.f], check=True)
        cls.m = ver.medidas(cls.f)
        pts = [(i / 4, 200 + i * 15, 150 + (i % 2) * 6, 40, 50, .9, 300, .9) for i in range(1, 31)]
        cls.p = [{"ini": 0, "fin": 8, "pistas": [{"puntos": pts, "huella": None}]}]
        cls.s = [(cls.p[0], cls.p[0]["pistas"][0])]

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d)

    def test_medidas_y_corte_de_camara(self):
        self.assertEqual((self.m["w"], self.m["h"], round(self.m["dur"])), (960, 540, 16))
        ojo = mock.Mock(caras=lambda im: [])
        self.assertEqual([(round(p["ini"]), round(p["fin"])) for p in ver.mirar(ojo, self.f, self.m, 4)], [(0, 8), (8, 16)])

    def test_letrero(self):
        r = np.random.default_rng(1)
        a, b = (r.uniform(0, 255, (128, 72)).astype(np.float32) for _ in "ab")
        self.assertIsNone(ver.letrero(a, b))
        self.assertIsNone(ver.letrero(a, a))
        b[96:116] = a[96:116]
        self.assertEqual(ver.letrero(a, b), .75)
        sin = max(v["nota"] for v in corte.ventanas(self.p, self.s, self.m, 4))
        p = [{**self.p[0], "letreros": [(i / 4, 300) for i in range(32)]}]
        self.assertLess(max([v["nota"] for v in corte.ventanas(p, [(p[0], self.s[0][1])], self.m, 4)], default=0), sin)

    def test_ventanas_dentro_del_plano_y_sin_pisarse(self):
        vs = corte.ventanas(self.p, self.s, self.m, 4, por_tipo=2)
        self.assertGreaterEqual(len(vs), 2)
        o = sorted((v["a"], v["b"]) for v in vs)
        self.assertTrue(all(a[1] < b[0] for a, b in zip(o, o[1:])) and o[0][0] >= .3 and o[-1][1] <= 7.7)
        a, b = o[0]
        self.assertFalse([v for v in corte.ventanas(self.p, self.s, self.m, 4, [(a, b)]) if v["a"] < b and v["b"] > a])

    def test_el_recorte_sigue_a_la_persona_sin_temblar(self):
        v = {"tipo": "medio", "a": 1, "b": 5, "alto": 400}
        ts, x, y, an, al = corte.camino(self.p, self.s, self.m, v)
        self.assertAlmostEqual(an / al, 9 / 16, 3)
        cara = np.interp(ts, [c[0] for c in self.p[0]["pistas"][0]["puntos"]], [c[1] for c in self.p[0]["pistas"][0]["puntos"]])
        self.assertTrue(((cara - x) / an > .25).all() and ((cara - x) / an < .7).all())   # siempre dentro
        self.assertLess(np.abs(np.diff(y)).max(), .5)
        self.assertTrue((x >= 0).all() and (x + an <= 960).all() and (y >= 0).all() and (y + al <= 540).all())

    def test_exporta_vertical_y_rechaza_cortes_escondidos(self):
        f = os.path.join(self.d, "o.mp4")
        self.assertTrue(corte.exportar(self.f, self.m, self.p, self.s, {"tipo": "medio", "a": 2, "b": 3.5, "alto": 400}, f, f + ".jpg"))
        m = ver.medidas(f)
        self.assertEqual((m["w"], m["h"], round(m["fps"])), (1080, 1920, 30))
        self.assertAlmostEqual(m["dur"], 1.5, 1)
        self.assertTrue(os.path.getsize(f + ".jpg"))
        self.assertFalse(corte.exportar(self.f, self.m, self.p, self.s, {"tipo": "medio", "a": 7.4, "b": 8.6, "alto": 400}, f))


if __name__ == "__main__":
    unittest.main()
