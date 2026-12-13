"""Registro en memoria. Uvicorn corre con un worker, según Dockerfile."""
import asyncio
from dataclasses import dataclass, field
from threading import Lock

from fastapi import WebSocket, WebSocketDisconnect

from app.conector_protocolo import Salida


@dataclass(eq=False)
class Conexion:
    socket: WebSocket
    dispositivo: dict
    loop: asyncio.AbstractEventLoop
    capacidades: dict = field(default_factory=dict)
    saludada: bool = False
    _lock_envio: asyncio.Lock = field(default_factory=asyncio.Lock)
    _cerrada: bool = False

    async def enviar(self, mensaje: Salida):
        async with self._lock_envio:
            if self._cerrada:
                return False
            try:
                await self.socket.send_json(mensaje.model_dump(mode="json"))
            except (RuntimeError, OSError, WebSocketDisconnect):
                self._cerrada = True
                return False
            return True

    async def cerrar(self, codigo):
        async with self._lock_envio:
            if self._cerrada:
                return
            self._cerrada = True
            try:
                await self.socket.close(code=codigo)
            except (RuntimeError, OSError, WebSocketDisconnect):
                pass


_conexiones: dict[int, Conexion] = {}
_lock = Lock()


async def _en_su_loop(conexion, operacion, *args):
    if conexion.loop is asyncio.get_running_loop():
        return await operacion(*args)
    if not conexion.loop.is_running():
        return False
    # TestClient usa un loop por conexión. En producción todas comparten el worker.
    corrutina = operacion(*args)
    try:
        futuro = asyncio.run_coroutine_threadsafe(corrutina, conexion.loop)
    except RuntimeError:
        corrutina.close()
        return False
    return await asyncio.wrap_future(futuro)


async def registrar(socket, dispositivo):
    conexion = Conexion(socket, dispositivo, asyncio.get_running_loop())
    with _lock:
        anterior = _conexiones.get(dispositivo["id"])
        _conexiones[dispositivo["id"]] = conexion
    if anterior is not None:
        await _en_su_loop(anterior, anterior.cerrar, 4409)
    return conexion


def quitar(conexion):
    dispositivo_id = conexion.dispositivo["id"]
    with _lock:
        if _conexiones.get(dispositivo_id) is conexion:
            del _conexiones[dispositivo_id]


def vigente(conexion):
    with _lock:
        return _conexiones.get(conexion.dispositivo["id"]) is conexion


def actualizar_capacidades(conexion, capacidades):
    with _lock:
        if _conexiones.get(conexion.dispositivo["id"]) is conexion:
            conexion.capacidades = capacidades
            conexion.saludada = True


def conectados(empresa_id, usuario_id):
    with _lock:
        return [
            {"id": c.dispositivo["id"], "nombre": c.dispositivo["nombre"], "capacidades": c.capacidades}
            for c in _conexiones.values()
            if (c.dispositivo["empresa_id"], c.dispositivo["usuario_id"]) == (empresa_id, usuario_id)
        ]


def para_sesion(dispositivo_id, empresa_id, usuario_id, disciplina):
    with _lock:
        conexion = _conexiones.get(dispositivo_id)
        if conexion is None or not conexion.saludada:
            return None
        if (conexion.dispositivo["empresa_id"], conexion.dispositivo["usuario_id"]) != (empresa_id, usuario_id):
            return None
        if disciplina == "general" or (conexion.capacidades.get(disciplina) or {}).get("disponible"):
            return conexion
    return None


async def enviar(dispositivo_id, mensaje: Salida, conexion=None):
    if conexion is None:
        with _lock:
            conexion = _conexiones.get(dispositivo_id)
    if conexion is None or conexion.dispositivo["id"] != dispositivo_id or not vigente(conexion):
        return False
    if not await _en_su_loop(conexion, conexion.enviar, mensaje):
        quitar(conexion)
        return False
    return True


async def revocar(dispositivo_id):
    with _lock:
        conexion = _conexiones.pop(dispositivo_id, None)
    if conexion is not None:
        await _en_su_loop(conexion, conexion.cerrar, 4401)
