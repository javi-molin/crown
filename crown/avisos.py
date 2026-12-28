"""Avisos al teléfono: decide qué merece interrumpir y lo envía por Web Push.

El robot escribe `avisos.json` (la lista que muestra el panel) y lanza el flujo «Avisos» con los que hay que enviar. Ese flujo
es el único que lee el secreto AVISOS: la clave y la dirección del teléfono, que el panel genera al activar los avisos.

    python -m crown.avisos <id,id,…>   envía esos avisos
    python -m crown.avisos prueba      envía uno de prueba"""
import base64
import hashlib
import json
import os
import re
import sys
import time
import urllib.parse
from collections import Counter
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from . import almacen, github, red
from .texto import de_certamen, norm

TZ = ZoneInfo("America/Santiago")
# hechos que cambian algo: basta un medio
GRAVE = re.compile(r"destitu|destron|dethron|renunci(?!ar a )|\bresign|descalific|disqualif|expuls|\bexpel|le quit\w+ la corona|pierde (?:la|su) corona|stripped of|loses? (?:her |the )?(?:crown|title)|compr\w+ la corona|fraude|\bfraud|amañ|amana|rigged|robo de corona|se retira|abandona (?:el |la )|withdr[ae]w|queda fuera de (?!las? (?:semi|fin)|los? (?:semi|fin)|el top|el cuadro)|revoca|rompe con|cancela(?:da|n|do)? (?:el|la|su)|cancel(?:s|led|ed) (?:the|its)|license terminated|pierde la franquicia")
COMUNES = set("miss mister universe universo world mundo cosmo grand international internacional earth supranational charm globe global chile mexico honduras peru colombia venezuela brasil brazil puerto rico costa rica the los las una tras her his con por que quien after new power official pageant beauty queen reina corona crown estados unidos all stars".split())
# ruido: discusión sin un hecho nuevo claro. Hacen falta dos medios
SUAVE = re.compile(r"polemic|controvers|escandal|scandal|acus|accus|backlash|critic|boicot|boycott|disculp|apolog|rechaz|desaire|denunci|demanda|lawsuit")
COMUNICADO = re.compile(r"\b(?:official statement|statement (?:from|regarding)|press statement|comunicado|declaracion oficial|aclaracion|aclaramos|we (?:would like to )?clarify|regarding the recent)\b")
OPINION = re.compile(r"^\s*(?:opini[oó]n|columna|editorial)\b|#\w+\s*\|", re.I)
SIEMPRE = {"resultado"}          # ni la noche los detiene
TOPE = {"polemica": 4, "chile": 3, "video": 3}   # por día


def _f(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(timezone.utc)


def _corto(t, n):
    t = " ".join(t.split())
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0].rstrip(" ,.;:¡¿") + "…"


def _hora(d):
    return f"{d.astimezone(TZ):%H:%M}"


