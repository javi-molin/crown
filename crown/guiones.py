"""Guiones completos para las ideas que propone el robot.

Cada función devuelve (resumen, partes): `resumen` es el punteo y cada parte es {t: título, m: qué mostrar o tener a mano, x: lo que se dice}.
Todo lo afirmado sale de los datos del panel; lo que solo puede decir quien graba va entre [corchetes]. En `x` no van banderas ni enlaces: se lee en el teleprompter."""
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from . import almacen
from .texto import norm

TZ = ZoneInfo("America/Santiago")
SEMANA = "lunes martes miércoles jueves viernes sábado domingo".split()
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
ORD = "uno dos tres cuatro cinco seis siete ocho nueve diez".split()
NOTA = re.compile(r"(?:\s*\[[^\]]*\])*\s*")   # solo indicaciones para quien graba: no se dice en voz alta
CREDITO = re.compile(r"(?:^|\n|[|·•])\W*(?:vestido|dress|gown|outfit|look|traje|costume|designer|diseñador[a]?|wearing|vestuario)(?: (?:by|de|por))?\s*[:\-–|]\s*@?([\w.]{3,40})", re.I)
# qué es cada prueba, por qué importa y qué mirar en la ropa
PRUEBAS = {
    "llegada": ("Es la primera impresión: maletas, aeropuerto y muchas horas de vuelo encima.", "No hay nota, pero es la primera foto que se comparte de cada una, y con esa foto mucha gente ya decide si le interesa.", "Aquí busco comodidad con intención: que se note que pensó el look y que además pudo dormir en el avión."),
    "fotos": ("Es la sesión oficial, la foto que va a aparecer al lado de su nombre durante todo el concurso.", "Esa imagen se usa en las votaciones y en la prensa, así que pesa más de lo que parece.", "Miro cara, pelo y escote, porque es lo que se ve en un recuadro del tamaño de una uña."),
    "bienvenida": ("Es la noche en que se presentan con la banda de su país y se ven todas juntas por primera vez.", "No corona a nadie, pero ahí empiezan las comparaciones: mismo lugar, misma luz y todas al lado.", "Miro cómo convive el vestido con la banda. La banda cruza el pecho y tapa justo la parte más trabajada."),
    "cena": ("Es una cena formal: se camina poco, se conversa mucho y hay fotos toda la noche.", "Sirve para ver cómo se mueven cuando no están en pasarela.", "Miro el vestido sentada y de pie. Hay vestidos que solo funcionan quietos."),
    "solidaria": ("Es una actividad de terreno, con gente que no tiene nada que ver con el certamen.", "Aquí se ve quién escucha y quién solo posa.", "El look correcto es el que no estorba: cómodo, limpio y sin robarle cámara a nadie."),
    "deporte": ("Es la prueba de deportes: zapatillas, coleta y cero vestido.", "En algunos concursos una prueba así puede dar cupo, y además muestra carácter.", "Miro si la ropa deja moverse y si el color de su país está bien usado."),
    "moda": ("Es un desfile con diseñadores locales: la ropa no la eligieron ellas.", "Por eso es una prueba tan honesta: todas parten iguales y manda la pasarela.", "Miro cómo cada una defiende un vestido que quizás no le gusta."),
    "talento": ("Es la noche de talento.", "Es una de las pocas veces en que vemos algo que no se entrena para un certamen.", "Miro si el vestuario ayuda al número o lo distrae."),
    "tipico": ("Es la noche de trajes típicos, la más creativa y la más discutida.", "Es también la que más se comparte: un buen traje da la vuelta al mundo aunque ella no clasifique.", "Me hago tres preguntas: ¿lo entiendo sin explicación?, ¿respeta de dónde viene?, ¿ella puede caminar?"),
    "entrevista": ("Es la conversación privada con el jurado. No se transmite.", "Cuando entra una candidata que nadie esperaba, muchas veces la explicación está en esa pieza.", "En la ropa busco una sola idea: que parezca ella en su mejor día, sin disfraz de oficina."),
    "bano": ("Es la prueba de traje de baño.", "Es pasarela pura: no hay vestido, cola ni brillo que ayude.", "Miro el corte, el color y la seguridad al caminar. Del cuerpo no se opina."),
    "gala": ("Es la noche de vestido de gala, la que define cómo te van a recordar.", "Aquí se nota qué equipo hizo pruebas y cuál improvisó.", "Miro cadera sin arrugas, ruedo que roce el suelo y espalda recta."),
    "preliminar": ("Es la preliminar: desfilan todas frente al jurado, una detrás de otra.", "De esta noche sale casi toda la lista de las que pasan. Para la mayoría, esta es su final.", "Miro regularidad: quién estuvo igual de bien en cada salida."),
    "final": ("Es la final: aquí ya no se guarda nada.", "Cada salida elimina a alguien.", "Miro quién llegó con algo que se pueda recordar mañana."),
}
ACTIVIDAD = ("Es una de las actividades del concurso.", "No todo lo que hacen tiene nota, pero todo se graba y todo suma en cómo las recuerda la gente.", "Miro si el look corresponde al momento: ni de menos ni de más.")


def parte(t, m, x, no=False):   # `no`: alternativa que parte desmarcada
    return {"t": t, "m": m, "x": x.strip(), **({"no": True} if no else {})}


def fecha(d):
    return f"{SEMANA[d.weekday()]} {d.day} de {MESES[d.month - 1]}"


def palabras(s):
    return len(re.findall(r"\w+", " ".join(p["x"] for p in s)))


def duracion(partes):
    """Tiempo hablado, a ritmo de cámara (unas 155 palabras por minuto)."""
    t = palabras([p for p in partes if not p.get("no") and not NOTA.fullmatch(p["x"])]) / 2.6
    a, b = (max(15, round(t * k / 15) * 15) for k in (.92, 1.1))
    f = lambda s: f"{s // 60}:{s % 60:02d}"
    return f"{f(a)}–{f(b)} min"


