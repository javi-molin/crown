"""El equipo de marketing: cada vuelta mira lo que está pasando y propone qué grabar, con guion y hora límite.

Cada «puesto» mira una cosa distinta y firma sus propuestas:
  looks       lo que llevaron las candidatas en cada prueba        → vence el mismo día (hora de Chile)
  calendario  lo que viene: pruebas, votaciones, finales           → vence cuando empieza
  tendencias  noticias y publicaciones que están explotando        → vence en 24 a 36 horas
  chile       titulares locales y chilenas en competencia
  referentes  videos de cuentas parecidas muy sobre su promedio    → vence a los 3 días
  banco       ideas trabajadas a mano, con fecha de caducidad (config/banco.json)
Lo que vence sale de la lista y pasa a `vencidas`, que dice si todavía se puede rescatar y cómo. Los guiones se arman con datos reales; lo que es opinión va entre [corchetes]."""
import copy
import hashlib
import re
import statistics
from collections import Counter
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from . import almacen, chile, looks, otras, red
from .texto import BELLEZA, norm

TZ = ZoneInfo("America/Santiago")
# temas con personas sufriendo: se muestran como noticia, nunca como idea para grabar
SENSIBLE = re.compile(r"querella|violenc|maltrat|abus|agresi|agredi|golpea|muert|muere|murio|fallec|asesin|femicid|suicid|cancer|tumor|hospital|enfermed|accident|secuestr|acoso|denunci|demanda|desnud|intimas?\b|droga|cocaina"
                      r"|death|dead|\bdie[sd]?\b|murder|killed|assault|abuse|violence|lawsuit|\bill(?:ness)?\b|crash|harass|nude|embaraz|aborto|divorci|separaci|romance|amante|infidel")
PUBLI = re.compile(r"^\s*publi\b|#(?:ad|publi|publicidad|sponsored|partner)\b", re.I)
SEMANA = "lunes martes miércoles jueves viernes sábado domingo".split()
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
HORAS_REF = 6


