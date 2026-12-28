"""Lo que se ve en un video: cuadros, cortes de cámara, caras seguidas en el tiempo y texto."""
import json
import os
import subprocess

import cv2
import numpy as np

from .. import red

MODELOS = {"caras.onnx": ("face_detection_yunet/face_detection_yunet_2023mar.onnx", 232589),
           "rostro.onnx": ("face_recognition_sface/face_recognition_sface_2021dec.onnx", 38696353)}
CARPETA = os.environ.get("CROWN_MODELOS") or os.path.expanduser("~/.cache/crown-modelos")
CORTE = 0.34   # cuánto cambia la imagen entre dos muestras para que sea otro plano


def modelo(n):
    ruta, (origen, peso) = os.path.join(CARPETA, n), MODELOS[n]
    if not os.path.exists(ruta) or os.path.getsize(ruta) != peso:
        os.makedirs(CARPETA, exist_ok=True)
        b, _ = red.pedir("https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/" + origen, timeout=120)
        if len(b) != peso:
            raise RuntimeError(f"modelo {n} incompleto")
        with open(ruta + ".tmp", "wb") as f:
            f.write(b)
        os.replace(ruta + ".tmp", ruta)
    return ruta


class Ojo:
    """Detector y reconocedor de caras, y lector de texto. Se crea uno por proceso."""
    def __init__(self):
        cv2.setNumThreads(1)
        self.det = cv2.FaceDetectorYN.create(modelo("caras.onnx"), "", (320, 320), 0.62, 0.3, 200)
        self.rec = cv2.FaceRecognizerSF.create(modelo("rostro.onnx"), "")
        self._ocr = None

    def caras(self, im):
        """[[x, y, ancho, alto, 5 puntos…, puntaje]] de mayor a menor."""
        self.det.setInputSize((im.shape[1], im.shape[0]))
        _, f = self.det.detect(im)
        return [] if f is None else sorted(f, key=lambda c: -c[2] * c[3])

    def huella(self, im, cara):
        v = self.rec.feature(self.rec.alignCrop(im, cara)).flatten()
        return v / (np.linalg.norm(v) or 1)

    def texto(self, im):
        """[(texto, confianza, [centro x, y])]"""
        if self._ocr is None:
            import logging
            from rapidocr_onnxruntime import RapidOCR
            logging.getLogger("RapidOCR").setLevel(logging.ERROR)
            self._ocr = RapidOCR(intra_op_num_threads=1, inter_op_num_threads=1)
        r, _ = self._ocr(im)
        return [(x[1], float(x[2]), np.mean(x[0], axis=0).tolist()) for x in r or []]

    def banda(self, t):
        """La banda cruza el torso en diagonal: se endereza y se lee."""
        if min(t.shape[:2]) < 60:
            return []
        e = 700 / max(t.shape[:2])
        t = cv2.resize(t, None, fx=e, fy=e, interpolation=cv2.INTER_AREA if e < 1 else cv2.INTER_CUBIC)
        a, l, d = *t.shape[:2], int(np.hypot(*t.shape[:2]))
        out = []
        for g in (62, -62):
            m = cv2.getRotationMatrix2D((l / 2, a / 2), g, 1)
            m[:, 2] += (d - l) / 2, (d - a) / 2
            out += [(s, c, None) for s, c, _ in self.texto(cv2.warpAffine(t, m, (d, d)))]
        return out


def medidas(ruta):
    d = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,avg_frame_rate,color_transfer:format=duration", "-of", "json", ruta],
                                  capture_output=True, text=True, check=True).stdout)
    s, (a, b) = d["streams"][0], map(int, d["streams"][0]["avg_frame_rate"].split("/"))
    return {"w": s["width"], "h": s["height"], "fps": a / b if b else 30, "dur": float(d["format"]["duration"]), "hdr": s.get("color_transfer") in ("smpte2084", "arib-std-b67")}


def cuadros(ruta, m, fps, alto=None, ini=0.0, dur=None):
    """Genera (segundo, imagen BGR)."""
    alto = min(alto or m["h"], m["h"]) // 2 * 2
    ancho = round(m["w"] * alto / m["h"] / 2) * 2
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{ini:.3f}", *(["-t", f"{dur:.3f}"] if dur else []), "-i", ruta, "-map", "0:v:0", "-vf", f"fps={fps},scale={ancho}:{alto}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=ancho * alto * 3)
    n, i = ancho * alto * 3, 0
    try:
        while len(b := p.stdout.read(n)) == n:
            yield ini + i / fps, np.frombuffer(b, np.uint8).reshape(alto, ancho, 3)
            i += 1
    finally:
        p.stdout.close()
        p.kill()
        p.wait()


def _firma(im):
    c = cv2.resize(im, (36, 64) if im.shape[0] > im.shape[1] else (64, 36), interpolation=cv2.INTER_AREA)
    h = cv2.calcHist([cv2.cvtColor(c, cv2.COLOR_BGR2HSV)], [0, 1, 2], None, [12, 6, 6], [0, 180, 0, 256, 0, 256])
    return cv2.cvtColor(c, cv2.COLOR_BGR2GRAY).astype(np.float32), h / h.sum()


def _cambio(a, b):
    """0 = igual, 1 = nada que ver. Busca el mejor calce al mover la cámara, para no confundir un paneo con un corte."""
    g, k = a[0], b[0][6:-6, 6:-6]
    lisa, lisb = g.std() <= 2, k.std() <= 2   # un fondo de un solo color no tiene nada que calzar
    calce = float(lisa and lisb) if lisa or lisb else cv2.matchTemplate(g, k, cv2.TM_CCOEFF_NORMED).max()
    color = 1 - np.minimum(a[1], b[1]).sum()
    return float((1 - max(0, calce)) * .5 + color * .5)


