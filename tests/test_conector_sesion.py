import asyncio
import json
import logging
import sys
from pathlib import Path

import pytest
from websockets.asyncio.server import serve

from app.conector_protocolo import AprobacionPedida, validar

PARCHE = "item/fileChange/requestApproval"
COMANDO = "item/commandExecution/requestApproval"
MCP = "mcpServer/elicitation/request"


def _rpc(id_, metodo, **datos):
    return {"id": id_, "method": metodo, "params": {"threadId": "h", "turnId": "t", **datos}}


def _mcp(id_, herramienta, argumentos):
    return _rpc(
        id_, MCP, serverName="revit-mcp", mode="form",
        message=f'Allow the revit-mcp MCP server to run tool "{herramienta}"?',
        requestedSchema={"type": "object", "properties": {}},
        _meta={"codex_approval_kind": "mcp_tool_call", "tool_params": argumentos},
    )


def test_aprobaciones_formato_limites_y_borrado(tmp_path, monkeypatch):
    from conector.conector_gsp.aprobaciones import Aprobaciones
    from conector.conector_gsp.seguridad import Politica

    shell = r"C:\Program Files\PowerShell\7\pwsh.exe"
    monkeypatch.setattr("shutil.which", lambda nombre: shell if nombre == "pwsh.exe" else None)
    comando = "Get-Content -LiteralPath 'entrada.txt'"
    envuelto = f'{json.dumps(shell)} -NoProfile -Command "{comando}"'

    async def prueba():
        rpc, ws, confirmaciones = [], [], []

        async def enviar_rpc(m):
            rpc.append(m)

        async def enviar_ws(m):
            ws.append(m)

        def confirmar(objetivo):
            confirmaciones.append(objetivo)
            return False

        aprob = Aprobaciones(23, Politica(tmp_path, "revit"), enviar_rpc, enviar_ws, confirmar)
        aprob.observar("item/started", {"threadId": "h", "turnId": "t", "item": {
            "id": "parche", "type": "fileChange", "changes": [{"path": "resultado.txt", "kind": {"type": "add"}}],
        }})
        await aprob.atender(_rpc("001", PARCHE, itemId="parche"), "h", "t")
        await aprob.atender(_rpc(2, COMANDO, command=envuelto, cwd=str(tmp_path),
                                 availableDecisions=["accept", "decline"],
                                 proposedExecpolicyAmendment=[shell]), "h", "t")
        await aprob.atender(_mcp(3, "create_text_note", {"text": "Nota de prueba"}), "h", "t")
        assert not rpc
        mensajes = [validar(json.dumps(m)) for m in ws]
        assert all(isinstance(m, AprobacionPedida) for m in mensajes)
        assert [(m.pedido_id, m.metodo) for m in mensajes] == [("001", PARCHE), (2, COMANDO), (3, MCP)]
        assert mensajes[1].resumen.comando == comando
        for id_ in ("001", 2, 3):
            await aprob.responder({"pedido_id": id_, "decision": "accept"})
        assert rpc == [
            {"id": "001", "result": {"decision": "accept"}},
            {"id": 2, "result": {"decision": "accept"}},
            {"id": 3, "result": {"action": "accept", "content": {}}},
        ]
        await aprob.responder({"pedido_id": "001", "decision": "accept"})
        assert len(rpc) == 3
        otros = len(ws)
        await aprob.atender(_mcp(4, "send_code_to_revit", {}), "h", "t")
        await aprob.atender(_rpc(5, COMANDO, command="Get-Content a | Invoke-Expression", cwd=str(tmp_path)), "h", "t")
        assert len(ws) == otros
        assert [r["result"] for r in rpc[-2:]] == [{"action": "decline"}, {"decision": "decline"}]
        await aprob.atender(_mcp(6, "delete_elements", {"elementIds": [7]}), "h", "t")
        await aprob.responder({"pedido_id": 6, "decision": "accept"})
        assert ws[-1]["pedido_id"] == 6 and len(confirmaciones) == 1
        assert rpc[-1] == {"id": 6, "result": {"action": "decline"}}
        for id_, pedido in enumerate((envuelto.replace("Program Files", "Otro"), envuelto[:-1] + '; whoami"'), 7):
            await aprob.atender(_rpc(id_, COMANDO, command=pedido, cwd=str(tmp_path)), "h", "t")
            assert rpc[-1] == {"id": id_, "result": {"decision": "decline"}}

    asyncio.run(prueba())


