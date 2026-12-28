import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize(("disciplina", "nombre", "argumentos", "permitido"), [
    ("autocad", "mcp__motor_autocad__analizar", {}, True),
    ("autocad", "mcp__motor_autocad__computo", {}, True),
    ("autocad", "mcp__motor-autocad__analizar", {}, True),
    ("autocad", "mcp__motor_autocad__analizar", {"dibujo": "otro.dwg"}, False),
    ("autocad", "mcp__motor_autocad__generar", {}, False),
    ("autocad", "mcp__motor_autocad_extra__analizar", {}, False),
    ("general", "mcp__motor_autocad__analizar", {}, False),
    ("revit", "mcp__revit_mcp__get_project_info", {}, True),
    ("revit", "mcp__revit_mcp__send_code_to_revit", {}, False),
    ("revit", "mcp__motor_autocad__analizar", {}, False),
])
def test_control_cad_reconoce_nombres_del_app_server(tmp_path, disciplina, nombre, argumentos, permitido):
    from conector.conector_gsp.seguridad import politica_hook

    evento = {"cwd": str(tmp_path), "tool_name": nombre, "tool_input": argumentos}
    assert politica_hook(evento, tmp_path, disciplina) is permitido


@pytest.mark.parametrize("cancelar", [False, True])
def test_mcp_progreso_y_final_del_proceso(tmp_path, cancelar):
    from conector.conector_gsp.mcp.motor_autocad import Motor, servir

    ejecutados = []

    async def iniciar(*argumentos, **opciones):
        assert opciones["stdin"] == asyncio.subprocess.DEVNULL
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
            if not cancelar:
                fallo = (await salida.get())["params"]["message"]
                assert "1 s" in fallo and "Analizando entidades" in fallo
            respuesta = await salida.get()
            if not cancelar:
                assert json.loads(respuesta["result"]["content"][0]["text"])["error"] == fallo
            assert respuesta["id"] == 2 and respuesta["result"]["isError"]
            esperado = "cancelada" if cancelar else "tiempo"
            assert esperado in respuesta["result"]["content"][0]["text"]
            assert ejecutados[0].returncode is not None
        finally:
            await entrada.put(None)
            await servidor

    asyncio.run(asyncio.wait_for(prueba(), timeout=12))


def test_motor_rechaza_el_dwg_activo_distinto(tmp_path):
    from conector.conector_gsp.mcp.motor_autocad import motor_activo

    dibujo, otro = tmp_path / "autorizado.dwg", tmp_path / "otro.dwg"
    dibujo.touch()
    otro.touch()
    avisos = []
    with pytest.raises(ValueError, match="documento activo.*copia autorizada"):
        motor_activo("analizar", dibujo, tmp_path, avisos.append,
                     obtener=lambda: SimpleNamespace(FullName=str(otro)))
    assert not list(tmp_path.glob("*.json"))


@pytest.mark.parametrize("cantidad,tope,minutos,excede", [
    (46510, 1800, 20, False), (340, 1800, None, False), (46510, 600, 20, True), (80000, 1800, 35, True),
])
def test_analisis_con_avance(tmp_path, monkeypatch, cantidad, tope, minutos, excede):
    from conector.conector_gsp.mcp import motor_autocad

    dibujo = tmp_path / "copia.dwg"
    dibujo.touch()
    doc = SimpleNamespace(FullName=str(dibujo), ModelSpace=SimpleNamespace(Count=cantidad))
    entidades = [object() for _ in range(8)]
    com = SimpleNamespace(conectar=None, entidades=lambda documento, zona: entidades)
    monkeypatch.setitem(sys.modules, "motor", SimpleNamespace(com=com))
    avisos, leidas = [], []
    ahora = 0

    def analizar(modulo, run_name):
        nonlocal ahora
        assert com.conectar().ActiveDocument is doc
        for entidad in com.entidades(doc, None):
            leidas.append(entidad)
            ahora += 5
        (Path(sys.argv[-1]) / "copia_analisis.json").write_text("{}")

    monkeypatch.setattr(motor_autocad.runpy, "run_module", analizar)
    motor_autocad.motor_activo("analizar", dibujo, tmp_path, avisos.append,
                              obtener=lambda: doc, tope=tope, reloj=lambda: ahora)
    assert leidas == entidades
    estimaciones = [a for a in avisos if "puede tardar" in a]
    if minutos:
        assert f"{cantidad} entidades: puede tardar unos {minutos} minutos" in estimaciones[0]
        assert ("GSP_AUTOCAD_TOPE" in estimaciones[0]) == excede
    else:
        assert not estimaciones
    assert [a for a in avisos if a.startswith("Leídas")] == [f"Leídas {n} de 8 entidades" for n in (3, 6, 8)]


def test_config_autocad_publica_solo_lecturas_y_fija_la_copia(tmp_path, monkeypatch):
    from conector.conector_gsp.codex_app_server import ErrorRPC
    from conector.conector_gsp.sesion import _config_sesion

    dibujo = tmp_path / "prueba.dwg"
    dibujo.touch()
    carpeta = tmp_path / "informes"
    carpeta.mkdir()
    monkeypatch.delenv("GSP_AUTOCAD_TOPE", raising=False)
    normal = _config_sesion(carpeta, "autocad", tmp_path.resolve(), None)["mcp_servers"]["motor-autocad"]
    assert normal["args"][-2:] == ["--tope", "1800.0"]
    assert normal["tool_timeout_sec"] == 1810
    monkeypatch.setenv("GSP_AUTOCAD_TOPE", "7")
    configuracion = _config_sesion(carpeta, "autocad", tmp_path.resolve(), None)["mcp_servers"]["motor-autocad"]
    assert configuracion["enabled_tools"] == ["analizar", "computo"]
    assert configuracion["tool_timeout_sec"] == 17
    assert configuracion["args"][3] == str(dibujo.resolve())
    assert configuracion["args"][4] == str(carpeta)
    (tmp_path / "otra.dwg").touch()
    with pytest.raises(ErrorRPC, match="una sola copia"):
        _config_sesion(carpeta, "autocad", tmp_path.resolve(), None)


