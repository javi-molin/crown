"""Normalización de nombres y países, y clasificación de publicaciones."""
import html
import re
import unicodedata

from . import almacen

_TR = str.maketrans({"ø": "o", "Ø": "O", "ł": "l", "Ł": "L", "đ": "d", "Đ": "D", "ß": "ss", "ı": "i", "æ": "ae", "Æ": "AE", "œ": "oe", "ð": "d", "þ": "th", "’": "'"})


def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").translate(_TR))
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", norm(s)).strip("-")


def partes(nombre, minimo=3):
    return [p for p in re.split(r"[^a-z]+", norm(nombre)) if len(p) >= minimo]


def plano(h):
    """HTML → texto."""
    h = re.sub(r"<(script|style|svg)\b.*?</\1>", " ", h, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


# ------------------------------------------------------------------ países
ALIAS = {
    "usa": "united states", "u.s.a.": "united states", "us": "united states", "united states of america": "united states",
    "uk": "great britain", "united kingdom": "great britain", "korea": "south korea", "republic of korea": "south korea",
    "turkiye": "turkey", "czechia": "czech republic", "slovak republic": "slovakia", "chinese taipei": "taiwan",
    "northern marianas": "northern mariana islands", "us virgin islands": "united states virgin islands",
    "u.s. virgin islands": "united states virgin islands", "the bahamas": "bahamas", "the gambia": "gambia",
    "the netherlands": "netherlands", "holland": "netherlands", "the philippines": "philippines", "reunion island": "reunion",
    "dr congo": "democratic republic of the congo", "democratic republic of congo": "democratic republic of the congo",
    "congo dr": "democratic republic of the congo", "ivory coast": "cote d'ivoire", "swaziland": "eswatini", "burma": "myanmar",
    "macao": "macau", "macau sar": "macau", "hong kong sar": "hong kong", "viet nam": "vietnam", "cabo verde": "cape verde",
    "bosnia & herzegovina": "bosnia and herzegovina", "bosnia": "bosnia and herzegovina", "trinidad & tobago": "trinidad and tobago",
    "st. lucia": "saint lucia", "st lucia": "saint lucia", "state of palestine": "palestine", "timor-leste": "east timor",
    "turks and caicos": "turks and caicos islands", "northern ireland uk": "northern ireland",
}
# Naciones que compiten por separado y no tienen código propio de dos letras.
EXTRA = {"england": ["Inglaterra", "gbeng", "Europa"], "scotland": ["Escocia", "gbsct", "Europa"], "wales": ["Gales", "gbwls", "Europa"],
         "northern ireland": ["Irlanda del Norte", "", "Europa"], "great britain": ["Gran Bretaña", "GB", "Europa"],
         "kosovo": ["Kosovo", "XK", "Europa"], "africa": ["África", "", "África"], "asia": ["Asia", "", "Asia"]}
_PAISES = None


def clave_pais(nombre):
    n = re.sub(r"\s+", " ", norm(nombre)).strip(" .*")
    return ALIAS.get(n, n)


def pais(nombre):
    """→ {'pais','es','iso','region','slug'}. Los desconocidos conservan su nombre original."""
    global _PAISES
    if _PAISES is None:
        _PAISES = {}
        for en, v in almacen.config("paises.json").items():
            _PAISES.setdefault(norm(en), v)
    k = clave_pais(nombre)
    es, iso, region = EXTRA.get(k) or _PAISES.get(k) or [nombre.strip(), "", ""]
    limpio = nombre.strip().title() if nombre.isupper() and len(nombre) > 3 else nombre.strip()
    return {"pais": limpio, "es": es, "iso": iso, "region": region, "slug": slug(k)}


def terminos_pais(c):
    return [t for t in {norm(c["pais"]), norm(c["es"])} if len(t) > 2]


# ------------------------------------------------------------------ reconocer a la candidata en un texto
def patron_nombre(nombre):
    """Nombre completo, o primer nombre + último apellido con hasta dos palabras entre medio."""
    p = partes(nombre, 2)
    if len(p) < 2:
        return None
    entero = r"[\W_]+".join(p)
    return re.compile(rf"(?<![a-z])(?:{entero}|{p[0]}[\W_]+(?:[a-z]+[\W_]+){{0,2}}{p[-1]})(?![a-z])")


def patron_titulo(c):
    """'Miss Chile', 'Miss Universe Chile', 'Miss Universo Chile', '#MissUniverseChile'."""
    ts = "|".join(re.escape(t).replace(r"\ ", r"[\W_]*") for t in sorted(terminos_pais(c), key=len, reverse=True))
    return re.compile(rf"miss[\W_]*(?:univers[eo]|world|mundo|interna[ct]ional|earth|grand(?:[\W_]*international)?|supranational|cosmo|charm)?[\W_]*(?:{ts})(?![a-z])") if ts else None


BANDERA = re.compile("[\U0001F1E6-\U0001F1FF]{2}|\U0001F3F4[\U000E0061-\U000E007A]+")


def paises_por_bandera(texto, anfitrion=None):
    """ISO de los países cuya bandera aparece en el texto. La del anfitrión suele marcar el lugar ("📍 Tokyo, Japan 🇯🇵"),
    así que solo cuenta si está sola en su línea junto al nombre del país."""
    vistos, local = [], False
    for linea in texto.splitlines():
        if "📍" in linea:
            continue
        for b in BANDERA.findall(linea):
            iso = "".join(chr(ord(x) - 0x1F1E6 + 65) for x in b) if len(b) == 2 else "".join(chr(ord(x) - 0xE0000) for x in b[1:])
            if iso == anfitrion:
                local = local or (pais(BANDERA.sub("", linea).strip(" -|:•")) or {}).get("iso") == iso
            elif iso not in vistos:
                vistos.append(iso)
    return vistos or ([anfitrion] if local else [])


# ------------------------------------------------------------------ categorías
CATEGORIAS = [
    ("retrato", "Retrato oficial", r"official (portrait|photo|headshot)|headshot|retratos? oficial|fotos? oficial|glamshot"),
    ("bano", "Traje de baño", r"swimsuit|swimwear|swim suit|traje de bano|banador|bikini|beach ?wear"),
    ("tipico", "Traje típico", r"national costume|nat ?cos(tume)?\b|traje (tipico|nacional)|traje de fantasia|#?nationalcostume"),
    ("gala", "Vestido de gala", r"evening gown|\bgowns?\b|vestido de gala|traje de gala|vestido de noche"),
    ("pasarela", "Pasarela", r"runway|catwalk|pasarela|fashion (show|week)|desfile"),
    ("entrevista", "Entrevista", r"interview|entrevista|q ?& ?a\b|speech|discurso|respuesta|question and answer|closed.door"),
    ("ensayo", "Ensayos y backstage", r"rehears|ensayo|backstage|behind the scenes|\bbts\b|detras de camaras"),
    ("coronacion", "Coronación y resultados", r"crowned|crowning|coronacion|coronada|first walk|runner.up|finalist|semifinal|\btop ?\d+\b|ganadora|winner"),
    ("social", "Causa social", r"advocacy|charity|foundation|fundacion|beauty with a purpose|voluntari|volunteer|donat|causa social"),
]


def categorias(txt):
    t = norm(txt)
    return [cid for cid, _, rx in CATEGORIAS if re.search(rx, t)]


PROMO = re.compile(r"\bvot(e|ez|a|en|ar|ing|ing now)\b|votaci[oó]n|giveaway|sorteo|tickets? (on sale|available)|boletos|promo code|discount|descuento|countdown", re.I)

BELLEZA = re.compile(r"\bmiss(es)?\b|\bmisters?\b|\bqueens?\b|\breinas?\b|pageant|beauty|belleza|coronaci[oó]n|\bcoronad[ao]|crowned|\bsashe?s?\b|certamen|cert[aá]menes|reinado|binibini|titleholder|candidatas?\b", re.I)

# Google mezcla noticias que solo comparten una palabra. En inglés "miss" también es perderse algo ("to miss the World Cup")
# y "Ole Miss" es una universidad: el titular tiene que nombrar un certamen, no solo traer la palabra.
_TITULO = r"(Univers[eo]|Cosmo|Earth|Tierra|Charm|Supranational|Supranacional|Global|Globe|Grand|International|Internacional|America|USA|(World|Mundo)(?!s?\s+(Cup|Champ|Junior|Series|Title|Tour)))"
_CERTAMEN = re.compile(r"pageant|beauty (queen|contest|title|hopes)|(reina|concurso|certamen|corona)s? de (la )?belleza|coronaci[oó]n|\bcoronation|certamen|cert[aá]menes|reinado|binibini|titleholder|\breinas? (del?|nacional|universal)\b|candidatas? al? |\b(mister|mr|misters)\s+(?=[a-z])(?!and\b)", re.I)
_MISS_TITULO = re.compile(r"\b(Miss|MISS|miss)(es|ES)?\s+(\w+\s+)?" + _TITULO + r"\b")
_MISS_VERBO = re.compile(r"\b(ole|to|will|would|could|can|can['’]t|may|might|must|not|don['’]t|didn['’]t|never|won['’]t|shouldn['’]t|you|we|they|i|and|or|near|cannot|should|always|players|qb)[\s-]+miss\b", re.I)
_MISS_NOMBRE = re.compile(r"\bM(iss|ISS)(es|ES)?\s+(?!(Rest|Out|Entire|Several|Games?|Season|Time|Start|Remainder|Playoffs?|Match(es)?|Next|The|This|These|Your|His|Her|Their|An?|Any|Last|First|Final|Part|Most)\b)[A-ZÁÉÍÓÚÑ]")


def de_certamen(titulo):
    """¿El titular habla de un certamen?"""
    if re.search(r"\bmiss\s+(17|teen|junior|niñ)|\b(little|mini|kids|pre-?teen|infantil)\b|\b(five|six|seven|eight|nine|ten|eleven|twelve)-year-old", titulo, re.I):   # concursos de menores: fuera
        return False
    return bool(_CERTAMEN.search(titulo) or any(x.group(1) != "miss" or not _MISS_VERBO.search(titulo) for x in _MISS_TITULO.finditer(titulo))
                or _MISS_NOMBRE.search(_MISS_VERBO.sub(" ", titulo)))