def test_rutas_de_escritura_y_salidas_contenidas(tmp_path):
    from conector.conector_gsp.archivos import salidas
    from conector.conector_gsp.seguridad import Politica

    proyecto = tmp_path / "proyecto"
    proyecto.mkdir()
    entrada = proyecto / "entrega.txt"
    entrada.write_text("ok", encoding="utf-8")
    afuera = tmp_path / "otra.txt"
    afuera.write_text("fuera", encoding="utf-8")
    candidatas = [{"ruta": ruta} for ruta in ("entrega.txt", "../otra.txt", str(afuera), "no-existe")]
    politica = Politica(proyecto, "general")
    assert not politica.parche([{"path": "../otra.txt", "kind": {"type": "update"}}], None)
    assert politica.parche([{"path": "entrega.txt", "kind": {"type": "update"}}], None)
    if sys.platform != "win32":
        (proyecto / "enlace.txt").symlink_to(afuera)
        candidatas.append({"ruta": "enlace.txt"})
    validas, omitidas = salidas(proyecto, candidatas)
    assert validas == [("entrega.txt", entrada)]
    assert set(omitidas) == {fila["ruta"] for fila in candidatas[1:]}


@pytest.mark.parametrize("herramienta", ["get_available_family_types", "get_current_view_elements",
                                        "create_sheet", "duplicate_view", "place_viewport"])
def test_herramientas_de_laminas_solo_en_revit(tmp_path, herramienta):
    from conector.conector_gsp.seguridad import Politica, politica_hook

    evento = {"cwd": str(tmp_path), "tool_name": f"mcp__revit_mcp__{herramienta}", "tool_input": {}}
    for disciplina in ("revit", "autocad", "sketchup", "general"):
        politica = Politica(tmp_path, disciplina)
        assert bool(politica.mcp("revit-mcp", herramienta, {})) == (disciplina == "revit")
        assert politica_hook(evento, tmp_path, disciplina) == (disciplina == "revit")
        assert politica.mcp("motor-autocad", herramienta, {}) is None
    for prohibida in ("send_code_to_revit", "find_replace"):
        assert not politica_hook(evento | {"tool_name": f"mcp__revit_mcp__{prohibida}"}, tmp_path, "revit")


@pytest.mark.parametrize("herramienta", ["create_sheet", "duplicate_view", "place_viewport"])
def test_laminas_requieren_dos_verificaciones_y_aprobacion(tmp_path, herramienta):
    from conector.conector_gsp.aprobaciones import Aprobaciones
    from conector.conector_gsp.documento_activo import DocumentoActivo
    from conector.conector_gsp.seguridad import Politica

    raiz = tmp_path / "piloto"
    raiz.mkdir()
    copia = raiz / "copia.rvt"
    copia.touch()
    activo = None
    llamadas, rpc, panel = [], [], []

    async def leer(metodo, parametros):
        llamadas.append((metodo, parametros["tool"]))
        return {"content": [{"type": "text", "text": json.dumps({
            "Success": True, "Response": {"filePath": str(activo)},
        })}]}

    async def enviar_rpc(mensaje):
        rpc.append(mensaje)

    async def enviar_web(mensaje):
        panel.append(mensaje)

    async def probar():
        nonlocal activo
        control = DocumentoActivo(leer, "h", raiz, copia.name)
        aprobaciones = Aprobaciones(1, Politica(raiz, "revit"), enviar_rpc, enviar_web,
                                    lambda _: False, objetivo_mcp=control.objetivo)
        await aprobaciones.atender(_mcp(1, herramienta, {}), "h", "t")
        assert not panel and rpc.pop()["result"] == {"action": "decline"}

        activo = copia
        await aprobaciones.atender(_mcp(2, herramienta, {}), "h", "t")
        assert not rpc
        assert panel[-1]["resumen"]["objetivo"] == str(copia.resolve())
        activo = None
        await aprobaciones.responder({"pedido_id": 2, "decision": "accept"})
        assert rpc.pop()["result"] == {"action": "decline"}

        activo = copia
        await aprobaciones.atender(_mcp(3, herramienta, {}), "h", "t")
        assert not rpc
        await aprobaciones.responder({"pedido_id": 3, "decision": "accept"})
        assert rpc.pop()["result"] == {"action": "accept", "content": {}}
        assert llamadas == [("mcpServer/tool/call", "get_project_info")] * 5

    asyncio.run(probar())


