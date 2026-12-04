"""Paquete versionado del kit que distribuye el gestor."""
import hashlib
import json
import re
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

RAIZ = Path(__file__).resolve().parents[2] / "kit-agentes"
_VERSION = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)")


def version_actual():
    version = (RAIZ / "VERSION").read_text(encoding="utf-8").strip()
    if not _VERSION.fullmatch(version):
        raise ValueError("VERSION del kit debe usar tres componentes enteros.")
    return version


@lru_cache(maxsize=1)
def paquete(version):
    archivos = [RAIZ / n for n in ("AGENTS.md", "README.md", "VERSION")]
    archivos.extend(sorted(RAIZ.glob("disciplinas/*/AGENTS.md")))
    archivos.extend(sorted(RAIZ.glob("skills/*/SKILL.md")))
    archivos.extend(sorted(RAIZ.glob("criterios/*.md")))
    contenidos = {}
    raiz = RAIZ.resolve()
    for archivo in archivos:
        if archivo.is_symlink() or not archivo.resolve().is_relative_to(raiz):
            raise ValueError("El kit contiene un enlace fuera de los archivos publicados.")
        relativa = archivo.relative_to(RAIZ)
        nombre = relativa.as_posix()
        contenido = archivo.read_bytes()
        contenidos[nombre] = contenido
        # La sesión copia el árbol de skills a su carpeta de trabajo.
        if relativa.parts[0] == "criterios":
            contenidos[f"skills/{nombre}"] = contenido
    manifiesto = {"version": version, "archivos": {k: hashlib.sha256(v).hexdigest() for k, v in contenidos.items()}}
    contenidos["MANIFIESTO.json"] = (json.dumps(manifiesto, indent=2, sort_keys=True) + "\n").encode("utf-8")
    memoria = BytesIO()
    with ZipFile(memoria, "w", compression=ZIP_DEFLATED) as archivo:
        for nombre, contenido in sorted(contenidos.items()):
            with archivo.open(nombre, "w") as entrada:
                entrada.write(contenido)
    datos = memoria.getvalue()
    return datos, hashlib.sha256(datos).hexdigest()