def _f(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(timezone.utc)


def _dia(d):
    return f"{SEMANA[d.weekday()]} {d.day} de {MESES[d.month - 1]}"


def mismo_dia(desde):
    """Hora límite para un look: el mismo día en Chile. Si apareció de noche, hasta el mediodía siguiente."""
    l = desde.astimezone(TZ)
    fin = l.replace(hour=23, minute=59, second=0, microsecond=0) if l.hour < 19 else (l + timedelta(days=1)).replace(hour=13, minute=0, second=0, microsecond=0)
    return fin.astimezone(timezone.utc)


def banda(iso):
    return "".join(chr(0x1F1E6 + ord(x) - 65) for x in iso) if re.fullmatch(r"[A-Z]{2}", iso or "") else ""


def quien(c):
    return f"{banda(c['iso'])} {c['nombre']} ({c['es']})".strip()


class Equipo:
    def __init__(self, rb, imp, lks, agendas):
        self.rb, self.ahora, self.imp, self.lks, self.agendas = rb, rb.ahora, imp, lks, agendas
        self.out = []
        self.apodo = {k["reina"]["id"]: k["reina"]["nombre"] for k in chile.conf()["concursos"] if k.get("reina", {}).get("id")}   # como la nombran en Chile
        self.chilenas = {c["id"]: c for c in rb.por_id.values() if c["slug"] == "chile"}

    # ---------------------------------------------------------------- armado
    def sumar(self, puesto, clave, base, titulo, ganchos, guion, formato, hasta, por, desde=None, etiquetas="", maquillaje=None, fuentes=(), posts=(), ed=None, plazo=None):
        desde = desde or self.ahora
        if hasta <= self.ahora or desde > self.ahora:
            return
        falta = (hasta - self.ahora).total_seconds() / 3600
        self.out.append({"id": hashlib.sha1(clave.encode()).hexdigest()[:10], "puesto": puesto, "tipo": clave.split("|")[0], "titulo": titulo, "ganchos": ganchos, "guion": guion.replace("{gancho}", ganchos[0]), "formato": formato,
                         "hasta": hasta.isoformat(), "plazo": plazo, "por": [x for x in por if x], "etiquetas": etiquetas, "maquillaje": maquillaje, "fuentes": [list(f) for f in fuentes], "posts": [p["id"] for p in posts],
                         "ed": ed, "puntos": round(base + (12 if falta <= 6 else 8 if falta <= 24 else 3 if falta <= 72 else 0), 1)})

    def nombre(self, c):
        return self.apodo.get(c["id"], c["nombre"])

    def quien(self, c):
        return quien({**c, "nombre": self.nombre(c)})

    def corto(self, e):
        return self.rb.conc[self.rb.eds[e]["concurso"]]["nombre"]

    def tags(self, e, *mas):
        n = self.rb.eds[e]["nombre"]
        return " ".join(dict.fromkeys(["#" + re.sub(r"\W", "", self.corto(e)), "#" + re.sub(r"\W", "", n), *mas]))

    # ---------------------------------------------------------------- looks
    def looks(self):
        con_prueba = Counter()   # con dos pruebas o más ese día, el resumen general sobra
        for e, lk in self.lks.items():
            nombres, grupos = {x["id"]: x["nombre"] for x in lk["pruebas"]}, {}
            ayer = (self.ahora.astimezone(ZoneInfo(lk["zona"])) - timedelta(hours=looks.MADRUGADA + 24)).date().isoformat()
            for p, d, ev in lk["items"]:
                if d >= ayer and p["rol"] == "candidata" and len(p["quien"]) == 1 and not p.get("promo") and p["tipo"] != "historia":
                    for x in ev[:1] or [None]:
                        grupos.setdefault((d, x), []).append(p)
            for (d, x), ps in sorted(grupos.items(), key=lambda g: g[0][1] is None):
                mejor = {}
                for p in ps:
                    i = p["quien"][0]
                    if i in self.rb.por_id and self.valor(p) > self.valor(mejor.get(i)):
                        mejor[i] = p
                if len(mejor) < (5 if x else 12) or not x and con_prueba[e, d] > 1:
                    continue
                con_prueba[e, d] += bool(x)
                orden = sorted(mejor.values(), key=self.valor, reverse=True)
                inicio = _f(sorted(p["fecha"] for p in ps)[min(3, len(ps) - 1)])  # la cuarta publicación: ya hay con qué comparar
                cual = nombres.get(x) or f"los looks del {_dia(datetime.fromisoformat(d))}"
                top = [self.rb.por_id[p["quien"][0]] for p in orden[:5]]
                cl = next((self.rb.por_id[i] for i in mejor if i in self.chilenas), None)
                lista = "\n".join(f"{5 - n}. {self.quien(c)}: [silueta, color o maquillaje, en una frase]" for n, c in enumerate(reversed(top)))
                self.sumar("looks", f"looks|{e}|{d}|{x}", 88 if x else 74, f"Mejores y peores: {cual[0].lower() + cual[1:] if x else cual} de {self.corto(e)}",
                           [f"{len(mejor)} candidatas, el mismo evento, y solo cinco lo entendieron.", "La mejor vestida de hoy no es la que todo el mundo está subiendo.", f"Hay que hablar de lo que pasó hoy en {self.corto(e)}."],
                           "[0–3 s · a cámara, foto del número 1 tapada]\n{gancho}\n\n[3–40 s · una foto por candidata, de la 5 a la 1]\n" + lista + (f"\n\n[40–48 s]\nY la nuestra: {self.quien(cl)}. [Qué funcionó y qué cambiarías].\n" if cl else "\n") +
                           "\n[Cierre · a cámara]\n¿Cuál quitas y a quién pones? Te leo.\n\n(El orden sugerido es por reacción del público. El ranking es tuyo: cámbialo.)",
                           "A cámara con fotos detrás · 40–60 s", mismo_dia(inicio),
                           [f"{len(mejor)} candidatas ya subieron su look.", f"La que más superó su propio promedio: {self.quien(top[0])}.", self.dato_mejores()],
                           etiquetas=self.tags(e, "#MejorVestidas", "#Chile" if cl else "#Looks"), maquillaje="Rápido, 10 min: toma el color del look número 1 y llévalo al párpado.", posts=orden[:8], ed=e, plazo="mismo día")

    def valor(self, p):
        """Reacción frente a lo habitual de su propia cuenta: así no gana siempre la que más seguidores tiene."""
        return (self.imp.get(p["id"], 0.5), p.get("likes") or 0) if p else (-1, 0)

    def dato_mejores(self):
        v = [x for r in self.referentes_de("concursos") for x in r["videos"] if re.search(r"mejores|peores|top ?\d", norm(x["t"])) and x["x"]]
        return f"«Mejores y peores» y «top 5» rinden {_coma(statistics.median(x['x'] for x in v))} veces lo habitual en las cuentas parecidas." if len(v) >= 3 and statistics.median(x["x"] for x in v) >= 1.2 else None

    # ---------------------------------------------------------------- calendario
    def calendario(self):
        for e, det in self.agendas.items():
            z, ed = ZoneInfo(det["zona"]), self.rb.eds[e]
            cl, nombre = next((c for c in self.rb.cands[e] if c["slug"] == "chile"), None), self.corto(e)
            votos = {}
            for x in det["agenda"]:
                dia = datetime.fromisoformat(x["h"]).replace(tzinfo=z)
                cuando = _f(x["cuando"]) if x.get("cuando") else dia.replace(hour=12).astimezone(timezone.utc)
                if x["tipo"] == "voto":
                    m = re.match(r"(Abre|Cierra): (.+)", x["titulo"])
                    if m:
                        votos.setdefault(m[2], {})[m[1]] = (cuando if x.get("cuando") else dia.replace(hour=23, minute=59).astimezone(timezone.utc), x)
                    continue
                if x.get("prueba") == "final" or x["d"] != x["h"] and x["d"] < self.ahora.astimezone(z).date().isoformat():
                    continue
                if timedelta(0) < cuando - self.ahora <= timedelta(hours=40):
                    self.sumar("calendario", f"previa|{e}|{x['h']}|{x['titulo']}", 62, f"Qué viene en {nombre}: {x['titulo']}",
                               [f"Lo que pasa mañana en {nombre} puede cambiar a las favoritas.", f"Guarda este video antes de {x['titulo'].lower()}."],
                               f"[0–3 s · a cámara]\n{{gancho}}\n\n[3–20 s]\nQué es: {x['titulo']}{' (' + x['nota'] + ')' if x.get('nota') and x['nota'] != x['titulo'] else ''}, el {_dia(dia)} en {(ed.get('sede') or '').split(',')[-1].strip() or 'la sede'}.\n\n[20–35 s · foto de cada una]\nTres candidatas que hay que mirar: [nombre 1], [nombre 2] y [nombre 3]. Una razón por cada una.\n\n[35–40 s]\n¿Quién crees que se lo lleva?",
                               "A cámara · 35–45 s", cuando, [f"Empieza el {_dia(cuando.astimezone(TZ))}, hora de Chile." if x.get("cuando") else f"Es el {_dia(dia)}. La organización no publicó la hora: apunta a subirlo el día anterior."],
                               etiquetas=self.tags(e), maquillaje="Rápido, 5 min: tu detalle fijo y labios.", fuentes=[("Anuncio", x["url"])] if x.get("url") else (), ed=e, plazo="antes de que empiece")
            for n, v in votos.items():  # solo mientras la votación está abierta: después no sirve
                abre, cierra = v.get("Abre"), v.get("Cierra")
                if cl and cierra and (not abre or abre[0] <= self.ahora):
                    self.sumar("calendario", f"voto|{e}|{n}", 78 if cierra[0] - self.ahora < timedelta(days=6) else 56, f"Cómo votar por {self.nombre(cl)} en {n}", [f"Chile puede avanzar en {nombre} con tu voto.", "Esto toma veinte segundos."],
                               f"[0–3 s · a cámara]\n{{gancho}}\n\n[3–25 s · grabación de pantalla]\nMuestra el voto paso a paso, desde el teléfono. Entra por el enlace oficial y confirma si es gratis antes de decirlo.\n\n[25–32 s · a cámara]\nLa votación cierra el {_dia(cierra[0].astimezone(TZ))}. {self.nombre(cl)} es la representante de Chile.\n\n[Cierre]\nCompártelo en el grupo de la familia.",
                               "Pantalla grabada con tu voz · 35 s", cierra[0] - timedelta(hours=12), [f"Cierra el {_dia(cierra[0].astimezone(TZ))}. Esta idea desaparece 12 horas antes."],
                               etiquetas=self.tags(e, "#Chile"), maquillaje="Rápido, 5 min: tu detalle fijo y labios.", fuentes=[("Anuncio de la votación", cierra[1]["url"])] if cierra[1].get("url") else (), ed=e, plazo="mientras se pueda votar")
            self.final(e, det, cl, nombre)

    def final(self, e, det, cl, nombre):
        x = next((x for x in det["agenda"] if x.get("prueba") == "final"), None)
        if not x:
            return
        hora = _f(x["cuando"]) if x.get("cuando") else datetime.fromisoformat(x["d"]).replace(hour=20, tzinfo=ZoneInfo(det["zona"])).astimezone(timezone.utc)
        falta = hora - self.ahora
        gana = next((c for c in self.rb.cands[e] if c.get("puesto") == 1), None)
        if timedelta(0) < falta <= timedelta(days=5):
            self.sumar("calendario", f"top|{e}", 90, f"Mi top 10 final de {nombre}", ["Este es mi top 10. Guárdalo y me lo cobras después de la final.", "Si gana la número 3, me cambio de rubro."],
                       "[0–3 s · a cámara]\n{gancho}\n\n[3–50 s · de la 10 a la 1, cuatro segundos cada una]\nNombre, país y una sola razón. Usa Looks → su ficha para elegir la foto.\n\n[50–60 s]\n" + (f"¿Y Chile? {self.nombre(cl)} [dónde la pones y por qué].\n" if cl else "") + "Deja tu top 3 en los comentarios.", "Ranking · 60 s", hora,
                       [f"La final es el {_dia(hora.astimezone(TZ))}, {hora.astimezone(TZ):%H:%M} en Chile.", "Los tops funcionan antes del resultado. Después nadie los busca."], etiquetas=self.tags(e, "#Top10"), maquillaje="Look completo: es el video que va a circular más días.", ed=e, plazo="antes de la final")
        if timedelta(0) < falta <= timedelta(hours=30):
            self.sumar("calendario", f"plantilla|{e}", 95, f"Deja lista la edición para la ganadora de {nombre}", ["Tenemos nueva reina."],
                       "Antes de la final:\n1. Graba tres aperturas con el look puesto: «Ganó la que tenía que ganar», «Nadie la vio venir» y «Tenemos que hablar de este resultado».\n2. Deja el proyecto armado con el espacio para foto, país y bandera.\n3. Escribe el texto con [PAÍS] y [NOMBRE] para reemplazar.\n4. Abre este panel en Concursos y confirma el resultado con la cuenta oficial.", "Preparación · 30 min", hora,
                       ["El primero en subir se lleva la búsqueda."], etiquetas=self.tags(e), maquillaje="Look completo, con tu corona.", ed=e, plazo="antes de la final")
        if gana and timedelta(0) <= -falta <= timedelta(hours=20):
            self.sumar("tendencias", f"gano|{e}", 100, f"Ganó {gana['es']}: ¿fue justo?", [f"{gana['nombre']} es la nueva reina y hay algo que nadie está diciendo.", f"Ganó {gana['es']}. Te explico por qué."],
                       f"[0–3 s · a cámara]\n{{gancho}}\n\n[3–30 s · foto de la coronación]\nGanó {self.quien(gana)}. Lo que la hizo ganar: [gala, respuesta o recorrido].\n\n[30–45 s]\nMi podio era [tus tres]. Me equivoqué en [cuál].\n" + (f"\n[45–55 s]\nChile: {self.nombre(cl)}, {cl.get('lugar') or 'sin puesto registrado'}. [Tu lectura].\n" if cl else "") + "\n[Cierre]\n¿Justo o injusto?", "A cámara · 45–60 s", hora + timedelta(hours=20),
                       ["La búsqueda de la ganadora se concentra en las primeras horas."], etiquetas=self.tags(e, "#NuevaReina"), maquillaje="El que ya tenías puesto para la final.", ed=e, plazo="primeras horas")

    # ---------------------------------------------------------------- tendencias
    def en_redes(self):
        """Lo que más supera a su propio promedio en dos días: el pulso, sirva o no para un video."""
        desde = (self.ahora - timedelta(hours=48)).isoformat()
        ps = [p for p in self.rb.posts.values() if self.imp.get(p["id"], 0) >= 2 and p["fecha"] >= desde and (p.get("likes") or 0) >= 500 and p["tipo"] != "historia" and not p.get("promo") and p.get("quien")]
        return sorted(ps, key=self.valor, reverse=True)[:8]

    def explosiones(self):
        n, vistas = 0, set()
        for p in sorted(self.rb.posts.values(), key=lambda p: (self.imp.get(p["id"], 0), p.get("likes") or 0), reverse=True):
            x, desde = self.imp.get(p["id"], 0), _f(p["fecha"])
            if x < 4 or n >= 3:
                break
            cs = [self.rb.por_id[i] for i in p.get("quien", []) if i in self.rb.por_id]
            if self.ahora - desde > timedelta(hours=36) or (p.get("likes") or 0) < 1500 or p["tipo"] == "historia" or p.get("promo") or not cs or len(cs) > 3 or cs[0]["id"] in vistas or SENSIBLE.search(norm(p["texto"])):
                continue
            vistas.add(cs[0]["id"])
            n += 1
            c = cs[0]
            self.sumar("tendencias", f"explota|{p['id']}", 66 + min(14, x), f"{self.nombre(c)} está explotando: {_coma(x)} veces lo habitual", [f"Mira lo que acaba de subir {c['es']}.", f"Por esto todo el mundo está mirando a {c['es']}."],
                       f"[0–2 s · la publicación en pantalla]\n{{gancho}}\n\n[2–20 s · a cámara]\nQuién es: {self.quien(c)}, en {self.rb.eds[c['edicion']]['nombre']}.\nQué publicó y por qué engancha: [míralo y dilo en una frase].\n\n[20–30 s]\n¿La subes o la bajas en tu ranking?", "Reacción sobre la publicación · 25–35 s", desde + timedelta(hours=36),
                       [f"{_mil(p['likes'])} me gusta: {_coma(x)} veces el promedio de @{p['de']}."], etiquetas=self.tags(c["edicion"]), maquillaje="Rápido, 5 min: tu detalle fijo y labios.", posts=[p], ed=c["edicion"], plazo="36 horas")

    def ruido(self):
        """Temas del momento: personas nombradas por varios medios en los últimos cuatro días (en Chile bastan dos)."""
        desde, temas = (self.ahora - timedelta(hours=96)).isoformat(), {}
        for x in [*self.rb.noticias, *self.rb.chile]:
            if x["fecha"] < desde:
                continue
            for i in x.get("quien") or []:
                if i in self.rb.por_id:
                    temas.setdefault(self.rb.por_id[i]["nombre"], {"c": self.rb.por_id[i], "xs": {}})["xs"][norm(x["titulo"])] = x
            for n in x.get("nombra") or []:
                temas.setdefault(n, {"c": None, "xs": {}})["xs"][norm(x["titulo"])] = x
        out = []
        for n, t in temas.items():
            xs = sorted(t["xs"].values(), key=lambda x: x["fecha"], reverse=True)
            medios = {x["medio"] for x in xs}
            local = bool(xs[0].get("nombra") or t["c"] and t["c"]["slug"] == "chile")
            if len(medios) < (2 if local else 3):
                continue
            sens = [x for x in xs if SENSIBLE.search(norm(x["titulo"]))]
            hoy = sum(_f(x["fecha"]) >= self.ahora - timedelta(hours=24) for x in xs)
            out.append({"tema": n, "medios": len(medios), "titulares": len(xs), "hoy": hoy, "sube": hoy * 3 > len(xs), "delicado": len(sens) * 2 >= len(xs), "ed": t["c"] and t["c"]["edicion"],
                        "chile": local, "xs": [{k: x[k] for k in ("titulo", "url", "medio", "fecha")} for x in xs if x not in sens or len(sens) == len(xs)][:5]})
        return sorted(out, key=lambda t: (t["medios"], t["hoy"]), reverse=True)[:12]

    def noticias(self, temas):
        for t in [t for t in temas if not t["delicado"]][:5]:
            xs, n = t["xs"], t["tema"]
            titulares = "\n".join(f"· {x['titulo']} ({x['medio']})" for x in xs[:3])
            self.sumar("chile" if t["chile"] else "tendencias", f"tema|{n}|{xs[0]['fecha'][:10]}", 58 + min(16, 2 * t["medios"]) + (8 if t["chile"] else 0), f"Qué pasa con {n}", [f"{n} está en todos lados. Te lo resumo en treinta segundos.", f"Lo que dicen de {n}, y lo que de verdad pasó."],
                       f"[0–3 s · a cámara]\n{{gancho}}\n\n[3–25 s · captura de los titulares]\nCuenta el hecho en dos frases, con la fuente a la vista:\n{titulares}\n\n[25–35 s · a cámara]\nMi opinión: [una frase, sobre el hecho y no sobre la persona].\n\n[Cierre]\n¿Tú qué crees?", "A cámara con capturas · 35–45 s", _f(xs[0]["fecha"]) + timedelta(hours=30),
                       [f"{t['medios']} medios lo publicaron en cuatro días.", "Lee la nota completa antes de grabar."], etiquetas=f"#{re.sub(r'[^A-Za-z]', '', norm(n).title())} #MissUniverse" + (" #Chile" if t["chile"] else ""), maquillaje="Rápido, 5 min: tu detalle fijo y labios.", fuentes=[(f"{x['medio']}: {x['titulo'][:70]}", x["url"]) for x in xs[:3]], ed=t["ed"], plazo="24 a 30 horas")

    # ---------------------------------------------------------------- chile
    def en_competencia(self):
        for e, det in self.agendas.items():
            lk, c = self.lks.get(e), next((c for c in self.rb.cands[e] if c["slug"] == "chile"), None)
            hoy = self.ahora.astimezone(TZ)
            if not (c and lk and lk["inicio"] <= hoy.date().isoformat() <= lk["fin"]):
                continue
            suyos = sorted((p for p in self.rb.posts.values() if c["id"] in p.get("quien", []) and _f(p["fecha"]) > self.ahora - timedelta(hours=48) and p["tipo"] != "historia"), key=self.valor, reverse=True)
            dia = (hoy.date() - datetime.fromisoformat(lk["inicio"]).date()).days + 1
            self.sumar("chile", f"chilena|{e}|{hoy.date()}", 84 if suyos else 70, f"Día {dia}: cómo va {self.nombre(c)} en {self.corto(e)}", [f"Hay una chilena compitiendo ahora mismo en {self.corto(e)}.", f"Reporte de Chile en {self.corto(e)}, día {dia}."],
                       f"[0–3 s · a cámara]\n{{gancho}}\n\n[3–25 s · sus publicaciones de hoy]\n{self.quien(c)}: qué hizo hoy, qué se puso y cómo la recibieron.\n\n[25–40 s · a cámara]\nFuerte: [una cosa]. Por mejorar: [una cosa].\nLa final es el {_dia(datetime.fromisoformat(self.rb.eds[e]['final']))}.\n\n[Cierre]\n¿Le tienes fe? Mañana, otro reporte.",
                       "Serie diaria, a cámara · 30–40 s", mismo_dia(hoy.replace(hour=9).astimezone(timezone.utc)), [f"Faltan {(datetime.fromisoformat(lk['fin']).date() - hoy.date()).days} días para la final.", f"{len(suyos)} publicaciones suyas o sobre ella en 48 horas." if suyos else "Todavía no hay material nuevo: revisa sus historias.", "Una serie diaria hace que vuelvan."],
                       etiquetas=self.tags(e, "#Chile", "#MissChile"), maquillaje="Rápido, 10 min: detalle rojo, azul o blanco.", posts=suyos[:6], ed=e, plazo="mismo día")

    # ---------------------------------------------------------------- referentes
    def referentes_de(self, rubro=None):
        return [r for r in self.refs if not rubro or r["rubro"] == rubro]

    def referentes(self):
        cand = []
        for r in self.refs:
            for x in r["videos"]:
                t = norm(x["t"])
                if x["x"] and x["x"] >= 1.8 and self.ahora - _f(x["fecha"]) <= timedelta(days=3) and not SENSIBLE.search(t) and not PUBLI.search(x["t"]) and (r["rubro"] == "concursos" or BELLEZA.search(x["t"]) or re.search(r"vina|alfombra|red carpet|look|maquilla|makeup|vestido|dress", t)):
                    cand.append((x["x"], r, x))
        for x_, r, x in sorted(cand, key=lambda y: y[0], reverse=True)[:3]:
            limpio = _corto(re.sub(r"\s*#\S+", "", x["t"]), 70) or "video sin texto"
            self.sumar("referentes", f"ref|{x['id']}", 54 + min(14, 3 * x_), f"Le está funcionando a {r['nombre']}: «{limpio}»", ["[Tu ángulo en una frase: lo que esa cuenta no dijo.]"],
                       f"No lo copies: toma el tema y cambia el ángulo.\n\n[0–3 s · a cámara]\n{{gancho}}\n\n[3–35 s]\nEl mismo tema, con lo tuyo: diseño, maquillaje o la mirada desde Chile.\n\n[Cierre]\nUna pregunta que se responda con un nombre.\n\nQué le funciona a esta cuenta: {r['copiar']}", f"Tu versión · {'30–40' if (x.get('dur') or 40) < 45 else '45–60'} s", _f(x["fecha"]) + timedelta(days=3),
                       [f"{_mil(x['vistas'] or x['likes'])} {'vistas' if x['vistas'] else 'me gusta'}: {_coma(x_)} veces lo habitual de esa cuenta."], etiquetas="#MissUniverse #CertamenesDeBelleza", maquillaje="Medio, 25 min: que se note de qué cuenta es.", fuentes=[(f"Ver el video de {r['nombre']}", x["url"])], plazo="3 días")

    # ---------------------------------------------------------------- banco
    def banco(self):
        anio = str(self.ahora.astimezone(TZ).year if self.ahora.astimezone(TZ).month > 1 else self.ahora.astimezone(TZ).year - 1)
        def lineas(filtro, texto):
            xs = [(self.rb.eds[c["edicion"]]["final"], c) for cs in self.rb.cands.values() for c in cs if c["edicion"] in self.rb.eds and (self.rb.eds[c["edicion"]]["final"] or "")[:4] == anio and filtro(c)]
            return [f"· {self.rb.eds[c['edicion']]['nombre']}: {texto(c)}" for _, c in sorted(xs, key=lambda x: x[0])]
        for x in almacen.config("banco.json")["ideas"]:
            lista = {"ganadoras": lambda: lineas(lambda c: c.get("puesto") == 1, quien), "chilenas": lambda: lineas(lambda c: c["slug"] == "chile", lambda c: f"{c['nombre']}, {c.get('lugar') or 'sin puesto registrado'}")}.get(x.get("usa"), list)()
            if x.get("usa") and len(lista) < 3:
                continue
            g = [y.replace("{n}", str(len(lista))) for y in x["ganchos"]]
            self.sumar(x["puesto"], "banco|" + x["id"], x.get("base", 46), x["titulo"], g, x["guion"].replace("{lista}", "\n".join(lista)), x["formato"], _f(x["hasta"]), x["por"], desde=_f(x["desde"] + "T03:00:00+00:00"), etiquetas=x["etiquetas"],
                       maquillaje="Look completo: grábalo sin apuro.", fuentes=x.get("fuentes", ()), plazo="hasta su fecha")

    # ---------------------------------------------------------------- salida
    def armar(self):
        self.refs = resumen(self.rb)
        temas = self.ruido()
        for f in (self.looks, self.calendario, self.explosiones, lambda: self.noticias(temas), self.en_competencia, self.referentes, self.banco):
            try:
                f()
            except Exception as e:  # un puesto que falla no deja a los demás sin trabajo
                self.rb.nota("Sugerencias", False, detalle=f"{getattr(f, '__name__', 'noticias')}: {type(e).__name__}: {e}")
        self.out.sort(key=lambda s: (-s["puntos"], s["hasta"]))
        redes = [p["id"] for p in self.en_redes()]
        ids = {i for s in self.out for i in s["posts"]} | set(redes)
        return {"sugerencias": self.out, "temas": temas, "redes": redes, "referentes": [{**r, "videos": [x for x in sorted(r["videos"], key=lambda x: -(x["x"] or 0)) if x["x"] and not PUBLI.search(x["t"])][:3]} for r in self.refs], "formato": formato(self.refs)}, ids


# -------------------------------------------------------------------- lo que se pasó
# tipo → (horas extra, cómo contarlo tarde, primeras palabras nuevas). None: ya no conviene, y por qué
RESCATE = {
    "looks": (42, "Ya no es noticia: preséntalo como tu ranking, no como lo que pasó hoy.", "Me tomé un día para mirar bien estos looks, y cambié de opinión."),
    "gano": (72, "El resultado ya se sabe: ve directo a tu análisis.", "Ya pasó la euforia. Ahora sí, hablemos de este resultado."),
    "explota": (24, "Ya la vieron: suma algo que no esté en la publicación.", "Todos vieron esta publicación. Casi nadie notó esto."),
    "tema": (36, "Revisa si hubo novedades y parte por lo último.", "Lo que se sabe hasta ahora, sin rumores."),
    "ref": (72, "El tema sigue sirviendo si tu ángulo es distinto.", None),
    "banco": (96, "Quita del guion las frases que digan «hoy», «esta semana» o «este año».", None),
    "chilena": (None, "Era el reporte de ese día. Lo que pasó entra en el siguiente.", None),
    "previa": (None, "El evento ya empezó. Comenta lo que pasó, no lo que viene.", None),
    "voto": (None, "La votación ya cerró.", None),
    "top": (None, "La final ya fue: un top hecho después no se cree.", None),
    "plantilla": (None, "Era preparación para la final.", None),
}


def vencidas(rb, antes, ahora, guardadas, dias=7):
    """Ideas de la última semana que ya vencieron, con `tarde` (hasta cuándo se rescatan) y `giro` (cómo contarlas)."""
    vivas, t = {s["id"] for s in ahora}, rb.ahora
    todas = {s["id"]: s for s in guardadas}
    for s in antes:
        if s["id"] not in vivas and _f(s["hasta"]) <= t and s["id"] not in todas:
            horas, giro, gancho = RESCATE[s.get("tipo") or _tipo(s)]
            tarde = _f(s["hasta"]) + timedelta(hours=horas) if horas else None
            fin = rb.eds.get(s.get("ed"), {}).get("final")
            if tarde and s["puesto"] == "looks" and fin and t.date() > datetime.fromisoformat(fin).date():
                tarde, giro = None, "El concurso ya terminó."
            x = {k: v for k, v in s.items() if k not in ("puntos", "plazo")}
            if gancho and tarde:
                x.update(guion=s["guion"].replace(s["ganchos"][0], gancho), ganchos=[gancho, *s["ganchos"][1:]])
            todas[s["id"]] = {**x, "giro": giro, **({"tarde": tarde.isoformat()} if tarde else {})}
    # la misma idea con otra fecha u otra cifra se muestra una vez: la vigente o, si no hay, la más nueva
    igual = lambda s: re.sub(r"\d[\d,]*", "", s["titulo"])
    out, ya = [], {igual(s) for s in ahora}
    for s in sorted(todas.values(), key=lambda s: s["hasta"], reverse=True):
        if s["id"] not in vivas and _f(s["hasta"]) > t - timedelta(days=dias) and igual(s) not in ya:
            ya.add(igual(s))
            out.append(s)
    return out[:40]


def recordar(rb, imp, lks, agendas, dias=3):
    """Lo que se habría sugerido en los últimos días. Se usa una vez, cuando todavía no hay memoria de vencidas."""
    out = {}
    for h in range(dias * 24, 0, -6):
        x = copy.copy(rb)
        x.ahora = rb.ahora - timedelta(hours=h)
        x.hoy, corte = x.ahora.date(), x.ahora.isoformat()
        x.posts = {i: p for i, p in rb.posts.items() if p["fecha"] <= corte}
        x.noticias, x.chile = [n for n in rb.noticias if n["fecha"] <= corte], [n for n in rb.chile if n["fecha"] <= corte]
        d, _ = Equipo(x, imp, {e: {**l, "items": [i for i in l["items"] if i[0]["fecha"] <= corte]} for e, l in lks.items()}, agendas).armar()
        out.update({s["id"]: s for s in d["sugerencias"]})
    return list(out.values())


def _tipo(s):
    """Para lo publicado antes de que cada idea guardara su tipo."""
    p, t = s["puesto"], s["titulo"]
    return "looks" if p == "looks" else "ref" if p == "referentes" else "banco" if p == "banco" else "chilena" if re.match(r"Día \d+:", t) else "tema" if t.startswith("Qué pasa con") else \
        "gano" if t.startswith("Ganó") else "explota" if "explotando" in t else "voto" if t.startswith("Cómo votar") else "top" if t.startswith("Mi top") else "plantilla" if t.startswith("Deja lista") else "previa" if p == "calendario" else "banco"


def _corto(t, n):
    t = " ".join(t.split())
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0].rstrip(" ,.;:¡¿") + "…"


