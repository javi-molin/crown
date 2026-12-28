"""Lectura y escritura de datos. Todo lo que el robot produce vive en CROWN_DATA (rama `data` en GitHub)."""
import json
import os
import tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get("CROWN_DATA") or os.path.join(RAIZ, "datos")


def _ruta(nombre):
    return os.path.join(DATA, nombre)


def leer(nombre, defecto=None):
    """Devuelve `defecto` si no existe. Un JSON roto sí es un error: taparlo borraría datos en el próximo guardado."""
    try:
        with open(_ruta(nombre), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return defecto


def guardar(nombre, obj):
    escribir(nombre, json.dumps(obj, ensure_ascii=False, separators=(",", ":")))


def escribir(nombre, texto):
    """Escritura atómica: o queda el archivo nuevo completo o el anterior intacto."""
    ruta = _ruta(nombre)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(ruta), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
        f.write(texto)
    os.chmod(tmp, 0o644)
    os.replace(tmp, ruta)


def config(nombre):
    with open(os.path.join(RAIZ, "config", nombre), encoding="utf-8") as f:
        return json.load(f)
