"""Qué momentos valen y cómo encuadrarlos en vertical. Todo se decide en medidas de cara: el alto de la cara dice cuánto cuerpo cabe."""
import subprocess

import cv2
import numpy as np

from . import ver

ANCHO, ALTO = 1080, 1920
# tipo: (nombre, altos de cara que caben en el cuadro, dónde queda la cara (de arriba a abajo), segundos)
TIPOS = {"entero": ("Cuerpo entero", 13.5, .17, 4.0), "medio": ("Medio cuerpo", 7.5, .27, 4.0), "cerca": ("Primer plano", 4.3, .36, 3.5), "pasarela": ("Pasarela", 11.0, .2, 5.0)}
X_CARA = .47        # apenas a la izquierda: abajo a la derecha va quien comenta
NOTA_MIN = .34


def linea(suyas, m):
    """Una sola cara por instante, la de ella y no la de la pantalla gigante: grande, nítida y con mejor puntaje."""
    por = {}
    for p, q in suyas:
        largo = min(1, len(q["puntos"]) / 12)
        for c in q["puntos"]:
            v = c[4] * (.5 + min(1, c[6] / 500)) * (.6 + .4 * largo)
            if c[0] not in por or v > por[c[0]][0]:
                por[c[0]] = (v, c, id(p), id(q))
    return [(t, *por[t][1:]) for t in sorted(por)]


def _ajenas(planos, suyas):
    """Caras de otras personas, por instante."""
    mias, out = {id(q) for _, q in suyas}, {}
    for p in planos:
        for q in p["pistas"]:
            if id(q) not in mias:
                for c in q["puntos"]:
                    out.setdefault(c[0], []).append(c)
    return out


def notas(planos, suyas, m, fps):
    """[(t, punto, id de plano, nota 0..1)] para cada muestra donde se ve."""
    lin = linea(suyas, m)
    if not lin:
        return []
    otras = _ajenas(planos, suyas)
    nit = np.array([c[6] for _, c, _, _ in lin])
    tope = np.percentile(nit, 85) or 1
    out = []
    for k, (t, c, p, q) in enumerate(lin):
        _, x, y, w, h, frente, ni, sc = c
        nota = .45 * frente + .35 * min(1, ni / tope) + .2 * min(1, max(0, (sc - .6) / .3))
        for o in otras.get(t, ()):    # alguien al lado o por delante
            if o[4] > .55 * h and abs(o[1] - x) < 5 * h and abs(o[2] - y) < 4 * h:
                nota *= .45
                break
        a = next((z for z in reversed(lin[:k]) if z[2] == p and t - z[0] <= 1.5 / fps), None)
        if a:   # sacudón de cámara o salto de una cara a otra
            v = np.hypot(x - a[1][1], y - a[1][2]) / h * fps
            nota *= 1 if v < 1.2 else max(.3, 1.6 / (v + .4))
        out.append((t, c, p, nota))
    return out


def ventanas(planos, suyas, m, fps, vetos=(), por_tipo=1):
    """Las mejores ventanas de cada tipo: [{tipo, a, b, nota, alto (del recorte)}]. No se pisan entre sí ni con `vetos` [(a, b)]."""
    ns, borde, letreros = notas(planos, suyas, m, fps), {id(p): (p["ini"], p["fin"]) for p in planos}, {id(p): p.get("letreros", ()) for p in planos}
    zoom = 1.75 if m["h"] >= 1000 else 1.45 if m["h"] >= 700 else 1.15
    minimo = m["h"] / zoom
    if m["w"] / m["h"] < 9 / 16:
        minimo = min(minimo, m["w"] * 16 / 9)
    todas = []
    for tipo, (_, caben, _, largo) in TIPOS.items():
        for largo_ in (largo, largo * .7, largo * .5):
            for i, (t, _, p, _) in enumerate(ns):
                a, b = t, t + largo_
                ini, fin = borde[p]
                if a < ini + .3 or b > fin - .3 or any(a < z and b > y for y, z in vetos):
                    continue
                xs = [n for n in ns[i:i + int(largo_ * fps) + 2] if n[0] <= b and n[2] == p]
                if len(xs) < .85 * largo_ * fps:   # se la pierde de vista
                    continue
                h = np.array([n[1][4] for n in xs])
                nota = np.mean([n[3] for n in xs]) * .6 + np.percentile([n[3] for n in xs], 20) * .4
                if tipo == "pasarela":   # camina hacia la cámara: la cara crece
                    crece = np.median(h[-3:]) / np.median(h[:3])
                    if crece < 1.18 or crece > 2.2 or nota < .3:
                        continue
                    nota *= min(1.25, crece ** .8)
                elif h.max() / h.min() > 1.6:
                    nota *= .6
                ideal = np.median(h) * caben
                alto = min(m["h"], max(minimo, ideal))
                sobra = alto / ideal     # >1: sale más chica de lo pedido; <1: queda más cerca
                nota *= np.exp(-1.1 * abs(np.log(sobra)))
                abajo = np.median([n[1][2] for n in xs]) + (1 - TIPOS[tipo][2]) * alto
                if sum(a <= t_ <= b and y < min(abajo, m["h"]) - .03 * alto for t_, y in letreros[p]) >= .25 * len(xs):   # tapada por un letrero
                    nota *= .55
                nota *= {largo: 1}.get(largo_, .82 if largo_ > largo * .6 else .68)
                todas.append({"tipo": tipo, "a": a, "b": b, "nota": float(nota), "alto": float(alto), "p": p})
    out = []
    for tipo in ("cerca", "medio", "entero", "pasarela") * por_tipo:
        libres = [v for v in todas if v["tipo"] == tipo and not any(v["a"] < o["b"] + .2 and v["b"] > o["a"] - .2 for o in out)]
        v = max(libres, key=lambda v: v["nota"], default=None)
        if v and v["nota"] >= NOTA_MIN:
            out.append(v)
    return [{k: x for k, x in v.items() if k != "p"} for v in out]


