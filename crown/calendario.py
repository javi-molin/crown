"""Todo lo que tiene fecha, en hora de Chile, en un solo archivo para el calendario del panel."""
import hashlib
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from . import chile

TZ = ZoneInfo("America/Santiago")


def _id(*x):
    return hashlib.sha1("|".join(map(str, x)).encode()).hexdigest()[:10]


def armar(rb, agendas):
    """[{id, d, h, t, conc, ed, ...}] ordenado. `d` y `h` son días de Chile.

    Sin hora publicada no se inventa una: se deja la fecha del lugar y a qué hora de Chile caería si parte a las 20:00 allá,
    que es cuando suelen ser las galas y las pruebas."""
    out, corte = [], (rb.hoy - timedelta(days=45)).isoformat()
    for e, det in agendas.items():
        z, x_ed = ZoneInfo(det["zona"]), rb.eds[e]
        for x in det["agenda"]:
            if x["h"] < corte:
                continue
            f = {"id": _id(e, x["d"], x["titulo"]), "ed": e, "conc": x_ed["concurso"], "t": x["titulo"], "tipo": "final" if x.get("prueba") == "final" else x["tipo"], "via": x["via"],
                 "nota": x.get("nota"), "url": x.get("url"), "lugar": (x_ed.get("sede") or "").split(",")[-1].strip() or None}
            if x.get("cuando"):
                l = datetime.fromisoformat(x["cuando"]).astimezone(TZ)
                f.update(cuando=x["cuando"], d=l.date().isoformat(), h=l.date().isoformat())
            else:
                de_noche = [datetime.fromisoformat(x[k]).replace(hour=20, tzinfo=z).astimezone(TZ) for k in ("d", "h")]
                f.update(d=de_noche[0].date().isoformat(), h=de_noche[1].date().isoformat(), alla=x["d"], noche=f"{de_noche[0]:%H:%M}" if x["tipo"] != "voto" else None)
            out.append({k: v for k, v in f.items() if v is not None})
    finales = {(x["conc"], x["d"]) for x in out if x["tipo"] == "final"}
    for k in chile.conf()["concursos"]:
        for x in k["fechas"]:
            if x["f"] < corte[:len(x["f"])] or (k.get("conc"), x["f"]) in finales:
                continue
            f = {"id": _id(k["id"], x["f"], x["que"]), "d": x["f"], "h": x["f"], "t": x["que"], "tipo": "chile", "conc": k.get("conc"), "de": k["nombre"], "via": "estimado" if x.get("tipo") == "estimado" or len(x["f"]) == 7 else "mano", "url": x.get("url")}
            m = re.search(r",? (?:a las )?\b([0-2]?\d):([0-5]\d)\b", x["que"])
            if m and len(x["f"]) == 10:
                f.update(t=x["que"].replace(m[0], ""), cuando=datetime.fromisoformat(x["f"]).replace(hour=int(m[1]), minute=int(m[2]), tzinfo=TZ).astimezone(timezone.utc).isoformat())
            out.append({a: b for a, b in f.items() if b is not None})
    return sorted(out, key=lambda x: (x["d"], x.get("cuando") or "9", x["t"]))


def pendientes(rb, agendas):
    """Lo anunciado que todavía no tiene día, por edición."""
    return [{"ed": e, "conc": rb.eds[e]["concurso"], "que": d["sin_fecha"]} for e, d in agendas.items() if d["sin_fecha"] and (rb.eds[e]["final"] or "9") >= rb.hoy.isoformat()]


def ics(rb, fechas):
    """El mismo calendario para suscribirlo desde el teléfono: se actualiza solo."""
    esc = lambda t: re.sub(r"([\\\\,;])", r"\\\1", t).replace("\n", "\\n")
    utc = lambda d: d.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    ls = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//CROWN//Certamenes//ES", "CALSCALE:GREGORIAN", "X-WR-CALNAME:Certámenes · CROWN", "X-WR-TIMEZONE:America/Santiago", "REFRESH-INTERVAL;VALUE=DURATION:PT2H", "X-PUBLISHED-TTL:PT2H"]
    for x in fechas:
        if len(x["d"]) != 10:
            continue
        de = rb.eds[x["ed"]]["nombre"] if x.get("ed") else x["de"]
        ls += ["BEGIN:VEVENT", f"UID:{x['id']}@crown", f"DTSTAMP:{utc(rb.ahora)}", f"SUMMARY:{esc(x['t'] + ' · ' + de + ('' if x.get('cuando') else ' (hora por confirmar)'))}"]
        if x.get("cuando"):
            c = datetime.fromisoformat(x["cuando"])
            ls += [f"DTSTART:{utc(c)}", f"DTEND:{utc(c + timedelta(hours=3 if x['tipo'] == 'final' else 1))}"]
        else:
            ls += [f"DTSTART;VALUE=DATE:{x['d'].replace('-', '')}", f"DTEND;VALUE=DATE:{(datetime.fromisoformat(x['h']) + timedelta(days=1)):%Y%m%d}", "TRANSP:TRANSPARENT"]
        nota = [x.get("nota"), f"Si fuera a las 20:00 en {x['lugar']}, en Chile serían las {x['noche']}." if x.get("noche") and x.get("lugar") else None, "Fecha estimada." if x["via"] == "estimado" else None]
        if any(nota):
            ls.append("DESCRIPTION:" + esc(" ".join(n.rstrip(".") + "." for n in nota if n)))
        if x.get("url"):
            ls.append("URL:" + x["url"])
        ls.append("END:VEVENT")
    return "\r\n".join(_plegar(l) for l in [*ls, "END:VCALENDAR", ""])


def _plegar(l):
    """RFC 5545: ninguna línea pasa de 75 bytes."""
    out, act = [], ""
    for c in l:
        if len((act + c).encode()) > 73:
            out.append(act)
            act = ""
        act += c
    return "\r\n ".join([*out, act])
