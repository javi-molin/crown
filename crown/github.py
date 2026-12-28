"""Todo lo que toca GitHub: ramas `data` y `media`, videos (Releases) y correcciones enviadas desde el panel (Issues).

- `data`  : una sola versión, se reemplaza en cada vuelta. No acumula historial, así el repositorio no crece.
- `media` : fotos. Se agregan sin descargar las que ya están.
- Releases `videos-AAAA-MM`: los .mp4. No cuentan como peso del repositorio."""
import base64
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.parse

from . import almacen, red

REPO = os.environ.get("GITHUB_REPOSITORY") or "javi-molin/crown"
BASE_FOTO = f"https://raw.githubusercontent.com/{REPO}/media/"
BASE_VIDEO = f"https://github.com/{REPO}/releases/download/"
AUTOR = {"GIT_AUTHOR_NAME": "crown-bot", "GIT_AUTHOR_EMAIL": "crown-bot@users.noreply.github.com",
         "GIT_COMMITTER_NAME": "crown-bot", "GIT_COMMITTER_EMAIL": "crown-bot@users.noreply.github.com"}


def git(*a, indice=None, entrada=None, raiz=None):
    env = {**os.environ, **AUTOR, **({"GIT_INDEX_FILE": indice} if indice else {})}
    r = subprocess.run(["git", *a], cwd=raiz or almacen.RAIZ, env=env, input=entrada, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"git {a[0]}: {red.limpiar(r.stderr)[-300:]}")
    return r.stdout.strip()


def traer_datos():
    """Baja la rama `data` a CROWN_DATA. La primera vez parte de la semilla que viene en `datos/`."""
    if not git("ls-remote", "--heads", "origin", "data"):
        semilla = os.path.join(almacen.RAIZ, "datos")
        if os.path.realpath(semilla) != os.path.realpath(almacen.DATA):
            shutil.copytree(semilla, almacen.DATA, dirs_exist_ok=True)
        return
    git("fetch", "-q", "--depth", "1", "--no-tags", "origin", "+refs/heads/data:refs/crown/data")
    os.makedirs(almacen.DATA, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        tar = os.path.join(d, "d.tar")
        git("archive", "-o", tar, "refs/crown/data")
        subprocess.run(["tar", "-xf", tar, "-C", almacen.DATA], check=True)


def publicar_datos(mensaje):
    with tempfile.TemporaryDirectory() as d:
        ix = os.path.join(d, "ix")
        git("--git-dir", os.path.join(almacen.RAIZ, ".git"), "--work-tree", almacen.DATA, "add", "-A", "-f", ".", indice=ix, raiz=almacen.DATA)
        arbol = git("write-tree", indice=ix)
    c = git("commit-tree", arbol, "-m", mensaje)
    git("push", "-q", "--force", "origin", f"{c}:refs/heads/data")


def publicar_fotos(archivos):
    """archivos: {ruta en la rama: ruta local}."""
    if not archivos:
        return
    for intento in range(3):
        with tempfile.TemporaryDirectory() as d:
            ix, padre = os.path.join(d, "ix"), []
            if git("ls-remote", "--heads", "origin", "media"):
                git("fetch", "-q", "--depth", "1", "--no-tags", "--filter=blob:none", "origin", "+refs/heads/media:refs/crown/media")
                git("read-tree", "refs/crown/media", indice=ix)
                padre = ["-p", "refs/crown/media"]
            rutas = list(archivos)
            shas = git("hash-object", "-w", "--stdin-paths", entrada="\n".join(archivos[r] for r in rutas) + "\n").split()
            git("update-index", "--add", "--index-info", indice=ix, entrada="".join(f"100644 {s}\t{r}\n" for s, r in zip(shas, rutas)))
            c = git("commit-tree", git("write-tree", "--missing-ok", indice=ix), *padre, "-m", f"fotos: +{len(rutas)}")
        try:
            return git("push", "-q", "origin", f"{c}:refs/heads/media")
        except RuntimeError:
            if intento == 2:
                raise


# ------------------------------------------------------------------ API
def api(ruta, metodo="GET", cuerpo=None, crudo=None, tipo="application/json", host="https://api.github.com"):
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    data = crudo if crudo is not None else json.dumps(cuerpo).encode() if cuerpo is not None else None
    b, _ = red.pedir(f"{host}/repos/{REPO}/{ruta}", metodo=metodo, data=data, timeout=300 if crudo else 30, intentos=2,
                     headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json", "Content-Type": tipo, "Accept-Encoding": "identity"})
    return json.loads(b) if b else None


def leer_media(ruta):
    """Un JSON de la rama `media`, siempre el último: por la dirección pública puede llegar con minutos de atraso. None si no existe."""
    carpeta, _, nombre = ruta.rpartition("/")
    try:
        sha = next((x["sha"] for x in api(f"contents/{carpeta}?ref=media") if x["name"] == nombre), None)
    except red.ErrorHTTP as e:
        if e.codigo != 404:
            raise
        sha = None
    return json.loads(base64.b64decode(api(f"git/blobs/{sha}")["content"])) if sha else None


def _release(tag):
    try:
        return api(f"releases/tags/{tag}")
    except red.ErrorHTTP as e:
        if e.codigo != 404:
            raise
    return api("releases", "POST", {"tag_name": tag, "name": tag.replace("videos-", "Videos "), "prerelease": True, "make_latest": "false",
                                    "body": "Videos archivados por el robot de CROWN. Cada archivo lleva concurso, país, candidata y fecha en el nombre."})


def subir_video(est, mes, nombre, datos):
    """Devuelve 'tag/archivo'. GitHub admite 1000 archivos por release: al llenarse se abre otra."""
    for n in range(1, 50):
        tag = f"videos-{mes}" + (f"-{n}" if n > 1 else "")
        r = est.setdefault(tag, {})
        if r.get("n", 0) >= 990:
            continue
        if "id" not in r:
            r["id"] = _release(tag)["id"]
        try:
            api(f"releases/{r['id']}/assets?name={urllib.parse.quote(nombre)}", "POST", crudo=datos, tipo="video/mp4", host="https://uploads.github.com")
        except red.ErrorHTTP as e:
            if e.codigo != 422:  # 422 = ya estaba subido
                raise
        r["n"] = r.get("n", 0) + 1
        return f"{tag}/{nombre}"
    raise RuntimeError("sin espacio en las releases del mes")


def borrar_mes(est, tag):
    r = est.pop(tag, None)
    if r and r.get("id"):
        api(f"releases/{r['id']}", "DELETE")
        api(f"git/refs/tags/{tag}", "DELETE")


def correcciones():
    """Issues 'cuenta …' abiertas por la dueña del repo desde el panel: [(número, id de candidata, red, usuario|None)]."""
    out = []
    for i in api("issues?state=open&per_page=100") or []:
        if i.get("pull_request") or i.get("author_association") != "OWNER":
            continue
        m = re.fullmatch(r"cuenta ([\w-]+/[\w-]+) (instagram|tiktok) @?([\w.]+|-)", i["title"].strip())
        if m:
            out.append((i["number"], m[1], m[2], None if m[3] == "-" else m[3].lower()))
    return out


def cerrar_issue(n):
    api(f"issues/{n}", "PATCH", {"state": "closed"})