def camino(planos, suyas, m, v, fps_salida=30):
    """Por dónde va el recorte, cuadro a cuadro: sigue la cara con un movimiento suave, sin temblar."""
    lin = [(t, c) for t, c, _, _ in linea(suyas, m) if v["a"] - 1 <= t <= v["b"] + 1]
    ts = np.arange(int(round((v["b"] - v["a"]) * fps_salida))) / fps_salida + v["a"]
    x, y = (np.interp(ts, [t for t, _ in lin], [c[i] for _, c in lin]) for i in (1, 2))
    alto = v["alto"]
    ancho = alto * 9 / 16
    if ancho > m["w"]:
        ancho, alto = m["w"], m["w"] * 16 / 9
    n = int(fps_salida * .8)
    peso = np.exp(-.5 * (np.arange(-2 * n, 2 * n + 1) / n) ** 2)
    suave = lambda s: np.convolve(np.pad(s, 2 * n, mode="edge"), peso / peso.sum(), mode="valid")
    izq = np.clip(suave(x) - X_CARA * ancho, 0, m["w"] - ancho)
    arr = np.clip(suave(y) - TIPOS[v["tipo"]][2] * alto, 0, max(0, m["h"] - alto))
    return ts, izq, arr, ancho, alto


def exportar(ruta, m, planos, suyas, v, salida, mini=None):
    """Escribe el mp4 de 1080×1920 a 30 cuadros con su audio. False si dentro había un corte de cámara que no se vio al muestrear."""
    _, izq, arr, ancho, alto = camino(planos, suyas, m, v)
    e = ANCHO / ancho
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{ANCHO}x{ALTO}", "-r", "30", "-i", "-", "-ss", f"{v['a']:.3f}", "-t", f"{len(izq) / 30:.3f}", "-i", ruta,
                          "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-maxrate", "14M", "-bufsize", "28M", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                          "-c:a", "aac", "-b:a", "160k", "-af", f"afade=t=in:d=0.05,afade=t=out:st={max(0, len(izq) / 30 - .08):.3f}:d=0.08", "-shortest", "-movflags", "+faststart", "-threads", "2", salida], stdin=subprocess.PIPE)
    antes, medio, corte, i = None, None, False, 0
    for (_, im), x, y in zip(ver.cuadros(ruta, m, 30, None, v["a"], len(izq) / 30 + .2), izq, arr):
        f = ver._firma(im)
        if antes is not None and ver._cambio(antes, f) > ver.CORTE:
            corte = True
            break
        antes = f
        c = cv2.warpAffine(im, np.float32([[e, 0, -x * e], [0, e, -y * e]]), (ANCHO, ALTO), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        if i == len(izq) // 2:
            medio = c
        p.stdin.write(c.tobytes())
        i += 1
    p.stdin.close()
    if p.wait() or corte or i < .9 * len(izq):
        return False
    if mini:
        cv2.imwrite(mini, cv2.resize(medio, (360, 640), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 80])
    return True


def montaje(tomas, salida):
    """Un solo archivo sin audio con lo mejor, en el orden en que se comenta un look: entero, medio, primer plano, pasarela."""
    orden = [t for k in ("entero", "medio", "cerca", "pasarela") for t in tomas if t["tipo"] == k]
    partes = [(t["ruta"], max(0, (t["dur"] - 2.6) / 2), min(2.6, t["dur"])) for t in orden]
    ent = [x for r, a, d in partes for x in ("-ss", f"{a:.3f}", "-t", f"{d:.3f}", "-i", r)]
    subprocess.run(["ffmpeg", "-v", "error", "-y", *ent, "-filter_complex", "".join(f"[{i}:v]setpts=PTS-STARTPTS[v{i}];" for i in range(len(partes))) + "".join(f"[v{i}]" for i in range(len(partes))) + f"concat=n={len(partes)}:v=1[o]",
                    "-map", "[o]", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-maxrate", "14M", "-bufsize", "28M", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-threads", "2", salida], check=True)
    return round(sum(d for *_, d in partes), 1)