# ------------------------------------------------------------------ qué merece un aviso
def candidatos(rb, ideas, fechas, mio, delicado, horas=30):
    """[(clave, tipo, título, texto, enlace, fecha si no es ahora)] de lo que está pasando."""
    out, l = [], rb.ahora.astimezone(TZ)
    hoy, reciente = l.date().isoformat(), (rb.ahora - timedelta(hours=horas)).isoformat()

    # polémicas en la prensa, agrupadas por persona o por concurso
    grupos, xs_, veces = {}, [], Counter()
    for x in [*rb.noticias, *rb.chile]:
        t = norm(x["titulo"])
        if x["fecha"] < reciente or OPINION.search(x["titulo"]) or not (GRAVE.search(t) or SUAVE.search(t)) or not (x.get("quien") or x.get("nombra") or de_certamen(x["titulo"])):
            continue
        xs_.append(x)
        veces.update(_nombres(x["titulo"]))
    for x in xs_:
        propio = max((n for n in _nombres(x["titulo"]) if veces[n] > 1), key=lambda n: veces[n], default=None)   # el nombre que repiten varios titulares
        grupos.setdefault((x.get("quien") or x.get("nombra") or [None])[0] or propio or _tema(norm(x["titulo"])), []).append(x)
    for q, xs in grupos.items():
        xs.sort(key=lambda x: x["fecha"], reverse=True)
        graves = [x for x in xs if GRAVE.search(norm(x["titulo"]))]
        if not graves and len({x["medio"] for x in xs}) < 2:
            continue
        x = (graves or xs)[0]
        medios = len({y["medio"] for y in xs})
        fuente = f"{x['medio']}" + (f" y {medios - 1} más" if medios > 1 else "") + "."
        out.append(("\n".join([f"pol|{'g' if graves else 's'}", q, *(y["url"] for y in xs)]), "polemica", _corto(x["titulo"], 90), f"{fuente} " + ("Tema delicado: infórmate, pero no lo uses como contenido." if delicado(norm(x["titulo"])) else "Lee la nota completa antes de grabar."), x["url"], x["fecha"]))

    # comunicados de las cuentas oficiales
    for p in rb.posts.values():
        if p["fecha"] >= reciente and p.get("rol") in ("oficial", "nacional", "organizacion") and p["tipo"] != "historia" and COMUNICADO.search(norm(p["texto"])[:400]):
            out.append((f"com|{p['id']}", "polemica", f"Comunicado de @{p['de']}", _corto(p["texto"], 140), p["url"], p["fecha"]))

    # reina nueva
    for e, cs in rb.cands.items():
        f = rb.eds.get(e, {}).get("final")
        g = next((c for c in cs if c.get("puesto") == 1), None)
        if g and f and 0 <= (rb.hoy - datetime.fromisoformat(f).date()).days <= 1:
            cl = next((c for c in cs if c["slug"] == "chile"), None)
            out.append((f"gana|{e}", "resultado", f"Ganó {g['es']}: {g['nombre']}", f"{rb.eds[e]['nombre']}." + (f" Chile: {cl.get('lugar') or 'sin puesto registrado'}." if cl else "") + " Confírmalo en la cuenta oficial y graba ya.", "#/sugerencias"))

    # Chile: un nombre que varios medios repiten hoy
    for t in ideas["temas"]:
        if t["chile"] and t["hoy"] >= 2 and not t["delicado"]:
            out.append((f"cl|{t['tema']}|{t['xs'][0]['fecha'][:10]}", "chile", f"Se habla de {t['tema']}", f"{_corto(t['xs'][0]['titulo'], 110)} ({t['xs'][0]['medio']})", "#/chile"))

    # agenda
    nombre = lambda x: rb.conc[x["conc"]]["nombre"] if x["conc"] in rb.conc else x.get("de", "")
    de_hoy = [x for x in fechas if len(x["d"]) == 10 and x["d"] <= hoy <= x["h"] and x["via"] != "estimado"]
    vence = sorted((s for s in ideas["sugerencias"] if _f(s["hasta"]).astimezone(TZ).date().isoformat() == hoy), key=lambda s: -s["puntos"])
    if (l.hour, l.minute) >= (8, 30) and l.hour < 12 and (de_hoy or vence):
        ev = ", ".join(f"{x['t']}{' a las ' + _hora(_f(x['cuando'])) if x.get('cuando') else ''}" for x in de_hoy[:2])
        out.append((f"dia|{hoy}", "agenda", f"Hoy: {_corto(ev, 70)} ({nombre(de_hoy[0])})" if de_hoy else "Qué grabar hoy", (f"Lo primero: {_corto(vence[0]['titulo'], 80)}. " if vence else "") + (f"{len(vence)} ideas vencen hoy." if len(vence) > 1 else ""), "#/calendario" if de_hoy else "#/sugerencias"))
    for x in fechas:
        if not x.get("cuando"):
            continue
        c = _f(x["cuando"])
        a = c - timedelta(hours=1)
        if not 8 <= a.astimezone(TZ).hour < 23 and x["tipo"] != "final":   # de madrugada: se avisa la noche anterior
            la = c.astimezone(TZ)
            a = (la if la.hour >= 23 else la - timedelta(days=1)).replace(hour=22, minute=0).astimezone(timezone.utc)
        if a <= rb.ahora < c:
            out.append((f"ev|{x['id']}", "resultado" if x["tipo"] == "final" else "agenda", f"{x['t']} de {nombre(x)} a las {_hora(c)}", "Hora de Chile. " + ("Deja abiertos el panel y la edición de la ganadora." if x["tipo"] == "final" else "Ten lista la cámara."), "#/calendario"))
    if 19 <= l.hour < 22:
        ya = [s for s in vence if _f(s["hasta"]) - rb.ahora >= timedelta(hours=1) and s["puntos"] >= 80]
        if ya:
            out.append((f"plazo|{hoy}", "plazo", f"Todavía alcanzas: {_corto(ya[0]['titulo'], 70)}", f"Súbelo antes de las {_hora(_f(ya[0]['hasta']))}." + (f" Hay {len(ya) - 1} más por vencer." if len(ya) > 1 else ""), "#/sugerencias"))

    # tus videos
    for a in mio.get("avisos", []):
        if a["tipo"] == "sube":
            v = next((v for v in mio["videos"] if v["id"] == a["id"]), {})
            out.append((f"mio|{a['id']}", "video", "Un video tuyo está despegando", f"«{_corto(v.get('texto') or 'Sin texto', 60)}». {a['texto']}", "#/miperfil"))
    return out


