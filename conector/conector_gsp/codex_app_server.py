"""Cliente JSON-RPC por stdio para un app-server dedicado a la sesión."""
import asyncio
import json
import os
import shutil
import subprocess
from itertools import count
from pathlib import Path

_MAX_LINEA = 2 * 1024 * 1024


class ErrorRPC(RuntimeError):
    pass


def binario_codex():
    if os.name != "nt":
        return shutil.which("codex")
    shim = shutil.which("codex.cmd")
    if shim:
        npm = Path(shim).parent / "node_modules" / "@openai" / "codex" / "node_modules" / "@openai"
        for nombre, arq in (("codex-win32-x64", "x86_64"), ("codex-win32-arm64", "aarch64")):
            exe = npm / nombre / "vendor" / f"{arq}-pc-windows-msvc" / "bin" / "codex.exe"
            if exe.is_file():
                return str(exe)
    return shutil.which("codex.exe")


def entorno_aislado(casa):
    casa = Path(casa).resolve()
    real = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").resolve()
    if casa.is_relative_to(real) or casa.is_relative_to(Path.home().resolve() / ".codex"):
        raise ValueError("Elegí una carpeta separada del perfil real de Codex.")
    casa.mkdir(parents=True, exist_ok=True)
    sysvars = {"PATH", "PATHEXT", "SYSTEMROOT", "SYSTEMDRIVE", "COMSPEC", "WINDIR", "HOME", "USERPROFILE",
               "APPDATA", "LOCALAPPDATA", "HOMEDRIVE", "HOMEPATH", "TEMP", "TMP", "PROGRAMFILES",
               "PROGRAMFILES(X86)", "PROGRAMDATA", "LANG", "SSL_CERT_FILE", "SSL_CERT_DIR"}
    entorno = {k: v for k, v in os.environ.items() if k.upper() in sysvars}
    return entorno | {"CODEX_HOME": str(casa), "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}


class AppServer:
    def __init__(self, proceso):
        self.proceso = proceso
        self._resp = {}
        self._ids = count(1)
        self._eventos = asyncio.Queue()
        self._escritura = asyncio.Lock()
        self._cerrado = False
        self._lector = asyncio.create_task(self._leer())

    @classmethod
    async def iniciar(cls, comando, cwd, entorno):
        try:
            proceso = await asyncio.create_subprocess_exec(
                *comando, cwd=cwd, env=entorno, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL, limit=_MAX_LINEA, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except OSError:
            raise ErrorRPC("No se pudo iniciar el app-server instalado.") from None
        return cls(proceso)

    async def __aenter__(self):
        return self

    async def __aexit__(self, tipo, error, traceback):
        if self.proceso.returncode is None:
            try:
                self.proceso.terminate()
            except ProcessLookupError:
                pass
        await self.proceso.wait()
        self._lector.cancel()
        await asyncio.gather(self._lector, return_exceptions=True)

    async def _leer(self):
        try:
            while linea := await self.proceso.stdout.readline():
                try:
                    mensaje = json.loads(linea)
                except (ValueError, RecursionError):
                    continue
                if not isinstance(mensaje, dict):
                    continue
                if "method" in mensaje:
                    self._eventos.put_nowait(mensaje)
                    continue
                id_ = mensaje.get("id")
                if type(id_) is int and (pendiente := self._resp.get(id_)) and not pendiente.done():
                    pendiente.set_result(mensaje)
        except (OSError, ValueError):
            pass
        finally:
            self._cerrado = True
            for pendiente in self._resp.values():
                if not pendiente.done():
                    pendiente.set_exception(ErrorRPC("El app-server cerró la conexión."))
            self._eventos.put_nowait(None)

    async def enviar(self, mensaje):
        if self._cerrado:
            raise ErrorRPC("El app-server cerró la conexión.")
        contenido = (json.dumps(mensaje, ensure_ascii=False, allow_nan=False) + "\n").encode()
        async with self._escritura:
            try:
                self.proceso.stdin.write(contenido)
                await self.proceso.stdin.drain()
            except OSError:
                raise ErrorRPC("El app-server cerró la conexión.") from None

    async def pedir(self, metodo, parametros, *, segundos=30):
        id_ = next(self._ids)
        pendiente = asyncio.get_running_loop().create_future()
        self._resp[id_] = pendiente
        try:
            await self.enviar({"id": id_, "method": metodo, "params": parametros})
            respuesta = await asyncio.wait_for(pendiente, segundos)
        except TimeoutError:
            raise ErrorRPC(f"El app-server no respondió a {metodo} a tiempo.") from None
        finally:
            self._resp.pop(id_, None)
        if "result" not in respuesta:
            raise ErrorRPC(f"El app-server rechazó {metodo}.")
        return respuesta["result"]

    async def siguiente(self):
        if self._cerrado and self._eventos.empty():
            raise ErrorRPC("El app-server cerró la conexión.")
        evento = await self._eventos.get()
        if evento is None:
            raise ErrorRPC("El app-server cerró la conexión.")
        return evento
