"""Una vuelta completa del robot. Cada etapa falla por separado: si una fuente cae, las demás siguen y queda anotado.

Archivos (en CROWN_DATA):
  candidatas.json      {edición: [candidata]}             lista maestra con ficha, redes y fotos
  posts/AAAA-MM.json   {id: publicación}                  todo lo publicado, por mes
  noticias.json        [noticia]
  noticias_chile.json  [noticia]                         titulares de los nacionales chilenos
  mio.json             la cuenta propia: seguidores y videos, con su historia (la lee el panel tal cual)
  estado.json          memoria del robot (cuándo leyó qué, cuentas probadas, releases)
Lo que lee el panel lo arma `panel.py` a partir de esto."""
import re
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

from . import agenda, almacen, archivo, avisos, chile, espacio, github, historias, instagram, looks, marketing, mio, oficial, otras, panel, wiki, wikidata
from .tomas import fuentes as tomas
from .red import limpiar
from .texto import PROMO, categorias, de_certamen, norm, paises_por_bandera, patron_nombre, patron_titulo

CONFIANZA = {"mano": 5, "oficial": 4, "wikidata": 3, "etiquetada": 3, "api": 2, "mencionada": 1}


REGLAS = 2  # subir al cambiar quien_sale: reasigna una vez todo lo oficial ya guardado


