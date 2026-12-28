"""Todo lo que toca GitHub: ramas `data` y `media`, videos (Releases) y correcciones enviadas desde el panel (Issues).

- `data`  : una sola versión, se reemplaza en cada vuelta. No acumula historial, así el repositorio no crece.
- `media` : fotos recientes y miniaturas. Se agregan sin descargar las que ya están; `espacio.py` la mantiene liviana.
- Releases `videos-AAAA-MM` (los .mp4) y `fotos-AAAA-MM` (zips con fotos antiguas en alta). No cuentan como peso del repositorio."""
import base64
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import urllib.parse

from . import almacen, red

REPO = os.environ.get("GITHUB_REPOSITORY") or "javi-molin/crown"
BASE_FOTO = f"https://raw.githubusercontent.com/{REPO}/media/"
BASE_VIDEO = f"https://github.com/{REPO}/releases/download/"
ABRIENDO = threading.Lock()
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


def _traer_fotos():
    git("fetch", "-q", "--depth", "1", "--no-tags", "--filter=blob:none", "origin", "+refs/heads/media:refs/crown/media")


def fotos_publicadas():
    """{ruta: id} de todo lo que hay en la rama `media`, sin bajar ninguna foto."""
    _traer_fotos()
    out = {}
    for l in git("-c", "core.quotePath=false", "ls-tree", "-r", "refs/crown/media").splitlines():
        meta, ruta = l.split("\t", 1)
        out[ruta] = meta.split()[2]
    return out


def leer_fotos(ids):
    """{ruta: id} → {ruta: bytes}. Las baja todas juntas a una carpeta de paso, para no llenar el disco del robot."""
    if not ids:
        return {}
    with tempfile.TemporaryDirectory() as d:
        env = {**os.environ, "GIT_OBJECT_DIRECTORY": d, "GIT_ALTERNATE_OBJECT_DIRECTORIES": os.path.abspath(os.path.join(almacen.RAIZ, git("rev-parse", "--git-path", "objects")))}
        shas = "\n".join(sorted(set(ids.values()))) + "\n"
        r = subprocess.run(["git", "-c", "fetch.negotiationAlgorithm=noop", "fetch", "-q", "origin", "--no-tags", "--no-write-fetch-head", "--recurse-submodules=no", "--filter=blob:none", "--stdin"],
                           cwd=almacen.RAIZ, env=env, input=shas.encode(), capture_output=True, timeout=300)
        if r.returncode:
            raise RuntimeError(f"git fetch: {red.limpiar(r.stderr.decode(errors='replace'))[-300:]}")
        b = subprocess.run(["git", "cat-file", "--batch"], cwd=almacen.RAIZ, env={**env, "GIT_NO_LAZY_FETCH": "1"}, input=shas.encode(), capture_output=True, check=True, timeout=300).stdout
    de, i = {}, 0
    while i < len(b):
        fin = b.index(b"\n", i)
        cab = b[i:fin].split()
        if cab[1] != b"blob":
            raise RuntimeError("falta una foto en la rama media")
        de[cab[0].decode()] = b[fin + 1:fin + 1 + int(cab[2])]
        i = fin + 2 + int(cab[2])
    return {r: de[s] for r, s in ids.items()}


def reescribir_fotos(quitar):
    """Publica `media` sin esas rutas y sin historial. Si alguien subió fotos mientras tanto, el envío se rechaza y no pasa nada."""
    antes = git("rev-parse", "refs/crown/media")
    with tempfile.TemporaryDirectory() as d:
        ix = os.path.join(d, "ix")
        git("read-tree", antes, indice=ix)
        n = len(git("ls-files", indice=ix).splitlines())
        git("update-index", "--index-info", indice=ix, entrada="".join(f"0 {'0' * 40}\t{r}\n" for r in sorted(quitar)))
        quedan = len(git("ls-files", indice=ix).splitlines())
        if quedan != n - len(quitar):
            raise RuntimeError(f"debían quedar {n - len(quitar)} fotos y quedaban {quedan}: no se publicó")
        c = git("commit-tree", git("write-tree", "--missing-ok", indice=ix), "-m", f"fotos: {quedan}")
    git("push", "-q", f"--force-with-lease=refs/heads/media:{antes}", "origin", f"{c}:refs/heads/media")


def publicar_fotos(archivos):
    """archivos: {ruta en la rama: ruta local}."""
    if not archivos:
        return
    for intento in range(3):
        with tempfile.TemporaryDirectory() as d:
            ix, padre = os.path.join(d, "ix"), []
            if git("ls-remote", "--heads", "origin", "media"):
                _traer_fotos()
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
    return api("releases", "POST", {"tag_name": tag, "name": tag.replace("-", " ", 1).capitalize(), "prerelease": True, "make_latest": "false",
                                    "body": "Archivados por el robot de CROWN. Cada archivo lleva concurso, país, candidata y fecha en el nombre."})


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


def subir_archivo(est, serie, nombre, datos):
    """Como subir_video, para algo que después se borra de otro lado: solo vale si GitHub confirma el mismo peso."""
    for n in range(1, 50):
        tag = serie + (f"-{n}" if n > 1 else "")
        r = est.setdefault(tag, {})
        if r.get("n", 0) >= 980:
            continue
        with ABRIENDO:
            if "id" not in r:
                r["id"] = _release(tag)["id"]
        x = api(f"releases/{r['id']}/assets?name={urllib.parse.quote(nombre)}", "POST", crudo=datos, tipo="application/zip", host="https://uploads.github.com")
        if x.get("size") != len(datos) or x.get("state") != "uploaded":
            raise RuntimeError(f"{nombre} no llegó completo")
        r["n"] = r.get("n", 0) + 1
        return f"{tag}/{x['name']}"
    raise RuntimeError("sin espacio en las releases del mes")


def peso_fotos():
    """(bytes, archivos) de la rama `media`. Las listas largas llegan cortadas: se piden por carpeta."""
    def sumar(sha):
        r = api(f"git/trees/{sha}?recursive=1")
        if r["truncated"]:
            r = api(f"git/trees/{sha}")
            hijos = [sumar(x["sha"]) for x in r["tree"] if x["type"] == "tree"]
        else:
            hijos = []
        s = [x["size"] for x in r["tree"] if x["type"] == "blob"]
        return sum(s) + sum(h[0] for h in hijos), len(s) + sum(h[1] for h in hijos)
    return sumar("media")


def peso_releases():
    """{serie: {gb, n}} de lo guardado en Releases: videos, tomas y fotos."""
    out = {}
    for pr in range(1, 20):
        rs = api(f"releases?per_page=100&page={pr}")
        for r in rs:
            serie = "tomas" if r["tag_name"].startswith("videos-tomas") else r["tag_name"].split("-")[0]
            x = out.setdefault(serie, {"gb": 0, "n": 0})
            for p in range(1, 12):
                xs = api(f"releases/{r['id']}/assets?per_page=100&page={p}")
                x["gb"] += sum(a["size"] for a in xs) / 1e9
                x["n"] += len(xs)
                if len(xs) < 100:
                    break
        if len(rs) < 100:
            break
    return {k: {"gb": round(x["gb"], 2), "n": x["n"]} for k, x in out.items()}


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