def test_el_inventario_stdio_se_emite_en_utf8(tmp_path):
    from conector.conector_gsp.mcp import motor_autocad

    python_falso = tmp_path / ".venv" / "Scripts" / "python.exe"
    python_falso.parent.mkdir(parents=True)
    python_falso.touch()
    dibujo = tmp_path / "prueba.dwg"
    dibujo.touch()
    pedido = json.dumps({"jsonrpc": "2.0", "id": 8, "method": "tools/list"}) + "\n"
    resultado = subprocess.run([sys.executable, "-B", motor_autocad.__file__, "servir", str(dibujo),
                               str(tmp_path), "--motor", str(tmp_path)], input=pedido.encode(),
                               capture_output=True, env=os.environ | {"PYTHONIOENCODING": "cp1252"},
                               check=True, timeout=10)
    dato = json.loads(resultado.stdout.decode("utf-8"))
    assert "sesión" in dato["result"]["tools"][0]["description"]


def test_el_conector_puede_leer_el_avance_sin_el_evento_de_codex(tmp_path):
    from conector.conector_gsp.mcp.motor_autocad import registrar_avance, seguir_avance

    async def prueba():
        recibidas = []
        avisado = asyncio.Event()
        terminado = asyncio.Event()

        async def enviar(fase):
            recibidas.append(fase)
            avisado.set()

        lectura = asyncio.create_task(seguir_avance(tmp_path, terminado, enviar))
        registrar_avance(tmp_path, "Leyendo metadatos")
        await asyncio.wait_for(avisado.wait(), timeout=2)
        assert recibidas == ["Leyendo metadatos"]
        registrar_avance(tmp_path, "Informe listo")
        terminado.set()
        await lectura
        assert recibidas == ["Leyendo metadatos", "Informe listo"]

    asyncio.run(prueba())


def test_computo_exporta_el_aviso_de_unidades_primero(tmp_path, monkeypatch):
    from openpyxl import Workbook, load_workbook

    from conector.conector_gsp.mcp.motor_autocad import _exportar_computo

    def exportar(resultado, _parametros, destino, _titulo):
        libro = Workbook()
        libro.active.title = "Resumen"
        libro.active.append(["Avisos"])
        for aviso in resultado["avisos"]:
            libro.active.append([aviso])
        libro.save(destino)

    computo = SimpleNamespace(AQUI=tmp_path, leer_dwg=lambda *_: ([], ["Sin metadatos."]),
                             calcular=lambda *_: {"avisos": ["Bases centradas."]}, excel=exportar)
    monkeypatch.setitem(sys.modules, "motor", SimpleNamespace(computo=computo))
    dibujo = tmp_path / "prueba.dwg"
    (tmp_path / "prueba_analisis.json").write_text(
        json.dumps({"aviso_unidades": "El dibujo declara mm y se interpretó en m."}), encoding="utf-8")
    (tmp_path / "estandar_estructura.json").write_text('{"computo":{}}', encoding="utf-8")

    archivo, = _exportar_computo(object(), dibujo, tmp_path, tmp_path, lambda _: None)

    with archivo.open("rb") as entrada:
        libro = load_workbook(entrada)
        assert list(libro["Resumen"].values) == [
            ("Avisos",), ("Unidades: El dibujo declara mm y se interpretó en m.",),
            ("Sin metadatos.",), ("Bases centradas.",),
        ]


@pytest.mark.parametrize("tamano", [16, 1024 * 1024])
def test_motor_codigo_y_cola_stderr(tmp_path, tamano):
    from conector.conector_gsp.mcp.motor_autocad import Motor

    salida = tmp_path / "sesion"
    salida.mkdir()
    fuente = f"import sys; sys.stderr.buffer.write(b'x'*{tamano}+b'final'); sys.exit(3)"
    motor = Motor(lambda _: [sys.executable, "-c", fuente], tmp_path, salida=salida, limite=5)
    avances = []
    resultado = asyncio.run(motor.ejecutar("analizar", avances.append, asyncio.Event()))
    assert "código 3" in resultado["error"] and avances == [resultado["error"]]
    assert (salida / "motor-stderr.log").read_bytes() == (b"x"*tamano + b"final")[-65536:]


def test_motor_no_inicia_y_no_sigue_enlaces(tmp_path, monkeypatch):
    from conector.conector_gsp.mcp.motor_autocad import Motor

    avances = []
    motor = Motor(lambda _: [str(tmp_path / "ausente")], tmp_path)
    resultado = asyncio.run(motor.ejecutar("analizar", avances.append, asyncio.Event()))
    assert "no pudo iniciarse" in resultado["error"] and avances == [resultado["error"]]
    ruta = tmp_path / "motor-stderr.log"
    monkeypatch.setattr(Path, "is_symlink", lambda self: self == ruta)
    motor = Motor(lambda _: [sys.executable, "-c", "import sys; sys.stderr.write('dato')"], tmp_path)
    asyncio.run(motor.ejecutar("analizar", avances.append, asyncio.Event()))
    assert not ruta.exists()