def test_control_local_acepta_solo_la_creacion_de_texto_simple(tmp_path):
    from conector.conector_gsp.seguridad import Politica, politica_hook

    comando = "Set-Content -NoNewline -LiteralPath 'prueba.txt' -Value 'GSP de prueba'"
    evento = {"cwd": str(tmp_path), "tool_name": "Bash", "tool_input": {"command": comando}}
    assert politica_hook(evento, tmp_path, "general")
    p = Politica(tmp_path, "general")
    assert p.comando(comando, str(tmp_path))
    assert not p.comando(comando.replace("prueba.txt", "../afuera.txt"), str(tmp_path))
    assert not p.comando(comando.replace("prueba.txt", "prueba.ps1"), str(tmp_path))
    assert not p.comando(comando.replace("prueba.txt", "dato.rvt:prueba.txt"), str(tmp_path))
    assert not p.comando(comando.replace("prueba.txt", "CON.txt"), str(tmp_path))
    assert not p.comando(comando + "; Write-Output ajeno", str(tmp_path))
    (tmp_path / "prueba.txt").write_text("existente", encoding="utf-8")
    assert not politica_hook(evento, tmp_path, "general")


def test_app_server_falso_responde_y_notifica_salida(tmp_path):
    from conector.conector_gsp.codex_app_server import AppServer, ErrorRPC

    falso = tmp_path / "falso.py"
    falso.write_text("""import json, sys
for linea in sys.stdin:
    p = json.loads(linea)
    if p["method"] == "fin":
        sys.exit(1)
    print(json.dumps({"id": p["id"], "result": {"ok": True}}), flush=True)
    print(json.dumps({"method": "evento", "params": {"id": p["id"]}}), flush=True)
""", encoding="utf-8")

    async def prueba():
        async with await AppServer.iniciar([sys.executable, "-B", str(falso)], tmp_path, None) as rpc:
            assert await rpc.pedir("probar", {}) == {"ok": True}
            assert (await rpc.siguiente())["method"] == "evento"
            with pytest.raises(ErrorRPC, match="código 1"):
                await rpc.pedir("fin", {})

    asyncio.run(prueba())


def test_canal_sincroniza_el_kit_antes_de_anunciar_capacidades():
    from conector.conector_gsp.canal import Canal
    from conector.conector_gsp.config import Config
    from tests.test_conector_pc import CredencialesFalsas

    token = "a" * 43
    sincronizaciones, versiones = [], []

    async def al_conectar(credencial):
        sincronizaciones.append(credencial)
        versiones.append("1.2.1")

    async def probar():
        saludos = []

        async def gestor(ws):
            saludos.append(validar(await ws.recv()).capacidades)
            canal.pausar(True)
            saludos.append(validar(await ws.recv()).capacidades)
            await ws.close(code=4409)

        async with serve(gestor, "127.0.0.1", 0) as falso:
            url = f"http://127.0.0.1:{falso.sockets[0].getsockname()[1]}"
            canal = Canal(Config(url, "PC piloto"), CredencialesFalsas(token),
                          lambda: {"version_kit": versiones[-1] if versiones else ""}, al_conectar=al_conectar)
            await asyncio.wait_for(canal.ejecutar(), 3)
        assert sincronizaciones == [token]
        assert [s.version_kit for s in saludos] == ["1.2.1", "1.2.1"]
        assert [s.pausado for s in saludos] == [False, True]

    asyncio.run(probar())


