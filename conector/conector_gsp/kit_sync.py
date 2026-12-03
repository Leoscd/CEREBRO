"""Instala un kit verificado junto a la configuración local."""
import hashlib
import json
import re
from io import BytesIO
from pathlib import PureWindowsPath
from stat import S_IFMT, S_IFREG
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, build_opener
from zipfile import BadZipFile, ZipFile

from .config import ConfigLocal, directorio_local, normalizar_servidor
from .credenciales import CredencialesWindows
from .vinculacion import _SinRedireccion

_TOPE = 8 * 1024 * 1024
_MAX_ARCHIVOS = 256
_VERSION = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)")


class ErrorKit(RuntimeError):
    pass


def _descargar(url, token):
    pedido = Request(url, headers={"Authorization": f"Bearer {token}", "Accept": "application/zip"})
    try:
        with build_opener(_SinRedireccion()).open(pedido, timeout=10) as r:
            return r.status, r.headers, r.read(_TOPE + 1)
    except HTTPError as error:
        if error.code == 304:
            return 304, error.headers, b""
        raise ErrorKit(f"El gestor rechazó el pedido del kit (HTTP {error.code}).") from None
    except OSError:
        raise ErrorKit("No se pudo consultar el kit en el gestor.") from None


def _rutas(entradas):
    leidas = set()
    for entrada in entradas:
        partes = entrada.filename.split("/")
        ruta = PureWindowsPath(entrada.filename)
        clave = entrada.filename.casefold()
        if (any(not p or p in (".", "..") or p.endswith((" ", ".")) or PureWindowsPath(p).is_reserved()
                for p in partes)
                or any(c in entrada.filename for c in '\\:<>"|?*') or ruta.drive or clave in leidas
                or any(ord(c) < 32 for c in entrada.orig_filename)
                or entrada.is_dir() or S_IFMT(entrada.external_attr >> 16) not in (0, S_IFREG)):
            raise ErrorKit("El kit contiene una ruta inválida.")
        leidas.add(clave)


def _extraer(zip_, version, destino):
    entradas = zip_.infolist()
    if len(entradas) > _MAX_ARCHIVOS or sum(e.file_size for e in entradas) > _TOPE:
        raise ErrorKit("El kit supera el tamaño permitido.")
    _rutas(entradas)
    archivos = {e.filename for e in entradas}
    manifiesto = json.loads(zip_.read("MANIFIESTO.json"))
    if (not isinstance(manifiesto, dict) or manifiesto.get("version") != version
            or not isinstance(manifiesto.get("archivos"), dict)
            or set(manifiesto["archivos"]) != archivos - {"MANIFIESTO.json"}
            or not {"VERSION", "AGENTS.md"} <= archivos):
        raise ErrorKit("El manifiesto del kit es inválido.")
    if zip_.read("VERSION").decode("utf-8").strip() != version:
        raise ErrorKit("La versión del kit no coincide con el archivo.")
    for entrada in entradas:
        contenido = zip_.read(entrada)
        nombre = entrada.filename
        if nombre != "MANIFIESTO.json" and hashlib.sha256(contenido).hexdigest() != manifiesto["archivos"][nombre]:
            raise ErrorKit("Un archivo del kit no coincide con su SHA-256.")
        ruta = destino.joinpath(*nombre.split("/"))
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_bytes(contenido)


def _instalar(datos, version, destino):
    with TemporaryDirectory(prefix=".kit-", dir=destino.parent, ignore_cleanup_errors=True) as temporal:
        carpeta = destino.parent / temporal
        nuevo, anterior = carpeta / "nuevo", carpeta / "anterior"
        try:
            with ZipFile(BytesIO(datos)) as zip_:
                _extraer(zip_, version, nuevo)
        except ErrorKit:
            raise
        except (BadZipFile, KeyError, OSError, RuntimeError, ValueError):
            raise ErrorKit("No se pudo verificar y extraer el ZIP del kit.") from None
        if destino.exists():
            destino.rename(anterior)
        try:
            nuevo.rename(destino)
        except OSError:
            if anterior.exists():
                anterior.rename(destino)
            raise ErrorKit("No se pudo reemplazar el kit local.") from None


def sincronizar(local, servidor, token, *, descargar=_descargar):
    destino = local.ruta / "kit"
    if destino.is_symlink() or destino.is_junction():
        raise ErrorKit("La carpeta del kit local no debe ser un enlace.")
    try:
        actual = (destino / "VERSION").read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        actual = ""
    url = normalizar_servidor(servidor) + "/conector/kit"
    if _VERSION.fullmatch(actual):
        url += "?" + urlencode({"version": actual})
    estado, headers, datos = descargar(url, token)
    if estado == 304 and actual:
        return actual
    version = headers.get("X-Kit-Version", "")
    if estado != 200 or not _VERSION.fullmatch(version):
        raise ErrorKit("El gestor no devolvió una versión válida del kit.")
    if len(datos) > _TOPE or hashlib.sha256(datos).hexdigest() != headers.get("X-Kit-SHA256"):
        raise ErrorKit("El ZIP no coincide con su SHA-256 o supera el tamaño permitido.")
    local.ruta.mkdir(parents=True, exist_ok=True)
    _instalar(datos, version, destino)
    return version


def main():
    local = ConfigLocal(directorio_local())
    config = local.leer()
    if config is None or not (token := CredencialesWindows().leer(config.servidor)):
        raise SystemExit("Vinculá primero este equipo con el gestor.")
    try:
        version = sincronizar(local, config.servidor, token)
    except (ErrorKit, OSError) as error:
        raise SystemExit(str(error)) from None
    print(f"Kit {version} disponible.")


if __name__ == "__main__":
    main()
