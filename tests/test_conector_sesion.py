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
            with pytest.raises(ErrorRPC):
                await rpc.pedir("fin", {})

    asyncio.run(prueba())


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
        if modo == "caida":
            sys.exit(2)
        mandar({"method": "thread/tokenUsage/updated", "params": {"threadId": "h", "turnId": "t", "tokenUsage": {
            "total": {"inputTokens": 12, "outputTokens": 8}}}})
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
])
def test_sesion_completa_por_websocket_con_app_server_falso(tmp_path, monkeypatch, modo, esperado):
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
            assert validar(await ws.recv()).tipo == "hola"
            await ws.send(json.dumps({"v": 1, "tipo": "sesion_iniciar", "sesion_id": 11,
                                      "proyecto": {"codigo": "PR-1", "nombre": "Prueba"},
                                      "disciplina": "general", "pedido": "Crear un archivo.", "archivo": None}))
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
            orq = Orquestador(local, credenciales, logging.getLogger("prueba"),
                              iniciar_app=ejecutar_app, sincronizar_kit=lambda *_: "1.0.0", subir=subir)
            canal = Canal(config, credenciales, dict, despachar=orq.despachar, al_desconectar=orq.desconectar)
            await asyncio.wait_for(canal.ejecutar(), 12)
        assert recibidos[-1].estado == esperado
        if modo == "completa":
            assert subidas == [("resultado.txt", "archivo de prueba")]
            assert (recibidos[-1].tokens_entrada, recibidos[-1].tokens_salida) == (12, 8)
            assert recibidos[-1].informe["pendientes"] == ["Salida no subida: ajeno.txt"]
        else:
            assert not subidas

    asyncio.run(prueba())