_APP_FALSO = r'''
import json
import os
import sys
from pathlib import Path

modo = sys.argv[1]

def mandar(m):
    print(json.dumps(m), flush=True)

for linea in sys.stdin:
    p = json.loads(linea)
    metodo = p.get("method")
    if metodo == "initialized":
        continue
    if not metodo:
        if p.get("id") != "rpc-9":
            continue
        if p["result"] != {"decision": "accept"}:
            sys.exit(7)
        Path("resultado.txt").write_text("archivo de prueba", encoding="utf-8")
        informe = {"resumen": "Produjo un archivo", "pasos": ["Prueba"], "archivos_salida": [
            {"ruta": "resultado.txt", "tipo": "txt", "descripcion": "Resultado"},
            {"ruta": "../ajeno.txt", "tipo": "txt", "descripcion": "Fuera del proyecto"},
        ], "verificaciones": [], "pendientes": [], "lecciones_propuestas": []}
        mandar({"method": "item/completed", "params": {"threadId": "h", "turnId": "t",
                 "item": {"type": "agentMessage", "text": json.dumps(informe)}}})
        mandar({"method": "turn/completed", "params": {"threadId": "h", "turn": {"id": "t", "status": "completed"}}})
        continue
    respuestas = {
        "initialize": {}, "account/read": {"account": {"type": "chatgpt"}},
        "hooks/list": {"data": [{"hooks": [{"eventName": "preToolUse", "enabled": True, "trustStatus": "trusted",
                                            "sourcePath": str(Path(os.environ["CODEX_HOME"]) / "hooks.json")}]}]},
        "thread/start": {"thread": {"id": "h"}}, "turn/start": {"turn": {"id": "t"}}, "turn/interrupt": {},
    }
    mandar({"id": p["id"], "result": respuestas[metodo]})
    if metodo == "turn/start":
        if modo in ("corte", "desconocido", "reintento", "motor"):
            carpeta = Path(".gsp-sesiones/11")
            fase = "Analizando entidades"
            if modo == "motor":
                fase += "\nEl motor de AutoCAD terminó con código 3."
            (carpeta / ".avance-autocad").write_text(fase + "\n", encoding="utf-8")
            if modo == "motor":
                (carpeta / "motor-stderr.log").write_text("privado")
                informe = {"resumen": "Listo", "pasos": ["Prueba"], "archivos_salida": [
                    {"ruta": ".gsp-sesiones/11/motor-stderr.log", "tipo": "txt", "descripcion": "Local"}],
                    "verificaciones": [], "pendientes": [], "lecciones_propuestas": []}
                mandar({"method": "item/completed", "params": {"threadId": "h", "turnId": "t",
                         "item": {"type": "agentMessage", "text": json.dumps(informe)}}})
                fin = {"id": "t", "status": "completed"}
            else:
                error = {"message": "corte local Bearer tokPrivado sk-clavePrivada eyJabc.eyJdef.firmaPrivada "
                                    "https://ejemplo.test/a?token=urlPrivada\n" + "x"*600 + "finPrivado",
                         "codexErrorInfo": {"responseStreamDisconnected": {"httpStatusCode": 503}},
                         "additionalDetails": "datoPrivado"}
                mandar({"method": "error", "params": {"threadId": "h", "turnId": "t", "willRetry": True, "error": error}})
                mandar({"method": "error", "params": {"threadId": "h", "turnId": "otro", "willRetry": False,
                                                        "error": {"codexErrorInfo": "unauthorized"}}})
                if modo == "desconocido":
                    error["codexErrorInfo"] = "codigoPrivado"
                fin = {"id": "t", "status": "failed", "error": None if modo == "reintento" else error}
            mandar({"method": "turn/completed", "params": {"threadId": "h", "turn": fin}})
            continue
        if modo == "caida":
            sys.exit(2)
        for entrada, salida in [(12, 8), (13, 9), (14, 10), (15, 11)]:
            mandar({"method": "thread/tokenUsage/updated", "params": {"threadId": "h", "turnId": "t", "tokenUsage": {
                "total": {"inputTokens": entrada, "outputTokens": salida}}}})
        mandar({"method": "item/started", "params": {"threadId": "h", "turnId": "t", "item": {
            "id": "x", "type": "fileChange", "changes": [{"path": "resultado.txt", "kind": {"type": "add"}}],
        }}})
        if modo == "completa":
            mandar({"id": "rpc-9", "method": "item/fileChange/requestApproval", "params": {
                "threadId": "h", "turnId": "t", "itemId": "x",
            }})
'''