def letrero(antes, im):
    """Dónde empieza un letrero pegado sobre la imagen (auspiciadores, nombres), de 0 a 1, o None.
    Se delata solo: no se mueve ni un punto mientras todo lo demás sí."""
    d = np.abs(im - antes).mean(1).reshape(32, 4).mean(1)
    if np.median(d[:16]) < 1:   # toda la imagen quieta: no dice nada
        return None
    q = d < .35
    return next((k / 32 for k in range(16, 30) if q[k:k + 3].all()), None)


def de_frente(c):
    """1 = mira a la cámara, 0 = perfil. Según dónde cae la nariz entre los ojos."""
    ojo1, ojo2, nariz = c[4], c[6], c[8]
    d = abs(ojo2 - ojo1)
    return 0.0 if d < c[2] * .15 else float(max(0, 1 - abs((nariz - (ojo1 + ojo2) / 2) / d) * 1.6))


def _nitidez(im, c):
    x, y, w, h = [int(v) for v in c[:4]]
    r = im[max(0, y):y + h, max(0, x):x + w]
    return 0.0 if min(r.shape[:2]) < 8 else float(cv2.Laplacian(cv2.resize(cv2.cvtColor(r, cv2.COLOR_BGR2GRAY), (64, 64), interpolation=cv2.INTER_AREA), cv2.CV_32F).var())


def mirar(ojo, ruta, m, fps=4, alto=None, ini=0.0, dur=None):
    """Recorre el video una vez. Devuelve los planos: [{ini, fin, letreros: [(t, desde qué altura)], pistas: [pista]}], y cada pista es una cara seguida en el tiempo:
    {puntos: [(t, x, y, ancho, alto, frente, nitidez, puntaje)], huella, t, vista: (torso, cuadro)}. Medidas en píxeles del original.
    Las caras se buscan a `alto`; la vista guarda su mejor momento, en JPEG, para leer después la banda y la pantalla sin volver a abrir el video."""
    planos, antes, act, chica = [], None, None, None
    for t, entero in cuadros(ruta, m, fps, None, ini, dur):
        im = entero if not alto or alto >= m["h"] else cv2.resize(entero, (round(m["w"] * alto / m["h"]), alto), interpolation=cv2.INTER_AREA)
        f, e = _firma(im), m["h"] / im.shape[0]
        if act is None or _cambio(antes, f) > CORTE:
            act, chica = {"ini": t, "fin": t, "letreros": [], "pistas": []}, None
            planos.append(act)
        g = cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (72, 128), interpolation=cv2.INTER_AREA).astype(np.float32)
        if chica is not None and (y := letrero(chica, g)) is not None:
            act["letreros"].append((t, y * m["h"]))
        act["fin"], antes, chica = t, f, g
        libres = [p for p in act["pistas"] if t - p["puntos"][-1][0] <= 1.01]
        for c in ojo.caras(im):
            cx, cy = c[0] + c[2] / 2, c[1] + c[3] / 2
            if c[3] * e < m["h"] * .018:
                continue
            q = min(libres, key=lambda p: _lejos(p["puntos"][-1], cx * e, cy * e, c[3] * e), default=None)
            if q is None or _lejos(q["puntos"][-1], cx * e, cy * e, c[3] * e) > 1.6:
                q = {"puntos": [], "_h": []}
                act["pistas"].append(q)
            else:
                libres.remove(q)
            fr, ni = de_frente(c), _nitidez(im, c)
            q["puntos"].append((t, cx * e, cy * e, c[2] * e, c[3] * e, fr, ni, float(c[14])))
            # la huella sale de los mejores momentos: grande, de frente y nítida
            v = c[3] * (0.3 + fr) * float(c[14])
            if v > q.get("_v", 0) * 1.05:
                q["_v"], q["t"], q["vista"] = v, t, (_jpg(torso(entero, [x * e for x in c[:4]]), 700), _jpg(entero, 1280))
            if len(q["_h"]) < 6 or v > q["_h"][-1][0]:
                q["_h"] = sorted([*q["_h"], (v, ojo.huella(im, c))], key=lambda x: -x[0])[:6]
    for p in planos:
        p["fin"] += 1 / fps
        for q in p["pistas"]:
            h = np.mean([x[1] for x in q["_h"]], axis=0)
            q["huella"] = h / (np.linalg.norm(h) or 1)
            del q["_h"], q["_v"]
        p["pistas"] = [q for q in p["pistas"] if len(q["puntos"]) >= 2]
    return planos


def torso(im, cara):
    """De la barbilla a las caderas, donde cruza la banda."""
    x, y, w, h = cara
    return im[int(max(0, y + h * .9)):int(y + h * 7), int(max(0, x - w * 2)):int(x + w * 3)]


def _jpg(im, tope):
    if not im.size:
        return None
    e = tope / max(im.shape[:2])
    return cv2.imencode(".jpg", cv2.resize(im, None, fx=e, fy=e, interpolation=cv2.INTER_AREA) if e < 1 else im, [cv2.IMWRITE_JPEG_QUALITY, 88])[1]


def _lejos(p, x, y, h):
    """Distancia entre dos caras, en altos de cara; un tamaño muy distinto también aleja."""
    return float(np.hypot(p[1] - x, p[2] - y) / max(p[4], h) + 2 * abs(np.log(p[4] / h)))


def cuadro(ruta, m, t):
    return next((im for _, im in cuadros(ruta, m, 30, None, max(0, t), .2)), None)