class Robot:
    def __init__(self, publicar=True, ahora=None):
        self.ahora = ahora or datetime.now(timezone.utc)
        self.hoy = self.ahora.date()
        self.publicar = publicar
        self.conc = {c["id"]: c for c in almacen.config("concursos.json")["concursos"]}
        self.aj = almacen.config("ajustes.json")
        self.est = almacen.leer("estado.json", {})
        for k in ("cuentas", "probadas", "hechas", "releases", "fotos_mal"):
            self.est.setdefault(k, {})
        self.cands = almacen.leer("candidatas.json", {})
        self.eds = {e["id"]: e for e in almacen.leer("ediciones.json", [])}
        self.noticias = almacen.leer("noticias.json", [])
        self.chile = almacen.leer("noticias_chile.json", [])
        self.posts = {}
        for mes in self.est.get("meses", []):
            self.posts.update(almacen.leer(f"posts/{mes}.json", {}))
        self.informe = []
        self.ig = instagram.Cliente(self.aj["ig_llamadas_por_vuelta"], self.aj["ig_uso_maximo_pct"])
        self.indexar()

    # -------------------------------------------------------------- utilidades
    def en_concentracion(self, ed):
        return -2 <= self.dias(ed) <= looks.DURACION.get(self.eds[ed]["concurso"], 18) + 2

    def indexar(self):
        self.por_id = {c["id"]: c for l in self.cands.values() for c in l}
        for e in self.eds.values():
            e["prioridad"], e["seguir"] = self.conc[e["concurso"]]["prioridad"], self.aj["seguir_tras_final_dias"]

    def dias(self, ed):
        """Días que faltan para la final (negativo si ya pasó). Sin fecha: se asume lejana."""
        f = self.eds[ed].get("final")
        return (date.fromisoformat(f) - self.hoy).days if f else 200

    def vigentes(self):
        """Ediciones que se siguen, de la más urgente a la menos."""
        v = [e for e in self.eds if self.dias(e) >= -self.aj["seguir_tras_final_dias"] and self.cands.get(e)]
        return sorted(v, key=lambda e: (abs(self.dias(e)), self.eds[e]["prioridad"]))

    def toca(self, clave, horas):
        """True si pasaron `horas` desde la última vez que salió bien."""
        ult = self.est["hechas"].get(clave)
        return not ult or self.ahora - datetime.fromisoformat(ult) >= timedelta(hours=horas)

    def hecha(self, clave):
        self.est["hechas"][clave] = self.ahora.isoformat()

    def nota(self, fuente, ok, n=0, detalle=None):
        self.informe.append({"fuente": fuente, "ok": bool(ok), "n": n, "detalle": limpiar(detalle)[:240] if detalle else None})

    def etapa(self, nombre, f):
        t = time.monotonic()
        try:
            f()
        except Exception as e:
            self.nota(nombre, False, detalle=f"{type(e).__name__}: {e}")
            print(limpiar(traceback.format_exc()))
        print(f"  {nombre}: {time.monotonic() - t:.0f}s", flush=True)

    # -------------------------------------------------------------- 1. candidatas
    def candidatas(self):
        """Pregunta qué páginas cambiaron (un pedido) y baja solo esas."""
        pags, vistas = wiki.paginas(list(self.conc.values()), self.hoy), self.est.setdefault("wiki", {})
        cambiadas = {t: v for t, v in wiki.versiones(list(pags)).items() if t in pags and (vistas.get(t) != v or "agenda" not in self.eds.get("{0[id]}-{1}".format(*pags[t]), {"agenda": 0}))}
        nuevas = leidas = 0
        fallo = None
        for t, v in cambiadas.items():
            try:
                e, lista = wiki.leer(*pags[t], wiki.bajar(t))
            except Exception as x:
                fallo = x
                if getattr(x, "codigo", 0) == 429:  # pide pausa: el resto queda para la próxima vuelta
                    break
                continue
            leidas += 1
            vistas[t] = v
            n = self.unir_lista(e, lista)
            nuevas += n
            if n:  # hay alguien nueva: se buscan sus redes y su foto en esta misma vuelta
                for k in ("wikidata", "ficha:" + e["id"]):
                    self.est["hechas"].pop(k, None)
        self.indexar()
        self.nota("Wikipedia · candidatas, fechas y resultados", leidas == len(cambiadas), len(self.por_id),
                  f"{leidas} de {len(cambiadas)} páginas con cambios · {nuevas} candidatas nuevas o reemplazadas" + (f" · {fallo}" if fallo else ""))

    def unir_lista(self, e, lista):
        antes, nuevas = {c["id"]: c for c in self.cands.get(e["id"], [])}, 0
        if len(antes) >= 5 and len(lista) < 0.6 * len(antes):  # vandalismo o cambio de formato en Wikipedia
            self.nota(f"Candidatas · {e['nombre']}", False, len(lista), f"la página bajó de {len(antes)} a {len(lista)}: se conserva la lista anterior")
            return 0
        for c in lista:
            a = antes.get(c["id"])
            if a and oficial.misma_persona(a["nombre"], c["nombre"]):
                for k in ("redes", "fotos", "oficial", "alto", "ocupacion", "idiomas", "bio", "perfil", "wm", "vista"):
                    if k in a:
                        c[k] = a[k]
            else:  # nueva, o reemplazo de la representante: empieza sin redes ni fotos de la anterior
                c["vista"] = self.ahora.isoformat()
                nuevas += 1
                if a:
                    self.est["probadas"].pop(c["id"], None)
        self.eds[e["id"]], self.cands[e["id"]] = e, lista
        return nuevas

    # -------------------------------------------------------------- 2. fichas oficiales
    def oficiales(self):
        for e in self.vigentes():
            lector = self.conc[self.eds[e]["concurso"]].get("oficial")
            cs = self.cands[e]
            faltan = sum("oficial" not in c for c in cs)
            if not lector or not self.toca("ficha:" + e, 12 if faltan and self.dias(e) > -30 else 96):
                continue
            try:
                fichas = oficial.LECTORES[lector](self.eds[e]["anio"], cs)
            except Exception as x:
                pronto = getattr(x, "codigo", 0) == 404
                if pronto:
                    self.hecha("ficha:" + e)
                self.nota(f"Fotos oficiales · {self.eds[e]['nombre']}", pronto, detalle="la web oficial aún no publica esta edición" if pronto else x)
                continue
            n, fuera = oficial.cruzar(cs, fichas)
            for c in cs:
                f = c.get("oficial") or {}
                for k in ("alto", "ocupacion", "idiomas", "bio"):
                    if f.get(k):
                        c[k] = f[k]
                if f.get("instagram"):
                    self.poner_red(c, "instagram", f["instagram"], "oficial")
            self.hecha("ficha:" + e)
            self.nota(f"Fotos oficiales · {self.eds[e]['nombre']}", True, n, f"{n} de {len(cs)} candidatas" + (f" · a revisar: {'; '.join(fuera[:4])}" if fuera else ""))

    # -------------------------------------------------------------- 3. redes
    def poner_red(self, c, red_, usuario, conf, **extra):
        r = c.setdefault("redes", {})
        act = r.get(red_)
        if act and act.get("u") == usuario:
            if CONFIANZA[conf] > CONFIANZA[act["conf"]]:
                act["conf"] = conf
            act.update(extra)
        elif not act or CONFIANZA[conf] > CONFIANZA[act["conf"]]:
            if usuario in r.get("no", []) and conf != "mano":
                return
            r[red_] = {"u": usuario, "conf": conf, **extra}

    def quitar_red(self, c, red_):
        r = c.setdefault("redes", {})
        if red_ in r:
            r.setdefault("no", []).append(r.pop(red_)["u"])

    def redes_wikidata(self):
        if not self.toca("wikidata", 24):
            return
        quien = {}
        for e in self.vigentes():
            for c in self.cands[e]:
                if c.get("wp"):
                    quien.setdefault(c["wp"], []).append(c)
        n = 0
        for t, d in wikidata.redes(quien).items():
            for c in quien.get(t, []):
                for k in ("instagram", "tiktok"):
                    if d.get(k):
                        self.poner_red(c, k, d[k].lower(), "wikidata")
                        n += 1
                for k in ("youtube", "x"):
                    if d.get(k):
                        c.setdefault("redes", {})[k] = {"u": d[k], "conf": "wikidata"}
                if d.get("alto"):
                    c.setdefault("alto", d["alto"])
                if d.get("foto"):
                    c["wm"] = d["foto"].replace("http://", "https://") + "?width=1200"
        self.hecha("wikidata")
        self.nota("Wikidata · redes verificadas", True, n, f"{len(quien)} candidatas con artículo propio")

    def redes_a_mano(self):
        pedidos = [(None, i, r, u) for i, x in almacen.config("cuentas.json")["cuentas"].items() for r, u in x.items()]
        if self.publicar:
            try:
                pedidos += github.correcciones()
            except Exception as x:
                self.nota("Correcciones enviadas desde el panel", False, detalle=x)
        n = 0
        for num, i, r, u in pedidos:
            c = self.por_id.get(i)
            if c:
                if u:
                    self.poner_red(c, r, u.lower().lstrip("@"), "mano")
                    c["redes"][r] = {**c["redes"][r], "u": u.lower().lstrip("@")}
                    if u in c["redes"].get("no", []):
                        c["redes"]["no"].remove(u)
                    self.est["cuentas"].get(u, {}).pop("fallos", None)
                elif r in c.get("redes", {}):
                    self.quitar_red(c, r)
                n += 1
            if num:
                github.cerrar_issue(num)
        if n:
            self.nota("Correcciones a mano", True, n)

    def etiquetas(self):
        """Las cuentas oficiales escriben el usuario de cada una junto a su nombre: se conecta sin gastar cupo."""
        n = 0
        for p in self.posts.values():
            if p["red"] != "instagram" or p.get("rol") not in ("oficial", "organizacion"):
                continue
            for i in p["quien"]:
                c = self.por_id.get(i)
                if c and (c.get("redes") or {}).get("instagram", {}).get("conf", "mencionada") == "mencionada":
                    u = instagram.etiquetada(c, p["texto"])
                    if u and u not in (c.get("redes") or {}).get("no", []):
                        self.poner_red(c, "instagram", u, "etiquetada")
                        n += 1
        if n:
            self.nota("Instagram · etiquetadas por la cuenta oficial", True, n)

    def cuentas(self):
        """Tabla de cuentas a leer: oficiales, organizaciones nacionales y candidatas con Instagram encontrado."""
        nueva, vig = {}, set(self.vigentes())
        for e in self.vigentes():
            u = self.conc[self.eds[e]["concurso"]].get("ig")
            if u:
                nueva.setdefault(u, {"tipo": "oficial", "ediciones": [], "ids": []})["ediciones"].append(e)
        for u, dest in self.est.get("organizaciones", {}).items():  # "mu/chile"
            conc, pais = dest.split("/")
            ids = [f"{e}/{pais}" for e in vig if self.eds[e]["concurso"] == conc and f"{e}/{pais}" in self.por_id]
            if ids:
                nueva.setdefault(u, {"tipo": "organizacion", "ediciones": [i.split("/")[0] for i in ids], "ids": ids})
        for c in self.por_id.values():
            r = (c.get("redes") or {}).get("instagram")
            if r and c["edicion"] in vig and r["conf"] != "mencionada" and nueva.get(r["u"], {}).get("tipo") != "oficial":
                x = nueva.get(r["u"])
                if not x or x["tipo"] != "candidata":
                    x = nueva[r["u"]] = {"tipo": "candidata", "ediciones": [], "ids": []}
                x["ediciones"].append(c["edicion"])
                x["ids"].append(c["id"])
        viejas = self.est["cuentas"]
        self.est["cuentas"] = {u: {**{k: v for k, v in viejas.get(u, {}).items() if k not in ("tipo", "ediciones", "ids")}, **x} for u, x in nueva.items()}

    # -------------------------------------------------------------- 4. publicaciones
    def patrones(self):
        if not hasattr(self, "_pat"):
            self._pat = {}
            for e in self.vigentes():
                for c in self.cands[e]:
                    u = (c.get("redes") or {}).get("instagram", {}).get("u")
                    self._pat.setdefault(self.eds[e]["concurso"], []).append((c, patron_nombre(c["nombre"]), patron_titulo(c), u))
        return self._pat

    def edicion_de(self, conc, fecha):
        """Edición a la que corresponde una publicación oficial: la próxima final, con 45 días de cola tras cada una."""
        d = date.fromisoformat(fecha[:10])
        cand = [e for e in self.eds if self.eds[e]["concurso"] == conc and self.cands.get(e)]
        cand.sort(key=lambda e: self.eds[e]["final"] or f"{self.eds[e]['anio']}-12-31")
        return next((e for e in cand if date.fromisoformat(self.eds[e]["final"] or f"{self.eds[e]['anio']}-12-31") + timedelta(days=45) >= d), cand[-1] if cand else None)

    def quien_sale(self, p, conc):
        t, hallada = norm(p["texto"]), []
        for c, rn, rt, u in self.patrones().get(conc, []):
            if (rn and rn.search(t)) or (u and len(u) > 5 and u in t) or (c["edicion"] == p.get("ed") and rt and rt.search(t)):
                hallada.append(c["id"])
        if not hallada and p.get("rol") == "oficial" and p.get("ed") in self.cands:  # "National Costume Show · Spain 🇪🇸"
            isos = paises_por_bandera(p["texto"], looks.anfitrion(self.eds[p["ed"]]))
            if 1 <= len(isos) <= 6:
                hallada = [c["id"] for i in isos for c in self.cands[p["ed"]] if c["iso"] == i]
        return hallada[:12]

    def reatribuir(self):
        """Cuando mejoran las reglas para reconocer a cada una, se aplican una vez a lo ya guardado."""
        if self.est.get("reglas") == REGLAS:
            return
        for p in self.posts.values():
            if p.get("rol") == "oficial" and p.get("ed") in self.cands:
                p["quien"] = self.quien_sale(p, self.eds[p["ed"]]["concurso"])
        self.est["reglas"] = REGLAS

    def sumar(self, p, tipo, ids=(), conc=None):
        """Agrega o refresca una publicación. Devuelve True si es nueva."""
        p["rol"], p["ed"] = tipo, ids[0].split("/")[0] if ids else self.edicion_de(conc, p["fecha"]) if conc else None
        p["quien"] = list(ids) if tipo == "candidata" else sorted(set(ids) | set(self.quien_sale(p, conc)))
        p["cats"] = categorias(p["texto"])
        if PROMO.search(p["texto"]):
            p["promo"] = True
        v = self.posts.get(p["id"])
        if v:
            for k in ("likes", "coment", "vistas"):
                if p.get(k) is not None:
                    v[k] = p[k]
            v.update(quien=p["quien"], ed=p["ed"], rol=p["rol"], cats=p["cats"], texto=p["texto"])
            if len(v["media"]) == len(p["media"]):  # enlaces frescos para lo que quedó sin archivar
                for a, b in zip(v["media"], p["media"]):
                    a.update({k: b[k] for k in ("src", "src_mini") if k in b and (b[k] or not a.get(k))})
            else:
                v["media"] = p["media"]
            return False
        p["visto"] = self.ahora.isoformat()
        self.posts[p["id"]] = p
        return True

    def leer_cuenta(self, u):
        x = self.est["cuentas"][u]
        # primera lectura: más historia; después basta con lo último
        d = self.ig.perfil(u, 50 if not x.get("leida") else 15)
        x.update(leida=self.ahora.isoformat(), seguidores=d.get("followers_count"), nombre=d.get("name"), pub=d.get("media_count"))
        x.pop("fallos", None)
        x.pop("error", None)
        n = self.sumar_pagina(u, x, d)
        n += self.retroceder(u, x, d)
        for i in x["ids"] if x["tipo"] == "candidata" else ():
            self.por_id[i]["perfil"] = {"bio": (d.get("biography") or "")[:400], "web": d.get("website"), "seguidores": d.get("followers_count"), "foto_src": d.get("profile_picture_url")}
        return n

    def sumar_pagina(self, u, x, d):
        conc, n = self.eds[x["ediciones"][0]]["concurso"], 0
        corte = (self.ahora - timedelta(days=self.aj["guardar_publicaciones_dias"])).isoformat()
        for m in (d.get("media") or {}).get("data", []):
            p = instagram.a_post(m, u)
            if p and p["fecha"] >= corte:
                n += self.sumar(p, x["tipo"], x["ids"], conc)
                x["ultimo_post"] = max(x.get("ultimo_post", ""), p["fecha"][:10])
        return n

    def retroceder(self, u, x, d):
        """Una página más atrás por lectura, hasta cubrir la concentración completa y las fotos que nunca se guardaron."""
        if x.get("completa"):
            return 0
        desde = [p["fecha"][:10] for p in self.posts.values() if p["de"] == u and p["red"] == "instagram" and any(not m.get("f") and not m.get("z") and "src_mini" not in m for m in p["media"])]
        for e in x["ediciones"]:
            i, _ = looks.inicio(self.eds[e], [], "UTC")
            if i and i <= self.hoy:
                desde.append(i.isoformat())
        meta = max(min(desde, default="9"), (self.hoy - timedelta(days=self.aj["archivar_foto_dias"])).isoformat())
        def fondo(pag):
            datos = (pag.get("media") or {}).get("data", [])
            return min((m["timestamp"][:10] for m in datos), default="0"), ((pag["media"].get("paging") or {}).get("cursors") or {}).get("after") if datos else None
        viejo, cursor = fondo(d)
        if x.get("cursor"):
            viejo, cursor = "9", x["cursor"]
        if not cursor or viejo < meta:
            x["completa"] = True
            return 0
        if self.ig.quedan <= 0 or self.ig.uso >= self.ig.uso_maximo:
            return 0
        try:
            pag = self.ig.perfil(u, 50, cursor)
        except instagram.SinCupo:
            return 0
        except Exception as e:  # lo reciente ya se leyó bien: la cuenta no se marca como caída
            x.pop("cursor", None)
            x["completa"] = True
            self.nota("Instagram · publicaciones antiguas", False, detalle=f"@{u}: {e}")
            return 0
        n = self.sumar_pagina(u, x, pag)
        viejo, sigue = fondo(pag)
        if sigue and viejo >= meta:
            x["cursor"] = sigue
        else:
            x["completa"] = True
            x.pop("cursor", None)
        return n

    def instagram(self):
        if not self.ig.listo:
            return self.nota("Instagram · API oficial", False, detalle="faltan los secretos IG_TOKEN e IG_USER_ID")
        cola = instagram.agenda(self.est["cuentas"], self.eds, self.ahora)
        activas = [e for e in self.vigentes() if self.dias(e) is not None and -4 <= self.dias(e) <= 25]
        urgente = [u for u in cola if set(self.est["cuentas"][u]["ediciones"]) & set(activas)]
        r = {"leidas": 0, "nuevas": 0, "corte": None, "hallados": 0, "probados": 0}
        # 1. la concentración en curso: leer lo que publican y encontrar a las que faltan
        self.leer_cola(urgente, r, 8)
        self.descubrir(activas, r, 8)
        # 2. el resto, dejando siempre cupo para que la próxima vuelta alcance a la concentración
        if activas:
            self.ig.uso_maximo = min(self.ig.uso_maximo, 65)
        resto = [u for u in cola if u not in set(urgente)]
        self.leer_cola(resto, r, min(8, self.ig.quedan // 4))
        self.descubrir(self.vigentes(), r, self.ig.quedan)
        vis = [x for x in self.est["cuentas"].values() if x.get("leida") and not x.get("fallos")]
        self.nota("Instagram · publicaciones nuevas", not r["corte"] or r["leidas"], r["nuevas"],
                  f"{r['leidas']} cuentas leídas, {max(0, len(cola) - r['leidas'])} en espera · {len(vis)} de {len(self.est['cuentas'])} cuentas visibles · cupo usado {self.ig.uso}%" + (f" · pausa: {r['corte']}" if r["corte"] else ""))
        con = sum(1 for e in self.vigentes() for c in self.cands[e] if (c.get("redes") or {}).get("instagram"))
        self.nota("Instagram · búsqueda de cuentas", True, r["hallados"], f"{r['probados']} usuarios probados · {con} de {sum(len(self.cands[e]) for e in self.vigentes())} candidatas con Instagram")

    def historias(self):
        if not historias.clave():
            return
        mes = self.est.setdefault("historias_mes", {})
        uso = mes.get(f"{self.hoy:%Y-%m}", 0)
        cola = historias.cola(self.est["cuentas"], self.dias, self.ahora, self.aj["historias_cada_horas"])
        lote, n, mal, corte = cola[:max(0, min(60, self.aj["historias_consultas_mes"] - uso))], 0, 0, None
        with ThreadPoolExecutor(4) as ex:
            fut = [(u, ex.submit(historias.leer, u)) for u in lote]
            for u, f in fut:
                x = self.est["cuentas"][u]
                try:
                    ps = f.result()
                except historias.Detener as e:
                    corte = str(e)
                    continue
                except Exception:
                    mal += 1
                    continue
                x["historias"] = self.ahora.isoformat()
                n += sum(self.sumar(p, x["tipo"], x["ids"], self.eds[x["ediciones"][0]]["concurso"]) for p in ps)
        self.est["historias_mes"] = {f"{self.hoy:%Y-%m}": uso + len(lote)}
        self.nota("Instagram · historias", not corte and (mal < len(lote) or not lote), n, f"{len(lote)} cuentas consultadas · {uso + len(lote)} de {self.aj['historias_consultas_mes']} consultas del mes" + (f" · {mal} fallaron" if mal else "") + (f" · {corte}" if corte else ""))

    def afiches(self):
        """Lee las fechas escritas en los afiches oficiales de la concentración en curso o próxima."""
        n = fechas = 0
        for e in self.vigentes():
            if not self.eds[e].get("final"):
                continue
            for p in agenda.pendientes_de_leer([p for p in self.posts.values() if p.get("ed") == e], self.eds[e]["final"], self.hoy)[:max(0, 12 - n)]:
                try:
                    b = agenda.imagen(p, github.BASE_FOTO)
                    r = agenda.leer_afiche(b) if b else []
                except Exception:
                    r = []
                if r is None:
                    return self.nota("Afiches oficiales · fechas", False, detalle="falta el programa tesseract")
                p["afiche"] = r
                n, fechas = n + 1, fechas + len(r)
        if n:
            self.nota("Afiches oficiales · fechas", True, fechas, f"{n} imágenes leídas")

    def leer_cola(self, cola, r, reserva):
        for u in cola:
            if self.ig.quedan <= reserva or r["corte"]:
                break
            x = self.est["cuentas"][u]
            try:
                r["nuevas"] += self.leer_cuenta(u)
                r["leidas"] += 1
            except instagram.SinCupo as e:
                r["corte"] = str(e)
            except instagram.NoVisible as e:
                x.update(leida=self.ahora.isoformat(), fallos=x.get("fallos", 0) + 1, error=str(e)[:120])
            except Exception as e:
                x.update(leida=self.ahora.isoformat(), fallos=x.get("fallos", 0) + 1, error=limpiar(e)[:120])
                self.nota(f"Instagram · @{u}", False, detalle=e)

    def descubrir(self, eds, r, tope):
        """Prueba usuarios probables de las candidatas sin Instagram. Solo acepta los que la API confirma."""
        if r["corte"] or not eds:
            return
        por_cand = {}
        for p in self.posts.values():
            if p["rol"] != "candidata" and len(p["quien"]) <= 3:
                for i in p["quien"]:
                    por_cand.setdefault(i, []).append(p)
        cola = [c for e in eds for c in self.cands[e] if (c.get("redes") or {}).get("instagram", {}).get("conf", "mencionada") == "mencionada"]
        planes = []
        for c in cola:
            men = instagram.menciones(c, por_cand.get(c["id"], []))[:4]
            us = [u for u in dict.fromkeys(men + instagram.adivinar(c)) if instagram.vencida(self.est["probadas"].get(c["id"], {}).get(u), 45, self.ahora) and u not in (c.get("redes") or {}).get("no", [])]
            if us:  # primero las que alguien ya etiquetó, después las menos probadas
                planes.append((us[0] not in men, len(self.est["probadas"].get(c["id"], {})), len(planes), c, us))
        for *_, c, us in sorted(planes, key=lambda x: x[:3]):
            if tope <= 0 or self.ig.quedan <= 0:
                break
            u, d = us[0], None  # una prueba por candidata y vuelta, para avanzar parejo
            try:
                d = self.ig.perfil(u)
            except instagram.SinCupo as e:
                r["corte"] = str(e)
                break
            except Exception:
                pass
            tope -= 1
            r["probados"] += 1
            self.est["probadas"].setdefault(c["id"], {})[u] = self.ahora.isoformat()
            if d and instagram.es_ella(d, c):
                self.poner_red(c, "instagram", u, "api")
                r["hallados"] += 1

    def tiktok(self):
        cuentas = {}
        for e in self.vigentes():
            k = self.conc[self.eds[e]["concurso"]]
            if k.get("tiktok"):
                cuentas[k["tiktok"]] = ("oficial", [], k["id"])
            for c in self.cands[e]:
                r = c.get("redes") or {}
                if r.get("tiktok"):
                    cuentas.setdefault(r["tiktok"]["u"], ("candidata", [], k["id"]))[1].append(c["id"])
        leidas = self.est.setdefault("tiktok", {})
        # en plena concentración la cuenta oficial publica decenas de videos por noche: se lee seguido y hasta el fondo
        vivos = {self.conc[self.eds[e]["concurso"]].get("tiktok") for e in self.vigentes() if self.en_concentracion(e)}
        cola = sorted((u for u in cuentas if self.toca("tt:" + u, .4 if u in vivos else 3)), key=lambda u: (u not in vivos, leidas.get(u, "")))[:8]
        n, mal = 0, []
        for u in cola:
            leidas[u] = self.ahora.isoformat()
            tipo, ids, conc = cuentas[u]
            try:
                nombre, posts = otras.tiktok(u, 150 if u in vivos else 12)
            except Exception:
                mal.append("@" + u)
                continue
            self.hecha("tt:" + u)
            n += sum(self.sumar(p, tipo, ids, conc) for p in posts if p["fecha"] >= (self.ahora - timedelta(days=self.aj["guardar_publicaciones_dias"])).isoformat())
        if cola:
            self.nota("TikTok · publicaciones nuevas", len(mal) < len(cola), n, f"{len(cola) - len(mal)} de {len(cola)} cuentas leídas · {len(cuentas)} en seguimiento" + (f" · no respondió: {', '.join(mal[:4])}" if mal else ""))

    def youtube(self):
        n = mal = tot = 0
        for k in self.conc.values():
            if k.get("youtube") and self.toca("yt:" + k["id"], 1) and any(self.eds[e]["concurso"] == k["id"] for e in self.vigentes()):
                tot += 1
                try:
                    n += sum(self.sumar(p, "oficial", (), k["id"]) for p in otras.youtube(k["youtube"], k["nombre"]) if p["fecha"] >= (self.ahora - timedelta(days=self.aj["guardar_publicaciones_dias"])).isoformat())
                    self.hecha("yt:" + k["id"])
                except Exception:
                    mal += 1
        if tot:
            self.nota("YouTube · canales oficiales", mal < tot, n, f"{tot - mal} de {tot} canales leídos")

    def prensa(self):
        """Cuatro búsquedas por vuelta, rotando: Google bloquea a quien pide todo junto."""
        consultas = [(e, q.format(y=self.eds[e]["anio"]), i) for e in self.vigentes() for q in self.conc[self.eds[e]["concurso"]]["noticias"] for i in ("es", "en")]
        ult = self.est.setdefault("prensa", {})
        consultas.sort(key=lambda x: ult.get(f"{x[1]}|{x[2]}", ""))
        ya, n, mal = {x["id"]: x for x in self.noticias}, 0, 0
        # aparte, una búsqueda de polémicas por vuelta: son las que valen un aviso y no pueden esperar a la rotación
        ult_c = {self.eds[e]["concurso"]: e for e in reversed(self.vigentes())}
        graves = [(e, f'"{self.conc[k]["nombre"]}" {w}', i) for k, e in ult_c.items() for w, i in (("(renuncia OR destituida OR descalificada OR polémica)", "es"), ("(resigns OR dethroned OR disqualified OR controversy)", "en"))]
        graves.sort(key=lambda x: (ult.get(f"{x[1]}|{x[2]}", ""), self.conc[self.eds[x[0]]["concurso"]]["prioridad"]))
        for e, q, idi in consultas[:4] + graves[:1]:
            ult[f"{q}|{idi}"] = self.ahora.isoformat()
            try:
                for x in otras.noticias(q, idi):
                    if x["id"] in ya:
                        continue
                    p = {"texto": x["titulo"], "ed": e}
                    x.update(ed=e, quien=self.quien_sale(p, self.eds[e]["concurso"])[:4], visto=self.ahora.isoformat())
                    ya[x["id"]] = x
                    n += 1
            except Exception:
                mal += 1
        corte = (self.ahora - timedelta(days=21)).isoformat()
        self.noticias = sorted((x for x in ya.values() if x["fecha"] >= corte and (x["quien"] or de_certamen(x["titulo"]))), key=lambda x: x["fecha"], reverse=True)[:800]
        if consultas:
            self.nota("Google Noticias", mal < min(4, len(consultas)), n, f"{len(consultas)} búsquedas en rotación" + (f" · {mal} rechazadas" if mal else ""))

    # -------------------------------------------------------------- 5. archivo
    def foto_web(self, c):
        """Dirección de la foto oficial; si el sitio niega la principal, su versión alternativa."""
        o = c.get("oficial") or {}
        return o["foto2"] if o.get("foto2") and self.est["fotos_mal"].get(o.get("foto")) else o.get("foto")

    def retratos(self):
        """Foto de ficha: la oficial del concurso manda; si no hay, Wikimedia; si no, la foto de perfil."""
        ped = []
        for e in self.vigentes():
            for c in self.cands[e]:
                f = c.setdefault("fotos", {})
                for tipo, src in (("oficial", self.foto_web(c)), ("wikimedia", c.get("wm")), ("perfil", (c.get("perfil") or {}).get("foto_src"))):
                    act = f.get(tipo) or {}
                    if not src or (act.get("f") and (tipo == "perfil" and not instagram.vencida(act.get("cuando"), 30, self.ahora) or act.get("src") == src)):
                        continue
                    if self.est["fotos_mal"].get(src, 0) >= 3:
                        continue
                    ped.append((src, f"{e}/{c['slug']}/ficha_{tipo}" + (f"_{self.hoy:%Y%m%d}" if act.get("f") else ""), {"_c": f, "_t": tipo, "src": src, "cuando": self.ahora.isoformat()}))
        return ped

    def fotos(self):
        if not self.publicar:
            return
        ped = self.retratos()
        fichas = list(ped)
        corte_f = (self.ahora - timedelta(days=self.aj["archivar_foto_dias"])).isoformat()
        for p in sorted((p for p in self.posts.values() if p["fecha"] >= corte_f), key=lambda p: (p["tipo"] == "historia", p["fecha"]), reverse=True):  # las historias vencen en un día: van primero
            for i, m in enumerate(p["media"]):
                if m.get("src_mini") and not m.get("f") and not m.get("z") and self.est["fotos_mal"].get(p["id"], 0) < 3:
                    ped.append((m["src_mini"], archivo.ruta_post(p, (p["quien"] or [None])[0], i), m))
        if not ped:
            return
        ok, mal = archivo.fotos(ped, 400, github.publicar_fotos)
        for src, _, d in fichas[:400]:
            if d.get("f"):
                d.pop("_c")[d.pop("_t")] = d
            else:
                self.est["fotos_mal"][src] = self.est["fotos_mal"].get(src, 0) + 1
        self.nota("Archivo de fotos", ok or not mal, ok, f"{max(0, len(ped) - ok)} pendientes" + (f" · {mal} fallaron" if mal else ""))

    def videos(self):
        if not self.publicar:
            return False
        corte = (self.ahora - timedelta(days=self.aj["archivar_video_dias"])).isoformat()
        ped, sin_archivo, sin_leer = [], 0, 0
        for p in self.posts.values():
            if p["red"] != "instagram" or p["fecha"] < corte:
                continue
            for i, m in enumerate(p["media"]):
                if m["t"] != "video" or m.get("v") or m.get("omitido"):
                    continue
                if "src" not in m:  # viene de la carga inicial: falta releer la cuenta
                    sin_leer += 1
                    continue
                if not m["src"]:  # Meta no entrega el archivo si el reel usa música con derechos
                    sin_archivo += 1
                    continue
                c = self.por_id.get(p["quien"][0]) if p["quien"] else None
                ped.append((p, (m["src"], p["fecha"][:7], archivo.nombre_video(p, c, i), m)))
        # primero lo de las candidatas, lo más nuevo antes
        ped.sort(key=lambda x: (x[0]["tipo"] == "historia", x[0]["rol"] == "candidata", x[0]["fecha"]), reverse=True)
        ok = mal = 0
        if ped:
            ok, mal = archivo.videos([x for _, x in ped], self.est["releases"], mb=self.aj["video_max_mb"])
        self.nota("Archivo de videos", ok or not mal, ok, f"{len(ped) - ok} pendientes" + (f" · {mal} fallaron" if mal else "") + (f" · {sin_archivo} con música protegida: Instagram no entrega el archivo, queda el enlace" if sin_archivo else "") + (f" · {sin_leer} esperan que se lea su cuenta" if sin_leer else ""))
        return ok > 0

    def limpieza(self):
        corte = (self.ahora - timedelta(days=self.aj["guardar_publicaciones_dias"])).isoformat()
        corte_h = (self.ahora - timedelta(days=self.aj["guardar_historias_dias"])).isoformat()
        self.posts = {k: p for k, p in self.posts.items() if p["fecha"] >= (corte_h if p["tipo"] == "historia" else corte)}
        if not self.publicar or not self.toca("limpieza", 24):
            return
        limite = f"{self.hoy - timedelta(days=self.aj['guardar_video_dias'] + 31):%Y-%m}"
        for tag in [t for t in self.est["releases"] if re.match(r"videos-\d{4}-\d\d", t) and t[7:14] <= limite]:  # meses completos de videos ya vencidos; tomas y fotos se quedan
            github.borrar_mes(self.est["releases"], tag)
            for p in self.posts.values():
                for m in p["media"]:
                    if (m.get("v") or "").startswith(tag + "/"):
                        m.pop("v")
                        m["omitido"] = "vencido"
        self.hecha("limpieza")

    # -------------------------------------------------------------- guardar
    def guardar(self):
        meses = {}
        for p in self.posts.values():
            meses.setdefault(p["fecha"][:7], {})[p["id"]] = p
        for m in set(self.est.get("meses", [])) - set(meses):
            meses[m] = {}
        for m, x in meses.items():
            almacen.guardar(f"posts/{m}.json", x)
        self.est["meses"] = sorted(m for m, x in meses.items() if x)
        self.est["vuelta"] = self.ahora.isoformat()
        almacen.guardar("candidatas.json", self.cands)
        almacen.guardar("ediciones.json", list(self.eds.values()))
        almacen.guardar("noticias.json", self.noticias)
        almacen.guardar("noticias_chile.json", self.chile)
        panel.armar(self)
        almacen.guardar("estado.json", self.est)
        if self.publicar:
            github.publicar_datos(f"datos {self.ahora:%Y-%m-%d %H:%M}Z")
            self.etapa("Avisos", lambda: avisos.despachar(self))

    def fuentes(self):
        """Último resultado de cada fuente (varias se consultan solo cada 12-24 h). Primero lo que falla."""
        f = self.est.setdefault("fuentes", {})
        for x in self.informe:
            f[x["fuente"]] = {**x, "cuando": self.ahora.isoformat()}
        corte = (self.ahora - timedelta(days=7)).isoformat()
        for k in [k for k, x in f.items() if x["cuando"] < corte]:
            del f[k]
        return sorted(f.values(), key=lambda x: (x["ok"], x["fuente"]))

    def vuelta(self):
        for nombre, f in (("Mi perfil", lambda: mio.etapa(self)), ("Candidatas", self.candidatas), ("Fichas oficiales", self.oficiales), ("Wikidata", self.redes_wikidata), ("Correcciones", self.redes_a_mano),
                          ("Quién sale", self.reatribuir), ("Etiquetas", self.etiquetas), ("Cuentas", self.cuentas), ("Chile", lambda: chile.etapa(self)), ("Referentes", lambda: marketing.leer(self)), ("Instagram", self.instagram), ("Historias", self.historias), ("TikTok", self.tiktok), ("YouTube", self.youtube), ("Noticias", self.prensa),
                          ("Fotos", self.fotos), ("Afiches", self.afiches), ("Tomas", lambda: tomas.etapa(self)), ("Limpieza", self.limpieza), ("Espacio", lambda: espacio.etapa(self))):
            self.etapa(nombre, f)
        self.guardar()  # el panel ya muestra lo nuevo mientras suben los videos
        subidos = []
        self.etapa("Videos", lambda: subidos.append(self.videos()))
        if self.publicar:
            self.guardar()
            self.etapa("Soltar fotos", lambda: espacio.despues(self))   # con los datos ya publicados
        for x in self.informe:
            print(("ok  " if x["ok"] else "MAL ") + f"{x['fuente']}: {x['n']}" + (f" ({x['detalle']})" if x["detalle"] else ""))