def _nombres(titulo):
    """Pares de palabras con mayúscula que no son del concurso: «Yariela García»."""
    return {norm(f"{a} {b}") for a, b in re.findall(r"(?=\b([A-ZÁÉÍÓÚÑ][a-záéíóúñü]{2,}) ([A-ZÁÉÍÓÚÑ][a-záéíóúñü]{2,}))", titulo) if not {norm(a), norm(b)} & COMUNES}


def _visto(est, clave, ahora):
    """Una polémica ya se avisó si repite una nota conocida o si su protagonista sigue en la prensa desde el último aviso.
    Pasado un día de silencio, algo nuevo de la misma persona sí se avisa. Si una crítica se vuelve un hecho grave, también."""
    v, ayer = est["vistos"], (ahora - timedelta(hours=24)).isoformat()
    tipo, *ks = clave.split("\n")
    if not ks:
        return clave in v
    niveles = [tipo] if tipo == "pol|g" else ["pol|s", "pol|g"]
    return any(v.get(f"{n}|{ks[0]}", "") >= ayer or any(f"{n}|{u}" in v for u in ks[1:]) for n in niveles)


def _marcar(est, clave, ahora):
    tipo, *ks = clave.split("\n")
    est["vistos"].update({k: ahora.isoformat() for k in ([f"{tipo}|{x}" for x in ks] or [clave])})


def _tema(t):
    """Sin una persona reconocida, el grupo es el concurso y el país: así dos medios que cuentan lo mismo dan un solo aviso."""
    k = re.findall(r"miss (?:universe|universo|world|mundo|grand|cosmo|earth|international|supranational|charm|globe|global)", t)
    p = re.findall(r"\b(?:mexico|honduras|peru|colombia|venezuela|brasil|brazil|argentina|chile|ecuador|bolivia|guatemala|nicaragua|panama|filipinas|philippines|tailandia|thailand|vietnam|india|nigeria|espana|spain|usa|puerto rico|costa rica|el salvador|paraguay|uruguay|cuba|dominicana)\b", t)
    return "|".join([*k[:1], *p[:1]]) or t[:60]


def armar(rb, ideas, fechas, mio, delicado):
    """Suma lo nuevo a avisos.json. Lo que toca de noche queda pendiente hasta las 8. Devuelve la lista completa."""
    d, est = almacen.leer("avisos.json", {"lista": []}), rb.est.setdefault("avisos", {"vistos": {}, "pend": []})
    primera, l, hoy = not est.get("listo"), rb.ahora.astimezone(TZ), rb.ahora.astimezone(TZ).date()
    usados = {}
    for x in d["lista"]:
        if _f(x["cuando"]).astimezone(TZ).date() == hoy:
            usados[x["tipo"]] = usados.get(x["tipo"], 0) + 1
    # al estrenar, la lista parte con las polémicas de la semana, sin enviarlas
    for clave, tipo, t, b, u, *f in candidatos(rb, ideas, fechas, mio, delicado, 24 * 8 if primera else 30):
        if _visto(est, clave, rb.ahora):
            _marcar(est, clave, rb.ahora)   # mientras siga vigente no se repite
            continue
        if usados.get(tipo, 0) >= (12 if primera else TOPE.get(tipo, 9)):
            continue
        _marcar(est, clave, rb.ahora)
        i = hashlib.sha1(clave.encode()).hexdigest()[:10]
        d["lista"].insert(0, {"id": i, "tipo": tipo, "t": t, "b": b.strip(), "u": u, "cuando": f[0] if primera and f else rb.ahora.isoformat()})
        usados[tipo] = usados.get(tipo, 0) + 1
        if not primera or tipo in ("agenda", "plazo", "resultado"):   # al estrenar no se avisa lo que ya era conocido
            est["pend"].append(i)
    corte = (rb.ahora - timedelta(days=10)).isoformat()
    est["vistos"] = {k: v for k, v in est["vistos"].items() if v >= corte}
    est["listo"] = True
    d["lista"].sort(key=lambda x: _f(x["cuando"]), reverse=True)
    d["lista"] = d["lista"][:80]
    d["hecho"] = rb.ahora.isoformat()
    almacen.guardar("avisos.json", d)
    return d["lista"]


def despachar(rb):
    """Lanza el envío de lo pendiente. Va después de publicar los datos: el flujo los lee de ahí."""
    est, l = rb.est.get("avisos") or {"pend": []}, rb.ahora.astimezone(TZ)
    tipos = {x["id"]: x for x in almacen.leer("avisos.json", {"lista": []})["lista"]}
    dormida = not 8 <= l.hour < 23
    van = [i for i in est["pend"] if i in tipos and (not dormida or tipos[i]["tipo"] in SIEMPRE)]
    van = [i for i in van if tipos[i]["tipo"] != "agenda" or rb.ahora - _f(tipos[i]["cuando"]) < timedelta(hours=3)][:6]
    if van and rb.publicar:
        github.api("actions/workflows/avisos.yml/dispatches", "POST", {"ref": "main", "inputs": {"ids": ",".join(van)}})
        est["pend"] = [i for i in est["pend"] if i not in van and i in tipos]
        rb.nota("Avisos al teléfono", True, len(van), "enviados al flujo «Avisos»")


