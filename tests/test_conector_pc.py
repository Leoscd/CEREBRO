"""Las pruebas no usan el Credential Manager ni abren una bandeja de Windows."""
import asyncio
import json
import logging

import pytest
from websockets.asyncio.server import serve

from app.conector_protocolo import Hola, Pong, SesionFin, validar
from conector.conector_gsp.canal import Canal
from conector.conector_gsp.config import Config, ConfigLocal
from conector.conector_gsp.registro import configurar
from conector.conector_gsp.vinculacion import vincular
from tests.test_conector_canal import conectados, esperar, pc_falsa as pc_falsa
from tests.test_dispositivos import CUENTA

TOKEN = "a" * 43
CAPACIDADES = {"revit": {"disponible": True, "documento_activo": None}, "version_codex": "0.156.1"}


class CredencialesFalsas:
    def __init__(self, token=None):
        self.token = token
        self.borradas = 0

    def leer(self, servidor):
        return self.token

    def guardar(self, servidor, token):
        self.token = token

    def borrar(self, servidor):
        self.token = None
        self.borradas += 1


def test_handshake_hola_ping_sesion_y_token_fuera_del_log(tmp_path):
    async def prueba():
        recibidos = []
        credenciales = CredencialesFalsas(TOKEN)
        local = ConfigLocal(tmp_path)
        log = configurar(local)

        async def falso(ws):
            recibidos.append(ws.request.headers["Authorization"])
            recibidos.append(validar(await ws.recv()))
            await ws.send(json.dumps({"v": 1, "tipo": "ping"}))
            recibidos.append(validar(await ws.recv()))
            await ws.send(json.dumps({"v": 1, "tipo": f"desconocido-{TOKEN}"}))
            await ws.send(json.dumps({
                "v": 1, "tipo": "sesion_iniciar", "sesion_id": 11, "disciplina": "general",
                "proyecto": {"codigo": "PR-1", "nombre": "Prueba"}, "archivo": None, "pedido": "Probar",
            }))
            recibidos.append(validar(await ws.recv()))
            await ws.close(code=4401)

        async with serve(falso, "127.0.0.1", 0) as servidor:
            config = Config(f"http://127.0.0.1:{servidor.sockets[0].getsockname()[1]}", "Equipo falso")
            local.guardar(config)
            canal = Canal(config, credenciales, lambda: CAPACIDADES, log=log)
            await asyncio.wait_for(canal.ejecutar(), 5)
        assert recibidos[0] == f"Bearer {TOKEN}"
        assert isinstance(recibidos[1], Hola) and recibidos[1].capacidades.revit.disponible
        assert isinstance(recibidos[2], Pong)
        fin = recibidos[3]
        assert isinstance(fin, SesionFin) and fin.estado == "fallida" and fin.sesion_id == 11
        assert "todavía no ejecuta" in fin.error
        assert canal.estado == "desvinculado" and credenciales.borradas == 1
        assert TOKEN not in local.archivo.read_text(encoding="utf-8")
        registro = local.log.read_text(encoding="utf-8")
        assert TOKEN not in registro and "desconocido" in registro
        for manejador in tuple(log.handlers):
            log.removeHandler(manejador)
            manejador.close()

    asyncio.run(prueba())


@pytest.mark.parametrize(("codigo", "estado", "borradas"), [(4401, "desvinculado", 1), (4409, "reemplazado", 0)])
def test_espera_creciente_y_salida_definitiva(codigo, estado, borradas):
    async def prueba():
        enlaces = 0
        esperas = []
        credenciales = CredencialesFalsas(TOKEN)

        async def falso(ws):
            nonlocal enlaces
            enlaces += 1
            await ws.recv()
            await ws.close(code=1011 if enlaces < 3 else codigo)

        async def esperar(segundos):
            esperas.append(segundos)

        async with serve(falso, "127.0.0.1", 0) as servidor:
            config = Config(f"http://127.0.0.1:{servidor.sockets[0].getsockname()[1]}", "Equipo falso")
            canal = Canal(config, credenciales, dict, esperar=esperar, jitter=lambda *_: 1)
            await asyncio.wait_for(canal.ejecutar(), 5)
        assert enlaces == 3 and esperas == [1, 2]
        assert canal.estado == estado and credenciales.borradas == borradas

    asyncio.run(prueba())