def _coma(x):
    return f"{x:.1f}".rstrip("0").rstrip(".").replace(".", ",")


def _mil(n):
    return f"{n / 1e6:.1f} M".replace(".", ",") if n >= 1e6 else f"{round(n / 1000)} mil" if n >= 10000 else f"{n:,}".replace(",", ".")


# -------------------------------------------------------------------- referentes: lectura y números
def leer(rb):
    """Mide las cuentas parecidas: dos de TikTok y una de Instagram por vuelta."""
    est, mal, n = rb.est.setdefault("referentes", {}), [], 0
    perfiles = almacen.config("referentes.json")["perfiles"]
    cola = sorted((p for p in perfiles if p.get("tiktok") and rb.toca("ref:" + p["tiktok"], HORAS_REF)), key=lambda p: est.get("tt:" + p["tiktok"], {}).get("leida", ""))[:2]
    for p in cola:
        u = p["tiktok"]
        x = est.setdefault("tt:" + u, {})
        x["leida"] = rb.ahora.isoformat()
        try:
            _, ps = otras.tiktok(u, 35)
            if not ps:
                raise RuntimeError("sin videos")
        except Exception:
            mal.append("@" + u)
            continue
        x["videos"] = [{"id": v["id"], "url": v["url"], "fecha": v["fecha"], "vistas": v["vistas"], "likes": v["likes"], "dur": v.get("dur"), "t": v["texto"][:240]} for v in ps]
        x["seg"] = otras.tiktok_seguidores(u) or x.get("seg")
        rb.hecha("ref:" + u)
        n += 1
    ig = [p["ig"] for p in perfiles if p.get("ig") and rb.toca("refig:" + p["ig"], 12)]
    if rb.ig.listo and ig:
        u = min(ig, key=lambda u: est.get("ig:" + u, {}).get("leida", ""))
        x = est.setdefault("ig:" + u, {})
        try:
            d = rb.ig.perfil(u, 25)
            x.update(leida=rb.ahora.isoformat(), seg=d.get("followers_count"), videos=[{"id": "ig_" + m["permalink"].rstrip("/").split("/")[-1], "url": m["permalink"], "fecha": _f(re.sub(r"\+0000$", "+00:00", m["timestamp"])).isoformat(), "vistas": None, "likes": m.get("like_count"), "t": (m.get("caption") or "")[:240]} for m in (d.get("media") or {}).get("data", [])])
            rb.hecha("refig:" + u)
            n += 1
        except Exception as e:
            if type(e).__name__ != "SinCupo":
                x["leida"] = rb.ahora.isoformat()
                rb.hecha("refig:" + u)
                mal.append("@" + u)
    if cola or n:
        rb.nota("Referentes · cuentas parecidas", n > 0 or not mal, n, f"{len(perfiles)} perfiles en seguimiento" + (f" · no respondió: {', '.join(mal)}" if mal else ""))


