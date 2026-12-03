"""Resuelve rutas de una sesión contra su carpeta vinculada."""
from pathlib import Path


def dentro(raiz, ruta, *, existe=False):
    if not isinstance(ruta, (str, Path)) or not str(ruta).strip() or "\x00" in str(ruta):
        raise ValueError("Falta una ruta válida de la sesión.")
    raiz = Path(raiz).resolve(strict=True)
    local = (raiz / ruta).resolve(strict=existe)
    if not local.is_relative_to(raiz):
        raise ValueError("La ruta queda fuera de la carpeta vinculada.")
    return local


def trabajo(raiz, sesion_id):
    if type(sesion_id) is not int or not 0 < sesion_id < 2**63:
        raise ValueError("Identificador de sesión inválido.")
    carpeta = dentro(raiz, f".gsp-sesiones/{sesion_id}")
    esperada = Path(raiz).resolve() / ".gsp-sesiones" / str(sesion_id)
    if carpeta != esperada:
        raise ValueError("La carpeta de trabajo no puede redirigirse.")
    carpeta.mkdir(parents=True, exist_ok=False)
    return carpeta