def test_vinculacion_verifica_identidad_y_guarda_token_solo_en_credenciales(tmp_path, caplog):
    local = ConfigLocal(tmp_path)
    credenciales = CredencialesFalsas()
    pedidos = []

    def http(url, *, datos=None, token=None):
        pedidos.append((url, datos, token))
        return {"token": TOKEN} if datos else {"nombre": "Equipo falso"}

    with caplog.at_level(logging.INFO):
        vincular(local, credenciales, "AB23CD45", "https://gestor.example", "Equipo falso", http=http)
    assert pedidos == [
        ("https://gestor.example/conector/vincular", {"codigo": "AB23CD45", "nombre_equipo": "Equipo falso"}, None),
        ("https://gestor.example/conector/yo", None, TOKEN),
    ]
    assert credenciales.token == TOKEN
    assert local.leer() == Config("https://gestor.example", "Equipo falso")
    assert TOKEN not in local.archivo.read_text(encoding="utf-8") and TOKEN not in caplog.text


def test_pausa_avisa_y_no_despacha_sesiones_nuevas():
    async def prueba():
        hola = asyncio.Event()
        mensajes = []

        async def falso(ws):
            mensajes.append(validar(await ws.recv()))
            canal.pausar(True)
            mensajes.append(validar(await ws.recv()))
            await ws.send(json.dumps({"v": 1, "tipo": "sesion_iniciar", "sesion_id": 15}))
            mensajes.append(validar(await ws.recv()))
            hola.set()
            await ws.wait_closed()

        async def despachar(mensaje, enviar):
            pytest.fail("El conector pausado despachó una sesión")

        async with serve(falso, "127.0.0.1", 0) as servidor:
            url = f"http://127.0.0.1:{servidor.sockets[0].getsockname()[1]}"
            canal = Canal(Config(url, "Equipo falso"), CredencialesFalsas(TOKEN), lambda: CAPACIDADES,
                          despachar=despachar)
            tarea = asyncio.create_task(canal.ejecutar())
            try:
                await asyncio.wait_for(hola.wait(), 5)
                assert canal.estado == "pausado"
            finally:
                canal.detener()
                await asyncio.wait_for(tarea, 5)
        assert mensajes[0].capacidades.pausado is False
        assert mensajes[1].capacidades.pausado is True
        assert mensajes[1].capacidades.revit.disponible is False
        assert mensajes[2].estado == "fallida" and "pausado" in mensajes[2].error

    asyncio.run(prueba())


def test_mis_dispositivos_muestra_conexion_y_pausa(mundo, como, pc_falsa):
    ana = mundo["ana"]
    web, pc = como(ana["email"]), pc_falsa(ana)
    with pc.ws() as ws:
        pc.hola(ws)
        esperar(lambda: conectados(ana) and conectados(ana)[0]["capacidades"])
        assert ">Conectado<" in web.get(CUENTA).text
        pc.hola(ws, {"pausado": True})
        esperar(lambda: conectados(ana) and conectados(ana)[0]["capacidades"].get("pausado"))
        assert ">Pausado<" in web.get(CUENTA).text
    esperar(lambda: not conectados(ana))
    assert ">Conectado<" not in web.get(CUENTA).text


@pytest.mark.parametrize("url", ["http://gestor.example", "https://usuario:clave@gestor.example", "https://sitio/ruta"])
def test_url_no_enviable(url):
    with pytest.raises(ValueError):
        Config(url, "Equipo")