def resumen(rb):
    """Por perfil y red: seguidores, mediana, ritmo y cuánto superó cada video a su propia mediana."""
    est, out = rb.est.get("referentes", {}), []
    for p in almacen.config("referentes.json")["perfiles"]:
        for red_, u in (("tiktok", p.get("tiktok")), ("instagram", p.get("ig"))):
            x = est.get(("tt:" if red_ == "tiktok" else "ig:") + u) if u else None
            vs = (x or {}).get("videos") or []
            clave = "vistas" if red_ == "tiktok" else "likes"
            nums = [v[clave] for v in vs if v.get(clave)]
            if len(nums) < 5:
                continue
            med, fs = statistics.median(nums), sorted(_f(v["fecha"]) for v in vs)
            dias = max(1, (fs[-1] - fs[0]).total_seconds() / 86400)
            out.append({"nombre": p["nombre"], "rubro": p["rubro"], "copiar": p["copiar"], "red": red_, "u": u, "seg": x.get("seg"), "mediana": med, "mide": clave, "semana": round(len(vs) / dias * 7, 1),
                        "videos": [{**v, "x": round(v[clave] / med, 1) if v.get(clave) else None} for v in vs]})
    return out


def formato(refs):
    """Duración y hora que mejor rinden en las cuentas de concursos y farándula chilena. Solo con muestra suficiente."""
    vs = [v for r in refs if r["red"] == "tiktok" and r["rubro"] in ("concursos", "chile") for v in r["videos"] if v["x"]]
    dur, horas = {}, Counter()
    for v in vs:
        if v.get("dur"):
            dur.setdefault("hasta 35 s" if v["dur"] <= 35 else "36 a 60 s" if v["dur"] <= 60 else "61 a 90 s" if v["dur"] <= 90 else "más de 90 s", []).append(v["x"])
        if v["x"] >= 1.5:
            horas[_f(v["fecha"]).astimezone(TZ).hour // 3 * 3] += 1
    d = {k: {"n": len(x), "x": round(statistics.median(x), 2)} for k, x in dur.items() if len(x) >= 8}
    return {"n": len(vs), "duracion": d, "horas": [{"desde": h, "hasta": h + 3, "n": n} for h, n in horas.most_common(2) if n >= 5]}