@pytest.mark.parametrize(("modo", "esperado"), [
    ("completa", "terminada"), ("interrupcion", "interrumpida"), ("caida", "fallida"),
    ("corte", "fallida"), ("reintento", "fallida"), ("desconocido", "fallida"), ("motor", "terminada"),
])
def test_sesion_completa_por_websocket_con_app_server_falso(tmp_path, monkeypatch, modo, esperado, caplog):
    from conector.conector_gsp.canal import Canal
    from conector.conector_gsp.codex_app_server import AppServer
    from conector.conector_gsp.config import Config, ConfigLocal
    from conector.conector_gsp.sesion import Orquestador
    from tests.test_conector_pc import CredencialesFalsas

    fake = tmp_path / "app_server_falso.py"
    fake.write_text(_APP_FALSO, encoding="utf-8")
    local = ConfigLocal(tmp_path / "local")
    kit = local.ruta / "kit"
    (kit / "skills" / "prueba").mkdir(parents=True)
    (kit / "skills" / "prueba" / "SKILL.md").write_text("Probá la sesión.", encoding="utf-8")
    (kit / "AGENTS.md").write_text("Trabajá sobre la copia.", encoding="utf-8")
    raiz = tmp_path / "proyecto"
    raiz.mkdir()
    (tmp_path / "ajeno.txt").write_text("privado", encoding="utf-8")
    monkeypatch.setattr("conector.conector_gsp.sesion.binario_codex", lambda: sys.executable)
    caplog.set_level(logging.INFO, logger="prueba")
    cad = modo in ("corte", "reintento", "desconocido", "motor")
    if cad:
        (raiz / "prueba.dwg").touch()
        (kit / "disciplinas/autocad").mkdir(parents=True)
        (kit / "disciplinas/autocad/AGENTS.md").write_text("Prueba")
    subidas = []
    recibidos = []

    async def ejecutar_app(comando, cwd, entorno):
        assert cwd == raiz
        assert Path(entorno["CODEX_HOME"]) == local.ruta / "codex-home"
        return await AppServer.iniciar([sys.executable, "-B", str(fake), modo], cwd, entorno)

    def subir(servidor, token, id_, ruta, archivo, archivo_id):
        subidas.append((ruta, archivo.read_text(encoding="utf-8")))

    async def prueba():
        async def gestor(ws):
            hola = validar(await ws.recv())
            assert hola.tipo == "hola" and hola.sesiones_activas == []
            await ws.send(json.dumps({"v": 1, "tipo": "sesion_iniciar", "sesion_id": 11,
                                      "proyecto": {"codigo": "PR-1", "nombre": "Prueba"},
                                      "disciplina": "autocad" if cad else "general", "pedido": "Crear un archivo.", "archivo": None}))
            while True:
                recibido = validar(await ws.recv())
                recibidos.append(recibido)
                if recibido.tipo == "aprobacion_pedida":
                    await ws.send(json.dumps({"v": 1, "tipo": "aprobacion_respuesta", "sesion_id": 11,
                                              "pedido_id": recibido.pedido_id, "decision": "accept"}))
                elif recibido.tipo == "evento" and modo == "interrupcion":
                    await ws.send(json.dumps({"v": 1, "tipo": "sesion_interrumpir", "sesion_id": 11}))
                elif recibido.tipo == "sesion_fin":
                    await ws.close(code=4409)
                    return

        async with serve(gestor, "127.0.0.1", 0) as falso:
            url = f"http://127.0.0.1:{falso.sockets[0].getsockname()[1]}"
            config = Config(url, "PC de prueba", {"PR-1": str(raiz)})
            local.guardar(config)
            credenciales = CredencialesFalsas("a" * 43)
            instantes = iter((0, 9, 10, 11))
            orq = Orquestador(local, credenciales, logging.getLogger("prueba"),
                              iniciar_app=ejecutar_app, sincronizar_kit=lambda *_: "1.0.0", subir=subir,
                              reloj=lambda: next(instantes))
            canal = Canal(config, credenciales, dict, despachar=orq.despachar,
                          al_conectar=orq.al_conectar, al_desconectar=orq.desconectar)
            await asyncio.wait_for(canal.ejecutar(), 12)
        assert recibidos[-1].estado == esperado
        error = recibidos[-1].error
        if esperado != "fallida":
            assert error is None
        else:
            assert "Duró " in error and " min " in error and error.endswith(" s")
            assert len(error) <= 2000
        if modo == "caida":
            assert "app-server" in error and "código 2" in error
            assert "tipo=app-server" in caplog.text
        if cad:
            tipo = "motor" if modo == "motor" else "codex"
            lineas = [r.message for r in caplog.records if f"tipo={tipo}" in r.message]
            assert len(lineas) == 1 and "Analizando entidades" in lineas[0]
            if modo == "reintento":
                assert "willRetry=True" in lineas[0]
            if modo == "motor":
                avances = [r.datos["texto"] for r in recibidos if getattr(r, "clase", "") == "item/mcpToolCall/progress"]
                assert "código 3" in avances[-1]
                assert "codigo=3" in lineas[0]
            else:
                assert "Última etapa: Analizando entidades" in error
                if modo == "desconocido":
                    assert "Codex cerró el turno sin informar el motivo." in error
                else:
                    assert "conexión" in error and "HTTP 503" in error
                assert "corte local" in lineas[0] and "corte local" not in str(recibidos)
                for secreto in ("Bearer", "tokPrivado", "sk-clavePrivada", "eyJabc", "firmaPrivada",
                                "?token=", "urlPrivada", "datoPrivado", "codigoPrivado", "finPrivado"):
                    assert secreto not in caplog.text + str(recibidos)
        if modo == "completa":
            assert subidas == [("resultado.txt", "archivo de prueba")]
            consumos = [(r.tokens_entrada, r.tokens_salida) for r in recibidos[:-1] if r.tipo == "consumo"]
            assert consumos == [(12, 8), (14, 10)]
            assert (recibidos[-1].tokens_entrada, recibidos[-1].tokens_salida) == (15, 11)
            assert recibidos[-1].informe["pendientes"] == ["Salida no subida: ajeno.txt"]
        else:
            assert not subidas

    asyncio.run(prueba())


