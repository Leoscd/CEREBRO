"""Verifica el modelo activo antes de aprobar una escritura de Revit."""
import asyncio
import json
import logging
import os
from pathlib import Path

from .codex_app_server import ErrorRPC
from .seguridad import REVIT_EDICION

_ARGUMENTOS = {"includePhases": False, "includeWorksets": False, "includeLinks": False,
               "includeLevels": False, "compact": True}


def confirmar_original(ruta):
    if os.name != "nt":
        return False
    from ctypes import windll

    return windll.user32.MessageBoxW(
        None, f"Vas a escribir en {ruta}.\n¿Autorizás esta operación en el modelo original?",
        "Documento activo de Revit", 0x34 | 0x100,
    ) == 6


def _ruta_activa(respuesta):
    if respuesta.get("isError"):
        raise ValueError("Revit rechazó la consulta del documento activo.")
    for parte in respuesta.get("content", []):
        if parte.get("type") != "text":
            continue
        datos = json.loads(parte["text"])
        if datos.get("Success") is True:
            ruta = Path(datos["Response"]["filePath"])
            if ruta.is_absolute() and ruta.suffix.casefold() in (".rvt", ".rfa"):
                return ruta.resolve(strict=True)
    raise ValueError("Revit no devolvió una ruta local de modelo activo.")


class DocumentoActivo:
    def __init__(self, pedir, hilo, raiz, nombre=None, *, confirmar=confirmar_original, log=None):
        self.pedir, self.hilo = pedir, hilo
        self.raiz = Path(raiz).resolve(strict=True)
        self.nombre = nombre
        self.confirmar = confirmar
        self.log = log or logging.getLogger(__name__)

    async def objetivo(self, servidor, herramienta, resumen, previo=None):
        if servidor != "revit-mcp" or herramienta not in REVIT_EDICION:
            return resumen["objetivo"]
        try:
            respuesta = await self.pedir("mcpServer/tool/call", {
                "threadId": self.hilo, "server": servidor, "tool": "get_project_info",
                "arguments": _ARGUMENTOS,
            })
            ruta = _ruta_activa(respuesta)
        except (AttributeError, ErrorRPC, KeyError, OSError, RuntimeError, TypeError, ValueError):
            self.log.info("Escritura rechazada: no se pudo verificar el documento activo de Revit.")
            return None
        if self.nombre and ruta.name.casefold() != self.nombre.casefold():
            self.log.info("Escritura rechazada: el modelo activo no coincide con el archivo elegido.")
            return None
        if previo is not None and ruta != Path(previo):
            self.log.info("Escritura rechazada: el documento activo cambió después de presentar la aprobación.")
            return None
        if previo is None and not ruta.is_relative_to(self.raiz):
            if not await asyncio.to_thread(self.confirmar, str(ruta)):
                self.log.info("Escritura rechazada: el modelo activo está fuera de la carpeta vinculada.")
                return None
        return str(ruta)