# ------------------------------------------------------------------ envío: RFC 8291 (cifrado) y RFC 8292 (firma)
def _b(x):
    return base64.urlsafe_b64decode(x + "=" * (-len(x) % 4))


def _t(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _privada(d):
    from cryptography.hazmat.primitives.asymmetric import ec
    return ec.derive_private_key(int.from_bytes(_b(d), "big"), ec.SECP256R1())


def _punto(k):
    from cryptography.hazmat.primitives import serialization as s
    return k.public_key().public_bytes(s.Encoding.X962, s.PublicFormat.UncompressedPoint)


def cifrar(texto, p256dh, auth, sal=None, efimera=None):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    hk = lambda n, sal, info, ikm: HKDF(hashes.SHA256(), n, sal, info).derive(ikm)
    ua, sal = _b(p256dh), sal or os.urandom(16)
    k = efimera or ec.generate_private_key(ec.SECP256R1())
    comun = k.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua))
    ikm = hk(32, _b(auth), b"WebPush: info\0" + ua + _punto(k), comun)
    clave, nonce = hk(16, sal, b"Content-Encoding: aes128gcm\0", ikm), hk(12, sal, b"Content-Encoding: nonce\0", ikm)
    return sal + (4096).to_bytes(4, "big") + bytes([65]) + _punto(k) + AESGCM(clave).encrypt(nonce, texto + b"\2", None)


def firma(endpoint, d, ahora=None):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec, utils
    u, k = urllib.parse.urlsplit(endpoint), _privada(d)
    cuerpo = ".".join(_t(json.dumps(x, separators=(",", ":")).encode()) for x in ({"typ": "JWT", "alg": "ES256"}, {"aud": f"{u.scheme}://{u.netloc}", "exp": int(ahora or time.time()) + 12 * 3600, "sub": "mailto:avisos@example.com"}))
    r, s = utils.decode_dss_signature(k.sign(cuerpo.encode(), ec.ECDSA(hashes.SHA256())))
    return f"vapid t={cuerpo}.{_t(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}, k={_t(_punto(k))}"


def enviar(sus, x):
    cuerpo = cifrar(json.dumps({k: x[k] for k in ("id", "t", "b", "u", "tipo")}, ensure_ascii=False).encode(), sus["u"], sus["a"])
    red.pedir(sus["e"], timeout=20, intentos=3, metodo="POST", data=cuerpo, headers={"Authorization": firma(sus["e"], sus["k"]), "Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream",
                                                                                      "TTL": "43200", "Urgency": "high", "User-Agent": "avisos/1.0", "Accept-Encoding": "identity"})


def leer_clave(txt):
    """El secreto tal como lo copia el panel. Tolera espacios y saltos de línea al pegar."""
    s = json.loads(_b(re.sub(r"\s", "", txt)))
    if not str(s.get("e", "")).startswith("https://") or not all(s.get(k) for k in ("k", "u", "a")):
        raise ValueError("faltan datos")
    return s


def main(pedido):
    txt = os.environ.get("AVISOS") or ""
    if not txt.strip():
        print("Los avisos no están activados: falta el secreto AVISOS.")
        return 1 if pedido == "prueba" else 0
    try:
        sus = leer_clave(txt)
    except Exception:
        print("El secreto AVISOS está incompleto. Cópialo de nuevo desde el panel.")
        return 1
    if pedido == "prueba":
        xs = [{"id": "prueba", "tipo": "prueba", "t": "Los avisos funcionan", "b": "Desde ahora te llega aquí lo importante.", "u": "#/avisos"}]
    else:
        ids = pedido.split(",")
        xs = [x for x in almacen.leer("avisos.json", {"lista": []})["lista"] if x["id"] in ids and x["tipo"] in sus.get("q", [x["tipo"]])][::-1]
    mal = 0
    for x in xs:
        try:
            enviar(sus, x)
        except red.ErrorHTTP as e:
            mal += 1
            print("El teléfono ya no recibe avisos: actívalos de nuevo en el panel." if e.codigo in (404, 410) else f"No se pudo enviar (código {e.codigo}): {re.sub(r'https?://[^ ]+', '', str(e.cuerpo))[:120]}")
    print(f"{len(xs) - mal} de {len(xs)} enviados")
    return 1 if mal else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "prueba"))
