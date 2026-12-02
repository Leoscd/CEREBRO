import asyncio
from time import monotonic, sleep

import pytest
from starlette.websockets import WebSocketDisconnect

from tests.conftest import csrf_de
from tests.test_dispositivos import CUENTA, YO, cabeceras, generar, vincular

RUTA = "/conector/ws"
CAPACIDADES = {
    "revit": {"disponible": True, "version": "2026", "documento_activo": "Copia de prueba"},
    "autocad": {"disponible": False},
    "version_kit": "1.2",
    "version_codex": "0.156.1",
}


class ConectorFalso:
    def __init__(self, pc, token, dispositivo):
        self.pc, self.token, self.dispositivo = pc, token, dispositivo

    def ws(self):
        return self.pc.websocket_connect(RUTA, headers=cabeceras(self.token))

    @staticmethod
    def hola(ws, capacidades=None):
        ws.send_json({"v": 1, "tipo": "hola", "capacidades": capacidades or CAPACIDADES})


@pytest.fixture()
def pc_falsa(como, app_client):
    def conectar(usuario, nombre="PC falsa"):
        web, pc = como(usuario["email"]), app_client()
        token = vincular(pc, generar(web, usuario), nombre).json()["token"]
        return ConectorFalso(pc, token, pc.get(YO, headers=cabeceras(token)).json())

    return conectar


def esperar(condicion):
    hasta = monotonic() + 3
    while monotonic() < hasta:
        if resultado := condicion():
            return resultado
        sleep(0.01)
    resultado = condicion()
    assert resultado, "No se observó el cambio del conector"
    return resultado


def conectados(usuario):
    from app import conector_hub

    return conector_hub.conectados(usuario["empresa_id"], usuario["id"])


def test_hola_envio_y_desconexion(db, mundo, pc_falsa):
    ana = mundo["ana"]
    pc = pc_falsa(ana)
    with pc.ws() as ws:
        pc.hola(ws)
        dispositivos = esperar(lambda: (filas := conectados(ana)) and filas[0]["capacidades"] and filas)
        assert dispositivos[0]["capacidades"] == CAPACIDADES
        from app import conector_hub
        from app.conector_protocolo import Ping

        assert asyncio.run(conector_hub.enviar(pc.dispositivo["id"], Ping()))
        assert ws.receive_json() == {"v": 1, "tipo": "ping"}
        ws.send_json({"v": 1, "tipo": "pong"})
        assert db.execute(
            "SELECT capacidades FROM dispositivos WHERE id=%s", (pc.dispositivo["id"],)
        ).fetchone()["capacidades"] == CAPACIDADES
    esperar(lambda: not conectados(ana))


def test_autenticacion_revocacion_y_reemplazo(mundo, como, app_client, pc_falsa):
    ana = mundo["ana"]
    pc = pc_falsa(ana)
    with app_client().websocket_connect(RUTA, headers=cabeceras("A" * 43)) as ws:
        with pytest.raises(WebSocketDisconnect) as invalido:
            ws.receive_json()
    assert invalido.value.code == 4401
    with pc.ws() as anterior:
        with pc.ws() as actual:
            assert anterior.receive()["code"] == 4409
            pc.hola(actual)
            esperar(lambda: conectados(ana) and conectados(ana)[0]["capacidades"])
            revocar = f"{CUENTA}/{pc.dispositivo['id']}/revocar"
            assert como(ana["email"]).post(revocar, data={"csrf": csrf_de(ana)}).status_code == 303
            assert actual.receive()["code"] == 4401
    assert not conectados(ana)
    with pc.ws() as ws:
        with pytest.raises(WebSocketDisconnect) as revocado:
            ws.receive_json()
    assert revocado.value.code == 4401


def test_invalidos_y_tamano(mundo, pc_falsa):
    ana = mundo["ana"]
    pc = pc_falsa(ana)
    with pc.ws() as ws:
        from app.conector_protocolo import MAX_BYTES

        ws.send_text("{")
        ws.send_json({"v": 2, "tipo": "pong"})
        ws.send_json({"v": 1, "tipo": "pong", "empresa_id": ana["empresa_id"]})
        pc.hola(ws)
        esperar(lambda: conectados(ana) and conectados(ana)[0]["capacidades"])
        for _ in range(18):
            ws.send_json({"v": 1, "tipo": "no-contemplado"})
        assert ws.receive()["code"] == 4400
    with pc.ws() as ws:
        ws.send_text("á" * (MAX_BYTES // 2 + 1))
        assert ws.receive()["code"] == 1009


@pytest.mark.parametrize("version", ["true", "1.0", '"1"'])
def test_numero_de_version_estricto(version):
    from app.conector_protocolo import validar

    with pytest.raises(ValueError):
        validar('{"v":' + version + ',"tipo":"pong"}')


def test_hub_aislado(mundo, pc_falsa):
    ana, beto, otra = (mundo[k] for k in ("ana", "beto", "admin_b"))
    pc_ana, pc_beto, pc_otra = pc_falsa(ana), pc_falsa(beto), pc_falsa(otra)
    with pc_ana.ws(), pc_beto.ws(), pc_otra.ws():
        for usuario, pc in ((ana, pc_ana), (beto, pc_beto), (otra, pc_otra)):
            assert [d["id"] for d in esperar(lambda: conectados(usuario))] == [pc.dispositivo["id"]]
        from app import conector_hub

        assert not conector_hub.conectados(ana["empresa_id"], otra["id"])
