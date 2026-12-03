"""Detecta procesos activos y las versiones de Codex y del kit."""
import csv
import shutil
import subprocess

_PROGRAMAS = {"revit": "revit.exe", "autocad": "acad.exe", "sketchup": "sketchup.exe"}


def _salida(comando):
    try:
        resultado = subprocess.run(
            comando, capture_output=True, text=True, errors="replace", timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return resultado.stdout if resultado.returncode == 0 else ""


def detectar(local):
    filas = csv.reader(_salida(["tasklist.exe", "/FO", "CSV", "/NH"]).splitlines())
    activos = {fila[0].casefold() for fila in filas if fila}
    resultado = {
        nombre: {"disponible": proceso in activos, "documento_activo": None}
        for nombre, proceso in _PROGRAMAS.items()
    }
    codex = shutil.which("codex")
    if codex and (version := _salida([codex, "--version"]).strip()):
        resultado["version_codex"] = version.removeprefix("codex-cli ")[:100]
    try:
        version_kit = (local.ruta / "kit" / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        version_kit = ""
    if version_kit:
        resultado["version_kit"] = version_kit[:100]
    return resultado
