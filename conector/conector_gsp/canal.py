"""WebSocket v1 de la PC. El despachador recibe mensajes sin demorar la lectura del canal."""
import asyncio
import json
import logging
import random
from time import monotonic

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, InvalidHandshake

MAX_BYTES = 256 * 1024
LOG = logging.getLogger("gsp-conector")
_SESIONES = {"sesion_iniciar", "aprobacion_respuesta", "sesion_interrumpir"}


async def _sesion_fallida(enviar, sesion_id, motivo):
    await enviar({"v": 1, "tipo": "sesion_fin", "sesion_id": sesion_id, "estado": "fallida", "error": motivo})


async def sin_sesiones(mensaje, enviar):
    if mensaje["tipo"] == "sesion_iniciar":
        await _sesion_fallida(enviar, mensaje["sesion_id"], "El conector todavía no ejecuta sesiones.")


class Canal:
    def __init__(self, config, credenciales, capacidades, *, despachar=sin_sesiones,
                 log=LOG, esperar=None, jitter=random.uniform, al_conectar=None, al_desconectar=None):
        self.config = config
        self.credenciales = credenciales
        self.capacidades = capacidades
        self.despachar = despachar
        self.log = log
        self.estado = "desvinculado"
        self.pausado = False
        self.al_cambiar = lambda estado: None
        self._detenido = False
        self._loop = None
        self._esperar = esperar or self._esperar_reintento
        self._jitter = jitter
        self.al_conectar = al_conectar
        self.al_desconectar = al_desconectar

    def _publicar(self, estado):
        if estado != self.estado:
            self.estado = estado
            self.log.info("Estado del conector: %s", estado)
            self.al_cambiar(estado)

    def _avisar(self):
        loop = self._loop
        if loop is not None:
            try:
                loop.call_soon_threadsafe(self._cambio.set)
            except RuntimeError:
                pass

    def pausar(self, si):
        self.pausado = si
        self._avisar()

    def detener(self):
        self._detenido = True
        self._avisar()

    async def _esperar_reintento(self, segundos):
        hasta = monotonic() + segundos
        while not self._detenido and (restante := hasta - monotonic()) > 0:
            self._cambio.clear()
            try:
                await asyncio.wait_for(self._cambio.wait(), restante)
            except TimeoutError:
                break

    async def _hola(self, enviar, sesiones_activas=None):
        capacidades = await asyncio.to_thread(self.capacidades)
        pausado = self.pausado
        capacidades = capacidades | {"pausado": pausado}
        if pausado:
            capacidades = capacidades | {
                programa: {"disponible": False, "documento_activo": None}
                for programa in ("revit", "autocad", "sketchup")
            }
        saludo = {"v": 1, "tipo": "hola", "capacidades": capacidades}
        if sesiones_activas is not None:
            saludo["sesiones_activas"] = sesiones_activas
        await enviar(saludo)
        self._publicar("pausado" if pausado else "conectado")

    async def _control(self, socket, enviar):
        while True:
            await self._cambio.wait()
            self._cambio.clear()
            if self._detenido:
                await socket.close()
                return
            await self._hola(enviar)

    async def _recibir(self, texto, enviar):
        try:
            msg = json.loads(texto) if isinstance(texto, str) else None
        except (ValueError, RecursionError):
            msg = None
        if not isinstance(msg, dict) or type(msg.get("v")) is not int or msg["v"] != 1:
            self.log.warning("Mensaje inválido del gestor ignorado.")
            return
        tipo = msg.get("tipo")
        if tipo == "ping":
            await enviar({"v": 1, "tipo": "pong"})
            return
        if not isinstance(tipo, str) or tipo not in _SESIONES:
            self.log.warning("Mensaje desconocido del gestor ignorado.")
            return
        sesion_id = msg.get("sesion_id")
        if type(sesion_id) is not int or not 0 < sesion_id < 2**63:
            self.log.warning("Mensaje de sesión inválido del gestor ignorado.")
        elif self.pausado and tipo == "sesion_iniciar":
            await _sesion_fallida(enviar, sesion_id, "El conector está pausado.")
        else:
            await self.despachar(msg, enviar)

    async def _enlace(self, token):
        async with connect(
            self.config.websocket, additional_headers={"Authorization": f"Bearer {token}"},
            proxy=None, max_size=MAX_BYTES, open_timeout=5, close_timeout=2,
        ) as socket:
            async def enviar(mensaje):
                trama = json.dumps(mensaje, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
                if len(trama.encode("utf-8")) > MAX_BYTES:
                    raise ValueError("El mensaje supera el tope del canal.")
                await socket.send(trama)

            sesiones_activas = await self.al_conectar(token) if self.al_conectar is not None else None
            await self._hola(enviar, sesiones_activas)
            control = asyncio.create_task(self._control(socket, enviar))
            try:
                async for mensaje in socket:
                    if self._detenido:
                        break
                    await self._recibir(mensaje, enviar)
            finally:
                control.cancel()
                await asyncio.gather(control, return_exceptions=True)
                if self.al_desconectar is not None:
                    await self.al_desconectar()

    async def ejecutar(self):
        self._loop = asyncio.get_running_loop()
        self._cambio = asyncio.Event()
        try:
            if self.config is None or not (token := self.credenciales.leer(self.config.servidor)):
                self.log.info("Vinculá el equipo con un código del gestor.")
                return
            base = 1
            self._publicar("conectando")
            while not self._detenido:
                inicio = monotonic()
                try:
                    await self._enlace(token)
                except ConnectionClosed as error:
                    codigo = error.rcvd.code if error.rcvd else None
                    if codigo == 4401:
                        if self.credenciales.leer(self.config.servidor) == token:
                            self.credenciales.borrar(self.config.servidor)
                        self._publicar("desvinculado")
                        return
                    if codigo == 4409:
                        self._publicar("reemplazado")
                        return
                    self.log.info("El canal se cerró (código %s).", codigo)
                except (OSError, TimeoutError, InvalidHandshake):
                    self.log.info("El gestor no está disponible por el canal WebSocket.")
                if self._detenido:
                    break
                if monotonic() - inicio >= 30:
                    base = 1
                self._publicar("reconectando")
                await self._esperar(min(60, base * self._jitter(0.8, 1.2)))
                base = min(60, base * 2)
        finally:
            self._loop = None