def test_limpieza_de_cabeceras_y_parametros():
    from conector.conector_gsp.fallos import limpiar

    linea = limpiar("vínculo https://ejemplo.test/?clave=privada&x=otro\nAuthorization: Bearer secreto")
    assert "vínculo" in linea and "\n" not in linea
    assert all(dato not in linea for dato in ("privada", "otro", "Bearer", "secreto"))
    assert len(limpiar("x" * 5000)) <= 500


def test_motivos_no_conocidos_y_duracion(monkeypatch, caplog):
    from conector.conector_gsp import fallos

    monkeypatch.setattr(fallos, "monotonic", lambda: 425.2)
    for info in (None, {}, [], {"otro": {"httpStatusCode": "privado"}}):
        fallo = fallos.codex({"codexErrorInfo": info})
        assert fallo.motivo == "Codex cerró el turno sin informar el motivo."
    assert "contexto" in fallos.codex({"codexErrorInfo": "contextWindowExceeded"}).motivo
    with caplog.at_level(logging.INFO):
        texto = fallos.Fallo("tope", "x" * 3000, 420).registrar(logging.getLogger("prueba"), 12, "Análisis", 5)
    assert len(texto) == 2000 and texto.endswith("Última etapa: Análisis. Duró 7 min 0 s")
    assert "sesion=12 tipo=tope etapa=Análisis duracion=7 min 0 s codigo=420" in caplog.text
