"""Canjea el código de un solo uso por el token de este equipo."""
import json
import re
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .config import Config

CODIGO = re.compile(r"[A-Z0-9]{8}", re.ASCII)
TOKEN = re.compile(r"[a-zA-Z0-9_-]{43}", re.ASCII)
_LIMITE_RESPUESTA = 64 * 1024


class ErrorVinculacion(RuntimeError):
    pass


class _SinRedireccion(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def pedir_json(url, *, datos=None, token=None):
    cabeceras = {"Accept": "application/json"}
    cuerpo = None
    if datos is not None:
        cabeceras["Content-Type"] = "application/json"
        cuerpo = json.dumps(datos).encode()
    if token is not None:
        cabeceras["Authorization"] = f"Bearer {token}"
    try:
        with build_opener(_SinRedireccion()).open(Request(url, cuerpo, cabeceras), timeout=10) as respuesta:
            contenido = respuesta.read(_LIMITE_RESPUESTA + 1)
    except HTTPError as error:
        raise ErrorVinculacion(f"El gestor rechazó la solicitud (HTTP {error.code}).") from None
    except (OSError, URLError):
        raise ErrorVinculacion("No se pudo conectar con el gestor.") from None
    if len(contenido) > _LIMITE_RESPUESTA:
        raise ErrorVinculacion("El gestor devolvió una respuesta demasiado grande.")
    try:
        datos = json.loads(contenido)
    except (ValueError, UnicodeError):
        raise ErrorVinculacion("El gestor devolvió una respuesta inválida.") from None
    if not isinstance(datos, dict):
        raise ErrorVinculacion("El gestor devolvió una respuesta inválida.")
    return datos


def vincular(local, credenciales, codigo, servidor, nombre, *, http=pedir_json):
    config = Config(servidor, nombre)
    codigo = codigo.strip().upper()
    if not CODIGO.fullmatch(codigo):
        raise ErrorVinculacion("Ingresá un código de ocho caracteres.")
    respuesta = http(config.servidor + "/conector/vincular",
                     datos={"codigo": codigo, "nombre_equipo": config.nombre})
    token = respuesta.get("token")
    if not isinstance(token, str) or not TOKEN.fullmatch(token):
        raise ErrorVinculacion("El gestor no devolvió un token válido.")
    identidad = http(config.servidor + "/conector/yo", token=token)
    anterior = credenciales.leer(config.servidor)
    credenciales.guardar(config.servidor, token)
    try:
        local.guardar(config)
    except OSError:
        if anterior is None:
            credenciales.borrar(config.servidor)
        else:
            credenciales.guardar(config.servidor, anterior)
        raise
    return identidad
