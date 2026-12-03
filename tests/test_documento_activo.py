import asyncio
import json

from conector.conector_gsp.aprobaciones import Aprobaciones


def test_aprobacion_revit_valida_el_modelo_dos_veces(tmp_path):
    from conector.conector_gsp.documento_activo import DocumentoActivo
    from conector.conector_gsp.seguridad import Politica

    vinculada = tmp_path / "copia"
    vinculada.mkdir()
    copia = vinculada / "autorizado.rvt"
    original = tmp_path / copia.name
    copia.touch()
    original.touch()
    calls, rpc, ws, avisos = [], [], [], []
    activo = original

    async def leer(metodo, params):
        calls.append((metodo, params))
        return {"content": [{"type": "text", "text": json.dumps({
            "Success": True, "Response": {"filePath": str(activo)},
        })}]}

    async def enviar_rpc(mensaje):
        rpc.append(mensaje)

    async def enviar_web(mensaje):
        ws.append(mensaje)

    def confirmar(ruta):
        avisos.append(ruta)
        return False

    async def prueba():
        nonlocal activo
        control = DocumentoActivo(leer, "h", vinculada, copia.name, confirmar=confirmar)
        aprobaciones = Aprobaciones(1, Politica(vinculada, "revit"), enviar_rpc, enviar_web,
                                    lambda _: True, objetivo_mcp=control.objetivo)
        peticion = {"id": 34, "method": "mcpServer/elicitation/request", "params": {
            "threadId": "h", "turnId": None, "serverName": "revit-mcp", "mode": "form",
            "message": 'Allow the revit-mcp MCP server to run tool "create_text_note"?',
            "requestedSchema": {"type": "object", "properties": {}},
            "_meta": {"codex_approval_kind": "mcp_tool_call", "tool_params": {"text": "Prueba"}},
        }}
        await aprobaciones.atender(peticion, "h", "t")
        assert avisos == [str(original)] and not ws
        assert rpc[-1] == {"id": 34, "result": {"action": "decline"}}

        activo = copia
        await aprobaciones.atender(peticion | {"id": 35}, "h", "t")
        assert ws[-1]["pedido_id"] == 35
        assert ws[-1]["resumen"]["objetivo"] == str(copia)
        activo = original
        await aprobaciones.responder({"pedido_id": 35, "decision": "accept"})
        assert rpc[-1] == {"id": 35, "result": {"action": "decline"}}
        assert avisos == [str(original)]

        activo = copia
        await aprobaciones.atender(peticion | {"id": 36}, "h", "t")
        await aprobaciones.responder({"pedido_id": 36, "decision": "accept"})
        assert rpc[-1] == {"id": 36, "result": {"action": "accept", "content": {}}}
        otro_turno = peticion["params"] | {"turnId": "t-distinto"}
        await aprobaciones.atender({"id": 37, "method": peticion["method"], "params": otro_turno}, "h", "t")
        assert rpc[-1] == {"id": 37, "result": {"action": "decline"}}
        assert len(calls) == 5
        assert all(m == "mcpServer/tool/call" and p["tool"] == "get_project_info" for m, p in calls)

    asyncio.run(prueba())
