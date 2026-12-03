import asyncio
import sys

import pytest


@pytest.mark.parametrize("cancelar", [False, True])
def test_mcp_progreso_y_final_del_proceso(tmp_path, cancelar):
    from conector.conector_gsp.mcp.motor_autocad import Motor, servir

    ejecutados = []

    async def iniciar(*argumentos, **opciones):
        proceso = await asyncio.create_subprocess_exec(*argumentos, **opciones)
        ejecutados.append(proceso)
        return proceso

    fuente = tmp_path / "falso.py"
    fuente.write_text(
        "import time\n"
        "print('{\"fase\":\"Analizando entidades\"}', flush=True)\n"
        "time.sleep(30)\n",
        encoding="utf-8",
    )

    async def prueba():
        entrada, salida = asyncio.Queue(), asyncio.Queue()
        motor = Motor(lambda nombre: [sys.executable, "-B", str(fuente)], tmp_path,
                      limite=10 if cancelar else 1, iniciar=iniciar)
        servidor = asyncio.create_task(servir(entrada.get, salida.put_nowait, motor))
        try:
            await entrada.put({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
            herramientas = (await salida.get())["result"]["tools"]
            assert {f["name"] for f in herramientas} == {"analizar", "computo"}
            assert all(f["annotations"]["readOnlyHint"] for f in herramientas)
            await entrada.put({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
                "name": "analizar", "arguments": {}, "_meta": {"progressToken": "avance"},
            }})
            aviso = await salida.get()
            assert aviso["method"] == "notifications/progress"
            assert aviso["params"]["progressToken"] == "avance"
            assert aviso["params"]["message"] == "Analizando entidades"
            if cancelar:
                await entrada.put({"jsonrpc": "2.0", "method": "notifications/cancelled",
                                   "params": {"requestId": 2}})
            respuesta = await salida.get()
            assert respuesta["id"] == 2 and respuesta["result"]["isError"]
            esperado = "cancelada" if cancelar else "tiempo"
            assert esperado in respuesta["result"]["content"][0]["text"]
            assert ejecutados[0].returncode is not None
        finally:
            await entrada.put(None)
            await servidor

    asyncio.run(asyncio.wait_for(prueba(), timeout=12))


def test_motor_rechaza_el_dwg_activo_distinto(tmp_path):
    from types import SimpleNamespace

    from conector.conector_gsp.mcp.motor_autocad import motor_activo

    dibujo, otro = tmp_path / "autorizado.dwg", tmp_path / "otro.dwg"
    dibujo.touch()
    otro.touch()
    avisos = []
    with pytest.raises(ValueError, match="documento activo.*copia autorizada"):
        motor_activo("analizar", dibujo, tmp_path, avisos.append,
                     obtener=lambda: SimpleNamespace(FullName=str(otro)))
    assert not list(tmp_path.glob("*.json"))


def test_config_autocad_publica_solo_lecturas_y_fija_la_copia(tmp_path, monkeypatch):
    from conector.conector_gsp.codex_app_server import ErrorRPC
    from conector.conector_gsp.sesion import _config_sesion

    dibujo = tmp_path / "prueba.dwg"
    dibujo.touch()
    carpeta = tmp_path / "informes"
    carpeta.mkdir()
    monkeypatch.setenv("GSP_AUTOCAD_TOPE", "7")
    configuracion = _config_sesion(carpeta, "autocad", tmp_path.resolve(), None)["mcp_servers"]["motor-autocad"]
    assert configuracion["enabled_tools"] == ["analizar", "computo"]
    assert configuracion["tool_timeout_sec"] == 17
    assert configuracion["args"][3] == str(dibujo.resolve())
    assert configuracion["args"][4] == str(carpeta)
    (tmp_path / "otra.dwg").touch()
    with pytest.raises(ErrorRPC, match="una sola copia"):
        _config_sesion(carpeta, "autocad", tmp_path.resolve(), None)