def credito(texto):
    """A quién le da crédito por el vestido, si lo escribió."""
    m = CREDITO.search(texto or "")
    return m[1].strip("._") if m and not re.fullmatch(r"(?i)of|the|day|by|para|this|from|for", m[1]) else None


def corto(t, n):
    t = " ".join((t or "").split())
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0].rstrip(" ,.;:¡¿") + "…"


def unir(xs):
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " y " + xs[-1] if xs else ""


def hablada(etapas):
    """Los cortes de un concurso, para decirlos. Las excepciones del reglamento quedan en la ficha del concurso."""
    return "\n".join((f"Parten {x['n']}. " if i == 0 else f"Quedan {x['n']}. ") + " ".join(f for f in re.split(r"(?<=\.) ", x["que"]) if not f.startswith("Si hubiera")) for i, x in enumerate(etapas)).replace(" \n", "\n").strip()


def minuscula(t):
    return t[0].lower() + t[1:]


class Guionista:
    def __init__(self, eq):
        self.eq, self.rb, self.ahora = eq, eq.rb, eq.ahora
        self.formatos = almacen.config("formatos.json")["concursos"]

    # ---------------------------------------------------------------- datos en palabras
    def fmt(self, e):
        return self.formatos.get(self.rb.eds[e]["concurso"]) or {}

    def de(self, c):
        return f"{self.eq.nombre(c)}, de {c['es']}"

    def quien(self, c):
        """Una frase hablada con lo que sabemos de ella."""
        return f"{self.de(c)}." + (f" Tiene {c['edad']} años" + (f" y es de {c['ciudad']}." if c.get("ciudad") and c["ciudad"] != c["es"] else ".") if c.get("edad") else f" Es de {c['ciudad']}." if c.get("ciudad") else "")

    def lugar(self, c):
        """Su resultado, dicho en voz alta. Si no está en los datos, se pide confirmarlo."""
        return c.get("lugar") or "[confirma en qué lugar terminó]"

    def ficha(self, c):
        """Apoyo para quien graba: va en «qué mostrar», tal como lo publicó el concurso."""
        o = c.get("ocupacion") or (c.get("oficial") or {}).get("ocupacion")
        b = c.get("bio") or (c.get("oficial") or {}).get("bio")
        return " ".join(filter(None, [f"Su ficha: {corto(o, 130).rstrip('.')}.".replace("….", "…") if o else "", f"Presentación oficial: «{corto(b, 260)}»" if b else ""]))

    def escalera(self, e, desde=1):
        f = self.fmt(e)
        xs = [x for x in f.get("etapas", []) if x["n"] != "1"]
        return hablada(xs) if len(xs) >= desde else ""

    def ruta(self, e):
        return " → ".join(x["n"] for x in self.fmt(e).get("etapas", []))

    def pases(self, e):
        return [f"{p['nombre']}: {minuscula(p['como'])} Lleva al {p['a']}." for p in self.fmt(e).get("pases", [])]

    def nota_jurado(self, e):
        c, n = self.fmt(e).get("criterios") or {}, self.eq.corto(e)
        if not c:
            return f"{n} no ha publicado cuánto vale cada prueba, así que mis notas son mías."
        return f"Ojo: {n} " + ("publica una parte de su sistema, pero no cuánto vale cada prueba." if c.get("publicado") == "parcial" else "no publica cuánto vale cada prueba.") + " Por eso, cuando alguien te dé un porcentaje, pregúntale de dónde lo sacó."

    def destacadas(self, e, n, horas=72):
        """Las que más están superando su propio promedio. Es reacción del público, no ventaja con el jurado."""
        desde, m = (self.ahora - timedelta(hours=horas)).isoformat(), {}
        for p in self.rb.posts.values():
            if p.get("ed") == e and p["fecha"] >= desde and p["rol"] == "candidata" and len(p["quien"]) == 1 and p["tipo"] != "historia" and p["quien"][0] in self.rb.por_id and self.eq.valor(p) > self.eq.valor(m.get(p["quien"][0])):
                m[p["quien"][0]] = p
        return [(self.rb.por_id[i], p) for i, p in sorted(m.items(), key=lambda x: self.eq.valor(x[1]), reverse=True)[:n]]

    def proximas(self, e, n=3, sin=None):
        hoy = self.ahora.astimezone(TZ).date().isoformat()
        out = []
        for x in (self.eq.agendas.get(e) or {}).get("agenda", []):
            if x["d"] < hoy or x["tipo"] == "voto" or x["titulo"] == sin:
                continue
            c = datetime.fromisoformat(x["cuando"].replace("Z", "+00:00")).astimezone(TZ) if x.get("cuando") else None
            out.append(f"El {fecha(c or datetime.fromisoformat(x['d']))}{f', a las {c:%H:%M} de Chile' if c else ''}: {x['titulo']}.")
        return out[:n]

    def viene(self, e, sin=None):
        xs = self.proximas(e, sin=sin)
        return [parte("Lo que viene", "Captura del calendario del concurso.", "Y esto recién empieza. Anota.\n" + "\n".join(xs) + "\nVoy a estar comentando cada una.")] if xs else []

    # ---------------------------------------------------------------- looks
    def looks(self, e, cual, prueba, orden, top, cl, n):
        nom, (que, por, mirar) = self.eq.corto(e), PRUEBAS.get(prueba, ACTIVIDAD)
        ps, partes = {p["quien"][0]: p for p in orden}, []
        partes.append(parte("De qué se trata", f"Foto grupal o video general de {cual}.", f"Estamos en {nom}, y hoy tocó {minuscula(cual)}.\n{que}\n{por}\nYa son {n} las candidatas que subieron lo que llevaron, así que hay con qué comparar."))
        partes.append(parte("Cómo lo miré", "A cámara. Texto: silueta, costura, color, cara y pelo, momento.", f"Antes de los nombres, las reglas. Miro cinco cosas: silueta, costura, color, cara y pelo, y si el look corresponde al momento.\n{mirar}\n{self.nota_jurado(e)}"))
        for i, c in enumerate(reversed(top)):
            k = len(top) - i
            p = ps.get(c["id"]) or {}
            d = credito(p.get("texto"))
            abre = ("Y mi número uno es" if k == 1 else f"Número {ORD[k - 1]}:")
            partes.append(parte(f"Número {k}: {self.eq.nombre(c)}", " ".join(filter(None, [f"Su publicación, a pantalla completa ({self.eq.reaccion(p)})." if p else "Su foto.", self.ficha(c)])),
                                f"{abre} {self.quien(c)}\nLo primero que se ve es [la silueta o el color, en una frase].\n" + (f"El vestido, según ella misma publicó, es de [marca o diseñador: su cuenta es @{d}].\n" if d else "") +
                                "Lo que funciona: [un detalle concreto: el escote, la caída, cómo va con la banda].\nLo que yo cambiaría: [una sola cosa, de la ropa o del peinado].\nMi nota: [número] de diez." + (" Y te digo por qué la puse arriba: [la razón que la separa de la número dos]." if k == 1 else "")))
        if cl:
            d = credito((ps.get(cl["id"]) or {}).get("texto"))
            partes.append(parte("La nuestra", "La foto de Chile, sola y en grande. " + self.ficha(cl), f"¿Y Chile? {self.quien(cl)}\n" + (f"Su look es de [marca o diseñador: su cuenta es @{d}], según lo que escribió ella.\n" if d else "") + "Lo que más me gustó: [un acierto concreto].\nLo que le pediría para la próxima: [un ajuste concreto].\nEntre todas las de hoy, la dejo en el lugar [número], y no la subo por ser chilena: [la razón]."))
        partes.append(parte("El que no me convenció", "Muestra la prenda. Si puedes, tapa la cara.", "También hubo uno que no funcionó: [look o país].\nEl problema no es ella, es [la tela, el largo, el color contra el fondo o la banda tapando el detalle].\nSe arreglaba con [una solución simple]. Lo digo porque el vestido se puede corregir, y todavía queda concurso."))
        partes += self.viene(e, sin=cual)
        partes.append(parte("Cierre", "Los cinco looks numerados en pantalla.", "Ese es mi orden. Ahora el tuyo: ¿a quién sacas y a quién pones?\nSi sacas a una, dime qué le falló. Te leo en los comentarios."))
        return [f"Qué fue: {minuscula(cual)} de {nom}, con {n} looks para comparar.", "Tus cinco criterios, para que nadie diga que es al ojo.", f"Del cinco al uno: {unir(c['es'] for c in reversed(top))}.",
                *([f"Bloque para Chile: {self.eq.nombre(cl)}."] if cl else []), "Un look que no funcionó: se critica la prenda y se propone el arreglo.", "El orden sugerido es por reacción del público. Cámbialo: el ranking es tuyo."], partes

    # ---------------------------------------------------------------- calendario
    def previa(self, e, x, cuando, sede, cl):
        nom, t = self.eq.corto(e), x["titulo"]
        pz = next((p for p in self.fmt(e).get("pases", []) if norm(p["nombre"]) in norm(t) or norm(t) in norm(p["nombre"])), None)
        que, por, mirar = PRUEBAS.get(x.get("prueba"), ACTIVIDAD)
        ds = self.destacadas(e, 3)
        nota = f" {x['nota'].rstrip('.')}." if x.get("nota") and norm(t) not in norm(x["nota"]) else ""
        partes = [parte("Qué pasa", "Texto en pantalla: nombre, fecha y hora de Chile.", f"Lo que viene en {nom} se llama {t}, y es {cuando}, en {sede}.{nota}\n{que if x.get('prueba') in PRUEBAS else '[Explica en una frase qué es, con el anuncio oficial a la vista.]'}"),
                  parte("Por qué importa", f"Escalera del concurso: {self.ruta(e)}." if self.ruta(e) else "A cámara.", (f"Y no es un trámite. {pz['nombre']} lleva directo al {pz['a']}: {minuscula(pz['como'])}\nEs decir, alguien puede asegurar su lugar en la final antes de la final." if pz else por) + f"\n{self.nota_jurado(e)}")]
        if self.escalera(e, 2):
            partes.append(parte("Dónde estamos", "La misma escalera, con una flecha en la etapa actual.", f"Para que te ubiques, así se gana {nom}.\n{self.escalera(e)}\nLo que veamos ahora arma esa primera lista."))
        partes.append(parte("Qué voy a mirar", "Lista de tres puntos en pantalla.", f"Voy a mirar tres cosas.\nUna: la seguridad. Quién entra como si ya hubiera estado ahí.\nDos: la ropa. {mirar}\nY tres: quién logra que hablemos de ella mañana. Eso no tiene nota, pero se nota."))
        for i, (c, p) in enumerate(ds):
            partes.append(parte(f"A quién mirar: {self.eq.nombre(c)}", f"Su última publicación fuerte ({self.eq.reaccion(p)}). {self.ficha(c)}", ("La primera: " if i == 0 else "La segunda: " if i == 1 else "Y la tercera: ") + f"{self.quien(c)}\nEstá recibiendo más reacción que de costumbre: {self.eq.coma(self.eq.imp.get(p['id'], 1))} veces su propio promedio.\nMi apuesta con ella: [qué esperas ver en esta prueba y por qué]."))
        if not ds:
            partes.append(parte("A quién mirar", "Foto de cada una.", "Tres nombres para seguir: [nombre 1], [nombre 2] y [nombre 3].\nLa primera porque [razón]. La segunda porque [razón]. Y la tercera, que casi nadie nombra, porque [razón]."))
        if cl and cl["id"] not in {c["id"] for c, _ in ds}:
            partes.append(parte("Chile", "Foto de la chilena. " + self.ficha(cl), f"Y la nuestra: {self.quien(cl)}\nPara ella esta es una oportunidad de [qué puede mostrar aquí].\nYo la quiero ver [un consejo concreto: más pausada, con más color, hablando más]."))
        partes.append(parte("Cierre", "Fecha y hora de Chile en grande.", "Guarda este video y vuelve cuando termine: vamos a ver cuántas acerté.\n¿Quién crees que se lo lleva? Un nombre, sin explicación."))
        return [f"Qué es: {t}, {cuando}.", f"Qué se juega: {'pase directo al ' + pz['a'] if pz else 'no hay cupo directo anunciado, pero arma la primera impresión'}.", *([f"Cómo se gana {nom}: {self.ruta(e)}."] if self.ruta(e) else []), "Tres cosas que vas a mirar tú: seguridad, ropa y recuerdo.",
                f"A quién seguir: {unir(self.eq.nombre(c) for c, _ in ds)}." if ds else "Elige tres candidatas y da una razón por cada una.", "Cierra con una apuesta que después se pueda cobrar."], partes

    def voto(self, e, n, cl, cierra):
        nom, quien = self.eq.corto(e), self.eq.nombre(cl)
        pzs = self.fmt(e).get("pases", [])
        pz = next((p for p in pzs if norm(p["nombre"]) in norm(n) or norm(n) in norm(p["nombre"])), None) or next((p for p in pzs if "vota" in norm(p["como"])), None)
        partes = [parte("Para qué sirve", f"Escalera del concurso con el cupo del voto marcado: {self.ruta(e)}.", (f"En {nom}, esta votación entrega un cupo directo: {pz['nombre']} lleva al {pz['a']} a {minuscula(pz['como'])}\nO sea, el público puede meterla ahí aunque el jurado dude." if pz else f"La votación se llama {n} y es de {nom}.\n[Confirma en el anuncio qué cupo entrega antes de decirlo.]") + "\nLo que no hace el voto es coronarla. Eso lo decide el jurado."),
                  parte("Quién es", "Dos o tres fotos suyas. " + self.ficha(cl), f"Si recién la conoces: {self.quien(cl)}\nEs la representante de Chile en {nom}.\nPor qué vale la pena: [una razón tuya, concreta: algo que dijo, un look, su proyecto]."),
                  parte("Paso uno", "Grabación de pantalla desde el teléfono. Muestra la dirección completa.", "Vamos con el paso a paso. Primero, entra desde la cuenta oficial del concurso. No desde un enlace que te mandaron por mensaje.\nRevisa que la página sea la misma que anunciaron ellos."),
                  parte("Paso dos", "Grabación de pantalla: buscar a Chile en la lista.", "Segundo: busca Chile. Ojo con las banderas, que se parecen a otras cuando están chiquititas. Lee el nombre: " + quien + "."),
                  parte("Paso tres", "Grabación de pantalla: el voto confirmado.", "Tercero: vota y espera la confirmación. Si no te sale un mensaje, tu voto no entró.\n[Di aquí si hay voto gratis, cuántos por día y si pide crear una cuenta. Compruébalo en pantalla antes de grabar.]"),
                  parte("Antes de pagar", "A cámara.", "Si te ofrece comprar votos, para un segundo. Es opcional.\nLo que más suma es mucha gente votando gratis todos los días. Si igual quieres pagar, que sea poco, y sabiendo que es un apoyo, no una garantía."),
                  parte("Hasta cuándo", "Fecha en grande. Texto: «Pon una alarma».", f"La votación cierra el {fecha(cierra)}. Pon una alarma diaria: la mayoría vota una vez y se le olvida."),
                  parte("Cierre", "La foto de la chilena con la fecha.", f"Mándalo al grupo de la familia, al del trabajo y al de ese curso que nadie abandona.\nY cuando votes, escribe «listo» aquí abajo. Quiero ver cuántos votos juntamos por {quien}.")]
        return [f"Votación: {n}. Cierra el {fecha(cierra)}.", f"Qué entrega: {'cupo en el ' + pz['a'] if pz else 'confírmalo en el anuncio'}. No corona a nadie.", "Tres pasos grabados en pantalla, siempre desde la cuenta oficial.", "Aclara si hay voto gratis antes de hablar de votos pagados.", "Cierra pidiendo que escriban «listo» cuando voten."], partes

    def top(self, e, cl, hora):
        nom, ds = self.eq.corto(e), self.destacadas(e, 10, 24 * 12)
        sug = f"Por reacción del público en estos días, las que más suben son {unir(self.eq.nombre(c) + ' (' + c['es'] + ')' for c, _ in ds)}. Úsalo de ayuda, no de regla." if len(ds) >= 5 else "Elige las fotos en Looks, en la ficha de cada una."
        partes = [parte("Las reglas", f"A cámara. {sug}", f"La final de {nom} es el {fecha(hora)}, a las {hora:%H:%M} de Chile, y este es mi top diez. Definitivo. Sin arrepentirse después.\nNo es la lista de las más famosas ni la de las que más me gustan. Es la de las que creo que van a pasar.\nY para que sea justo: después de la final hago un video contando cuántas acerté."),
                  parte("Cómo se define", f"Escalera: {self.ruta(e)}." if self.ruta(e) else "A cámara.", f"Primero recordemos qué viene esa noche.\n{self.escalera(e) or 'Cortes, desfile y preguntas.'}\n{self.nota_jurado(e)}"),
                  parte("Del diez al ocho", "Tres fotos, con número y país.", "Diez: [candidata y país]. Entra por [una razón: pasarela, constancia, un look].\nNueve: [candidata y país]. La que nadie nombra. Fíjate en [un detalle].\nOcho: [candidata y país]. Si le preguntan algo difícil puede subir mucho, porque [por qué]."),
                  parte("Del siete al seis", "Dos fotos.", "Siete: [candidata y país]. Empezó [cómo empezó] y terminó [cómo llega].\nSeis: [candidata y país]. Me duele dejarla fuera del cinco. Lo que le falta es [qué]."),
                  parte("Mi top cinco", "Fotos más grandes. Aquí baja la música.", "Ahora sí, las cinco que veo en la última ronda.\nCinco: [candidata y país], porque [razón].\nCuatro: [candidata y país], porque [razón].\nTres: [candidata y país]. La veo respondiendo mejor que todas: [por qué lo crees]."),
                  parte("Las dos finales", "Las dos fotos, una al lado de la otra.", "Quedan dos.\nSegunda: [candidata y país]. Tiene todo, y lo único que la puede frenar es [qué].\nY la que gana, para mí, es [candidata y país].\nLa elijo por un momento exacto: [describe cuándo te convenció, qué llevaba y qué hizo]."),
                  *([parte("¿Y Chile?", "Foto de la chilena. " + self.ficha(cl), f"Sé que me lo ibas a preguntar. {self.quien(cl)}\nLa pongo en [lugar], y te lo digo con cariño y con honestidad: su fuerte es [cuál], y lo que la puede dejar fuera es [qué].\nPara que avance necesita [una cosa concreta esa noche].")] if cl else []),
                  parte("La que puede sorprender", "Una foto que no estaba en el top.", "Y una que no puse y que me puede dejar en ridículo: [candidata y país]. Si clasifica, acuérdate de que te avisé."),
                  parte("Cierre", "El top completo en una sola imagen, para captura.", "Hazle captura y me lo cobras después de la final.\nDeja tu top tres en los comentarios, en orden. Al que le acierte a las tres, lo nombro en el próximo video.")]
        return [f"Final: {fecha(hora)}, {hora:%H:%M} en Chile. Tiene que estar arriba antes.", "Diez nombres con una razón cada uno; las cinco primeras, con más detalle.", "La ganadora se explica con un momento exacto, no con «es linda».", *(["Bloque honesto para Chile: fuerte, riesgo y lo que necesita."] if cl else []), "Una sorpresa fuera de la lista.", "Pide el top tres y promete volver a contar los aciertos."], partes

    def plantilla(self, e, hora):
        nom = self.eq.corto(e)
        partes = [parte("Esto se prepara antes", "No se publica: es tu guía de trabajo.", f"[Hazlo antes del {fecha(hora)} a las {hora:%H:%M}. La que publica primero se queda con la búsqueda.]\n[Maquíllate y arma la luz temprano. Graba todo con el mismo encuadre para que después calce.]"),
                  parte("Apertura A: la favorita", "Grábala entera, con energía.", f"Ganó la que tenía que ganar. {nom} tiene nueva reina, y por una vez casi nadie está discutiendo."),
                  parte("Apertura B: la sorpresa", "Grábala con cara de no creerlo.", f"Nadie la vio venir. {nom} tiene nueva reina y no es ninguna de las que estaban en los rankings."),
                  parte("Apertura C: la polémica", "Más seria, más cerca de la cámara.", f"Tenemos que hablar de este resultado. {nom} ya tiene reina, y no todo el mundo está aplaudiendo."),
                  parte("El dato", "Deja el espacio para foto, país y bandera.", "La ganadora es [NOMBRE], de [PAÍS]. Tiene [EDAD] años y es la [número] corona de su país en este concurso.\n[Confirma ese número antes de decirlo: está en la página del concurso.]"),
                  parte("Por qué ganó", "Tres recuadros vacíos: gala, pasarela, respuesta.", "Para mí ganó en un momento: [gala, pasarela o respuesta].\nLa última pregunta fue [pregunta], y ella dijo [idea central, en una frase].\nLas otras finalistas fueron [PAÍS 2] y [PAÍS 3]."),
                  parte("Chile", "Foto de la chilena lista para poner.", "¿Y Chile? Quedó en [LUGAR]. Lo mejor de su noche fue [momento]."),
                  parte("Cierre para cualquiera de las tres", "A cámara.", "Mañana subo el análisis completo, con los vestidos y las respuestas.\nPor ahora dime una sola palabra: ¿justo o injusto?"),
                  parte("Lista antes de publicar", "No se graba: márcala en el teléfono.", "[Nombre bien escrito, según la cuenta oficial.]\n[Bandera correcta.]\n[Portada con la foto de la coronación y tres palabras.]\n[Texto con país, concurso y año: así te encuentran.]\n[Primer comentario tuyo con la pregunta.]")]
        return ["Tres aperturas grabadas: favorita, sorpresa y polémica.", "Un solo cierre que sirve para las tres.", "Proyecto armado con espacios para nombre, país, foto y respuesta.", "Confirma el resultado en la cuenta oficial antes de publicar.", f"Límite: {fecha(hora)}, {hora:%H:%M} en Chile."], partes

    def gano(self, e, gana, cl):
        nom = self.eq.corto(e)
        otras = sorted((c for c in self.rb.cands[e] if c.get("puesto") and 1 < c["puesto"] <= 5), key=lambda c: c["puesto"])[:3]
        partes = [parte("La noticia", "Foto de la coronación.", f"Ya hay resultado. {nom} se va a {gana['es']}.\n{self.quien(gana)}\n[Tu primera reacción, sin filtro: dónde estabas y qué gritaste.]"),
                  parte("Quién es", "Dos fotos: antes del concurso y en la final. " + self.ficha(gana), "Si no la venías siguiendo, tres datos.\nUno: [a qué se dedica; está en su ficha].\nDos: [su causa o su proyecto].\nTres: [cómo llegó al concurso: favorita, tapada o criticada]."),
                  parte("Cómo se definió", f"Escalera: {self.ruta(e)}." if self.ruta(e) else "Capturas de la noche.", f"Recordemos cómo se gana {nom}.\n{self.escalera(e) or 'Cortes, desfile y preguntas.'}\nElla pasó por todo eso." + (f" Las que quedaron más cerca fueron {unir(self.de(c) + (' (' + c['lugar'] + ')' if c.get('lugar') and 'unner' not in c['lugar'] else '') for c in otras)}." if otras else "")),
                  parte("El momento en que ganó", "El clip o la foto de ese momento.", "Para mí la corona se decidió en [gala, pasarela o respuesta].\nFíjate en [un detalle que la gente pudo pasar por alto].\nLe preguntaron [la pregunta], y respondió [la idea central]. Lo que me gustó de esa respuesta es [qué]."),
                  parte("El vestido", "El vestido de cuerpo entero, de frente y de espalda.", "Del vestido digo esto: [silueta y color]. Funcionó porque [razón].\n¿Era el mejor de la noche? [Sí o no]. El mejor era el de [candidata], y aun así entiendo el resultado, porque esto no es un concurso de vestidos."),
                  parte("¿Fue justo?", "A cámara, cerca.", f"Ahora lo que viniste a escuchar.\nMi podio era [tus tres]. Acerté en [cuál] y me equivoqué en [cuál].\nPara mí el resultado es [justo, discutible o injusto], porque [razón].\n{self.nota_jurado(e)}"),
                  *([parte("Chile", "Foto de la chilena en la final. " + self.ficha(cl), f"¿Y nosotros? {self.eq.nombre(cl)}: {self.lugar(cl)}.\nLo mejor de su concurso fue [momento].\nLo que nos falta para el siguiente salto es [una cosa concreta].")] if cl else []),
                  parte("Lo que viene", "A cámara.", "Ahora le toca lo difícil: un año de viajes, entrevistas y ojos encima.\nYo la quiero ver [qué te gustaría que hiciera con la corona]."),
                  parte("Cierre", "Foto de la ganadora con dos opciones.", "Entonces: ¿justo o injusto? Una palabra y una razón.\nY si tu reina era otra, dime cuál y en qué momento la perdió.")]
        return [f"Ganó {self.de(gana)}.", *([f"Más cerca quedaron {unir(c['es'] for c in otras)}."] if otras else []), "Explica dónde se decidió: gala, pasarela o respuesta.", "Reconoce qué acertaste y en qué fallaste: da credibilidad.", *([f"Chile: {self.eq.nombre(cl)}, {cl.get('lugar') or 'confirma su puesto'}."] if cl else []), "Cierra con «justo o injusto»: es lo que la gente quiere responder."], partes

    # ---------------------------------------------------------------- tendencias
    def explota(self, p, c, x):
        e, d = c["edicion"], credito(p.get("texto"))
        ed, tipo = self.rb.eds[e], {"video": "un video", "carrusel": "una serie de fotos"}.get(p["tipo"], "una foto")
        cual = datetime.fromisoformat(p["fecha"].replace("Z", "+00:00")).astimezone(TZ)
        partes = [parte("Qué subió", f"La publicación a pantalla completa. Texto original: «{corto(p.get('texto'), 220)}»" if p.get("texto") else "La publicación a pantalla completa.", f"El {fecha(cual)}, " + (f"{self.eq.nombre(c)} subió {tipo}" if p["rol"] == "candidata" else f"la cuenta {p['de']} subió {tipo} de {self.eq.nombre(c)}") + f". Y se disparó: tiene {self.eq.mil(p['likes'])} me gusta, {self.eq.coma(x)} veces lo que recibe normalmente esa cuenta.\nPara que se entienda: no es que tenga más seguidores que las demás. Es que la misma gente que ve esa cuenta todos los días reaccionó mucho más que de costumbre."),
                  parte("Quién es", self.ficha(c) or "Su foto oficial.", f"{self.quien(c)}\n" + (f"Compitió en {ed['nombre']}" + (f" y terminó en {c['lugar']}." if c.get("lugar") else ".") if (ed.get("final") or "9") < self.ahora.date().isoformat() else f"Está compitiendo por {ed['nombre']}.") + "\nLo que más me llama la atención de ella es [una cosa concreta: cómo habla, cómo camina, su historia]."),
                  parte("Míralo de nuevo", "Pausa en el segundo o la foto exacta que quieres comentar.", "Ahora mira esto con calma. Fíjate en [el segundo o la foto exacta].\nAhí está la clave: [qué pasa: una mirada, un giro, una frase, un cambio de look].\n" + (f"El look, según lo publicado, es de [marca o diseñador: su cuenta es @{d}]. Funciona porque [silueta, color o contraste]." if d else "Y el look: [silueta, color o detalle]. Funciona porque [razón].")),
                  parte("Por qué explotó", "Tres palabras en pantalla, una por razón.", "¿Por qué esta publicación y no otra? Tengo tres teorías.\nUna, el momento: [qué estaba pasando en el concurso o en su país ese día].\nDos, lo que muestra: [algo que no habíamos visto de ella].\nY tres, los comentarios: la gente está diciendo [lee dos o tres y resume la idea, sin leer nombres]."),
                  parte("¿Le sirve para ganar?", "A cámara.", f"Pregunta importante: ¿esto la acerca a la corona?\nQue una publicación explote es cariño del público, no una nota del jurado.\n{self.nota_jurado(e)}\nPero sí hay algo que cambia: ahora la van a estar mirando. Y eso es una oportunidad y un peso."),
                  parte("Mi opinión", "A cámara, cerca.", "Para mí [se lo merece, es exagerado o recién empieza], porque [razón].\nSi yo fuera de su equipo, lo próximo que haría es [un consejo concreto]."),
                  parte("Cierre", "La publicación al lado de tu cara.", "¿Tú la subes o la bajas en tu ranking después de esto?\nY dime a qué otra candidata tengo que mirar hoy.")]
        return [f"Qué pasó: {tipo} con {self.eq.coma(x)} veces su reacción habitual.", f"Quién es: {self.de(c)}, {ed['nombre']}.", "Detente en un segundo o una foto exacta: eso es lo que nadie comenta.", "Tres teorías de por qué explotó.", "Separa cariño del público y nota del jurado."], partes

    def tema(self, t, c):
        n, xs = t["tema"], t["xs"]
        d = lambda x: datetime.fromisoformat(x["fecha"].replace("Z", "+00:00")).astimezone(TZ)
        ctx = ""
        if c:
            ed = self.rb.eds[c["edicion"]]
            ctx = f"{self.quien(c)}\n" + (f"La conocimos en {ed['nombre']}" + (f", donde terminó en {c['lugar']}." if c.get("lugar") else ".") if (ed.get("final") or "9") < self.ahora.date().isoformat() else f"Es candidata en {ed['nombre']}.")
        partes = [parte("De quién hablamos", (self.ficha(c) if c else "") or "Su foto más conocida.", (ctx or f"Hoy todos nombran a {n}. Si no sabes quién es: [en una frase, quién es y por qué la conocemos].") + "\nTe hago un resumen ordenado, para que no tengas que leer diez notas."),
                  parte("El hecho", "Capturas de los titulares, con el medio a la vista:\n" + "\n".join(f"· {corto(x['titulo'], 120)} ({x['medio']}, {d(x).day} de {MESES[d(x).month - 1]})" for x in xs[:4]), f"Esto es lo que pasó: [cuenta el hecho en dos frases y con tus palabras, después de leer la nota completa].\nLo publicó {xs[0]['medio']}" + (f", y también {unir(dict.fromkeys(x['medio'] for x in xs[1:4] if x['medio'] != xs[0]['medio']))}." if len({x['medio'] for x in xs[:4]}) > 1 else ".")),
                  parte("Cómo llegamos aquí", "Línea de tiempo con dos o tres fechas.", f"Para entenderlo hay que ir un poco para atrás.\nPrimero, [qué pasó antes].\nDespués, [qué cambió].\nY en los últimos cuatro días {t['medios']} medios distintos hablaron de esto. Por eso te está apareciendo en todas partes."),
                  parte("Lo que se sabe y lo que no", "Dos columnas: «Confirmado» y «No confirmado».", "Separemos.\nConfirmado: [lo que dijo ella, la organización o un documento].\nNo confirmado: [lo que solo circula en redes o lo que dice una fuente sin nombre].\nSi algo es rumor, lo digo con esa palabra. Y si solo le hace daño a alguien, no lo repito."),
                  parte("Lo que dijo ella", "Su declaración textual, con la fuente.", "¿Y ella qué dice? [Su declaración textual, en una frase. Si no ha hablado, dilo: «hasta ahora no ha dicho nada»].\nMe importa ponerlo, porque muchas veces se cuenta la historia completa sin preguntarle a la protagonista."),
                  parte("Por qué importa", "A cámara.", "¿Por qué nos debería importar? Porque [qué cambia: para el concurso, para su país o para la próxima candidata].\n" + ("Y nos toca de cerca, porque es un tema de Chile." if t["chile"] else "Y porque esto dice bastante de cómo funciona este mundo por dentro.")),
                  parte("Mi opinión", "A cámara, cerca.", "Mi opinión es sobre el hecho, no sobre la persona.\nYo creo que [tu postura en una frase], porque [razón].\nY entiendo a quien piensa distinto, porque [el mejor argumento del otro lado]."),
                  parte("Cierre", "La pregunta en pantalla.", "¿Tú cómo lo ves? Te leo, pero con una condición: se discute la situación, no se ataca a nadie.\nSi hay novedades, hago la segunda parte.")]
        return [f"Tema: {n}. {t['medios']} medios en cuatro días.", f"Titular más nuevo: «{corto(xs[0]['titulo'], 110)}» ({xs[0]['medio']}).", "Lee la nota completa antes de grabar y cuenta el hecho con tus palabras.", "Separa lo confirmado de lo que solo circula.", "Incluye lo que dijo ella, o di que no ha hablado.", "Opina sobre el hecho, nunca sobre la persona."], partes

    # ---------------------------------------------------------------- chile
    def chilena(self, e, c, suyos, dia, faltan):
        nom, final = self.eq.corto(e), datetime.fromisoformat(self.rb.eds[e]["final"])
        partes = [parte("Dónde estamos", f"Texto: «Día {dia}». Mapa o imagen de la sede.", f"Día {dia} de {nom}. {'Faltan' if faltan != 1 else 'Falta'} {faltan} {'días' if faltan != 1 else 'día'} para la final, que es el {fecha(final)}, y esto es lo que pasó con la nuestra.\n{self.quien(c)}")]
        for i, p in enumerate(suyos[:3]):
            cu, d = datetime.fromisoformat(p["fecha"].replace("Z", "+00:00")).astimezone(TZ), credito(p.get("texto"))
            x = self.eq.imp.get(p["id"])
            autor = "ella" if p["rol"] == "candidata" else f"la cuenta {p['de']}"
            partes.append(parte(["Lo más fuerte", "Lo segundo", "Y además"][i], f"Esa publicación ({self.eq.reaccion(p)})." + (f" Texto original: «{corto(p['texto'], 200)}»" if p.get("texto") else ""),
                                (["Partamos por lo que más reacción tuvo.", "También hubo esto.", "Y un detalle más."][i]) + f" El {fecha(cu)}, {autor} publicó {({'video': 'un video', 'carrusel': 'una serie de fotos'}).get(p['tipo'], 'una foto')}: [cuenta qué se ve, en una frase].\n" +
                                (f"El look es de [marca o diseñador: su cuenta es @{d}]. " if d else "") + "Lo que me gustó: [un detalle concreto]." + (f"\nSu gente reaccionó más que de costumbre: {self.eq.coma(x)} veces su promedio." if x and x >= 1.3 else "")))
        if not suyos:
            partes.append(parte("Qué hizo", "Sus historias de hoy: guárdalas antes de que venzan.", "Hoy no ha publicado en su perfil, así que hay que ir a las historias.\nLo que se alcanza a ver: [qué actividad tuvo, qué se puso y con quién estaba].\nY lo que me llamó la atención: [un detalle]."))
        partes.append(parte("Fuerte y por mejorar", "Dos columnas en pantalla.", "Mi reporte, con cariño y con honestidad.\nFuerte: [una cosa concreta que está haciendo mejor que otras].\nPor mejorar: [una cosa que todavía se puede corregir: volumen de voz, color, presencia en redes].\nY digo «todavía» porque queda concurso."))
        if self.pases(e):
            partes.append(parte("Cómo puede avanzar", f"Escalera: {self.ruta(e)}.", f"¿Cuáles son sus caminos? En {nom} hay pases directos.\n" + "\n".join(self.pases(e)[:3]) + "\nEl que veo más posible para ella es [cuál], porque [razón]."))
        rivales = [q for q, _ in self.destacadas(e, 4) if q["id"] != c["id"] and q["region"] == c["region"]][:2]
        if rivales:
            partes.append(parte("A quién tiene al lado", "Fotos de las otras candidatas de la región.", f"De la misma región, la que más ruido está haciendo es {self.de(rivales[0])}." + (f" También {self.de(rivales[1])}." if len(rivales) > 1 else "") + "\nNo es para compararlas a ellas, es para saber qué tan alto está el nivel. Y está alto."))
        partes += self.viene(e)
        partes.append(parte("Cierre", "Su foto con «¿Le tienes fe?».", "¿Le tienes fe? Del uno al siete, ¿qué nota le pones hasta ahora?\nMañana, otro reporte. Sígueme para no perdértelo."))
        return [f"Día {dia}: faltan {faltan} para la final del {fecha(final)}.", f"{len(suyos)} publicaciones suyas o sobre ella en 48 horas." if suyos else "Sin material nuevo en el perfil: revisa sus historias.", "Un punto fuerte y uno por mejorar, siempre concretos.", *([f"Sus caminos: {unir(p['nombre'] for p in self.fmt(e)['pases'][:3])}."] if self.pases(e) else []), "Es una serie: mismo formato y misma hora todos los días."], partes

    # ---------------------------------------------------------------- referentes
    def ref(self, r, x, limpio, veces):
        cu = datetime.fromisoformat(x["fecha"].replace("Z", "+00:00")).astimezone(TZ)
        partes = [parte("Antes de grabar", f"Mira el video original de {r['nombre']}. Dura {x['dur']} segundos." if x.get("dur") else f"Mira el video original de {r['nombre']}.", f"[No lo copies: toma el tema y cambia el ángulo.]\n[Qué hizo esa cuenta: «{limpio}», el {fecha(cu)}. Rindió {self.eq.coma(veces)} veces lo habitual.]\n[Qué le funciona: {r['copiar'].rstrip('.')}.]\n[Elige uno de los tres ángulos de abajo y deja marcado solo ese.]"),
                  parte("El tema, en una frase", "Una imagen que muestre el tema sin explicarlo.", "Todo el mundo está hablando de [el tema, en cinco palabras].\nTe cuento qué pasó: [el hecho en dos frases, con la fecha y el lugar].\nY ahora, lo que nadie está diciendo."),
                  parte("Ángulo A: el diseño", "Acercamientos a la tela, el corte o el color. Dibuja encima.", "Yo lo miro como diseño. Fíjate primero en [silueta], después en [tela o costura] y al final en [color].\nLa decisión más inteligente fue [cuál]. La más arriesgada, [cuál].\nSi me lo hubieran encargado a mí, cambiaría [una cosa], porque [razón]."),
                  parte("Ángulo B: Chile", "Foto de la candidata o del caso chileno.", "¿Y qué tiene que ver con nosotros? Más de lo que parece.\nEn Chile pasó algo parecido con [caso, nombre y año].\nLa diferencia es que [qué se hizo distinto]. Y por eso [consecuencia].\nLo que podríamos aprender es [una idea concreta].", True),
                  parte("Ángulo C: la regla", "Captura de las etapas del concurso.", "Hay una regla que explica todo esto y casi nadie la nombra: [la regla].\nFunciona así: [en dos pasos].\nPor eso, cuando ves [el resultado], no es suerte ni robo: es [explicación].", True),
                  parte("Lo que pienso", "A cámara, cerca.", "Mi opinión, sin rodeos: [una frase que se pueda discutir].\nLo digo porque [la razón, con un ejemplo que se pueda ver en pantalla].\nY si me equivoco, me gustaría que me mostraras [qué te haría cambiar de idea]."),
                  parte("Cierre", "La pregunta escrita hasta el final.", "Una pregunta que se responde con un nombre: ¿quién lo hizo mejor que nadie? Lo dejo abajo y te contesto.")]
        return [f"Referencia: {r['nombre']}, {self.eq.coma(veces)} veces lo habitual de esa cuenta.", f"Lo que le funciona: {corto(r['copiar'], 140)}", "Tres ángulos listos: diseño, Chile o la regla. Usa uno solo.", "No repitas sus frases ni su edición: da crédito si muestras su video.", "Cierra con una pregunta que se responda con un nombre."], partes

    # ---------------------------------------------------------------- banco
    def rellenar(self, texto, lista):
        """{lista} son los datos del año; {etapas:mcosmo}, {pases:mcosmo} y {criterios:mcosmo} salen de formatos.json."""
        def f(m):
            c = self.formatos[m[2]]
            if m[1] == "etapas":
                return hablada([x for x in c["etapas"] if x["n"] != "1"])
            return "\n".join(f"{p['nombre']}: {minuscula(p['como'])} Lleva al {p['a']}." for p in c["pases"]) if m[1] == "pases" else "\n".join([c["criterios"]["texto"], *c["criterios"]["lista"]])
        return re.sub(r"\{(etapas|pases|criterios):(\w+)\}", f, texto.replace("{lista}", "\n".join(lista)).replace("{n}", str(len(lista))))

    def banco(self, x, lista):
        return [self.rellenar(r, lista) for r in x["resumen"]], [parte(p["t"], self.rellenar(p["m"], lista), self.rellenar(p["x"], lista)) for p in x["partes"]]
