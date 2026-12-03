"""Selecciona las salidas que el conector puede entregar al gestor."""
import mimetypes
import os
import secrets
from urllib.error import HTTPError
from urllib.request import Request, build_opener

from .carpetas import dentro
from .vinculacion import _SinRedireccion


def salidas(raiz, candidatas):
    validas, omitidas = [], []
    for item in candidatas:
        ruta = item["ruta"]
        try:
            local = dentro(raiz, ruta, existe=True)
            if not local.is_file():
                raise ValueError("La salida no es un archivo.")
        except (OSError, RuntimeError, ValueError):
            omitidas.append(ruta)
        else:
            validas.append((ruta, local))
    return validas, omitidas


def subir(servidor, token, sesion_id, ruta, archivo, archivo_id=None):
    frontera = "GSP-" + secrets.token_hex(24)
    nombre = archivo.name.replace('"', "").replace("\r", "").replace("\n", "")
    mime = mimetypes.guess_type(nombre)[0] or "application/octet-stream"
    campos = {"ruta": ruta}
    if archivo_id is not None:
        campos["archivo_id"] = str(archivo_id)
    inicio = b"".join(
        f'--{frontera}\r\nContent-Disposition: form-data; name="{clave}"\r\n\r\n{valor}\r\n'.encode()
        for clave, valor in campos.items()
    ) + (
        f'--{frontera}\r\nContent-Disposition: form-data; name="archivo"; filename="{nombre}"\r\n'
        f"Content-Type: {mime}\r\n\r\n"
    ).encode()
    final = f"\r\n--{frontera}--\r\n".encode()
    with archivo.open("rb") as fuente:
        longitud = len(inicio) + os.fstat(fuente.fileno()).st_size + len(final)

        def cuerpo():
            yield inicio
            while bloque := fuente.read(64 * 1024):
                yield bloque
            yield final

        solicitud = Request(f"{servidor}/conector/sesiones/{sesion_id}/archivos", data=cuerpo(), headers={
            "Authorization": f"Bearer {token}", "Accept": "application/json",
            "Content-Type": f"multipart/form-data; boundary={frontera}", "Content-Length": str(longitud),
        })
        try:
            with build_opener(_SinRedireccion()).open(solicitud, timeout=35):
                pass
        except HTTPError as error:
            raise OSError(f"El gestor rechazó la salida (HTTP {error.code}).") from None
