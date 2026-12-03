"""Guarda solicitudes del app-server y responde por ID una sola vez."""
import asyncio
import json
import logging
import re
import shutil

PARCHE = "item/fileChange/requestApproval"
COMANDO = "item/commandExecution/requestApproval"
MCP = "mcpServer/elicitation/request"
_METODOS = {PARCHE, COMANDO, MCP}
_PREGUNTA_MCP = re.compile(r'Allow the ([a-zA-Z0-9_-]+) MCP server to run tool "([a-zA-Z0-9_-]+)"\?')


def _comando_visible(comando):
    if not isinstance(comando, str):
        return None
    for nombre in ("pwsh.exe", "powershell.exe"):
        ejecutable = shutil.which(nombre)
        if ejecutable:
            # El RPC de Windows presenta el ejecutable con comillas y barras escapadas.
            prefijo = json.dumps(ejecutable, ensure_ascii=False) + ' -NoProfile -Command "'
            if comando.startswith(prefijo) and comando.endswith('"'):
                script = comando[len(prefijo):-1]
                return script if '"' not in script else None
    return comando


class Aprobaciones:
    def __init__(self, sesion_id, politica, enviar_rpc, enviar_ws, confirmar, *, log=None, objetivo_mcp=None):
        self.sesion_id = sesion_id
        self.politica = politica
        self.enviar_rpc = enviar_rpc
        self.enviar_ws = enviar_ws
        self.confirmar = confirmar
        self.log = log or logging.getLogger(__name__)
        self.objetivo_mcp = objetivo_mcp
        self.cambios = {}
        self.pendientes = {}

    def observar(self, metodo, datos):
        item = datos.get("item") or {}
        if metodo == "item/started" and item.get("type") == "fileChange":
            self.cambios[datos.get("threadId"), datos.get("turnId"), item.get("id")] = item.get("changes")

    async def _evaluar(self, metodo, datos, previo=None):
        if metodo == PARCHE:
            cambios = self.cambios.get((datos.get("threadId"), datos.get("turnId"), datos.get("itemId")))
            return self.politica.parche(cambios, datos.get("grantRoot"))
        if metodo == COMANDO:
            if (datos.get("kind", "command") != "command" or datos.get("networkApprovalContext")
                    or datos.get("proposedNetworkPolicyAmendments")):
                return None
            decisiones = datos.get("availableDecisions")
            if decisiones is not None and (not isinstance(decisiones, list) or "accept" not in decisiones):
                return None
            # La respuesta acepta una única ejecución del comando, aun si el RPC propone una regla permanente.
            return self.politica.comando(_comando_visible(datos.get("command")), datos.get("cwd"))
        meta = datos.get("_meta") or {}
        m = _PREGUNTA_MCP.fullmatch(datos.get("message", "")) if isinstance(datos.get("message"), str) else None
        if (not m or m[1] != datos.get("serverName") or datos.get("mode") != "form"
                or datos.get("requestedSchema") != {"type": "object", "properties": {}}
                or meta.get("codex_approval_kind") != "mcp_tool_call"):
            return None
        revisada = self.politica.mcp(m[1], m[2], meta.get("tool_params"))
        if revisada and self.objetivo_mcp is not None:
            resumen, borrar = revisada
            destino = await self.objetivo_mcp(m[1], m[2], resumen, previo)
            return (resumen | {"objetivo": destino}, borrar) if destino else None
        return revisada

    async def _decision(self, id_, metodo, accion):
        if metodo == MCP:
            resultado = {"action": accion}
            if accion == "accept":
                resultado["content"] = {}
        else:
            resultado = {"decision": accion}
        await self.enviar_rpc({"id": id_, "result": resultado})
        self.log.info("Solicitud de app-server %s: %s.", metodo, accion)

    async def atender(self, mensaje, hilo, turno):
        id_, metodo = mensaje["id"], mensaje["method"]
        datos = mensaje.get("params") or {}
        if metodo not in _METODOS:
            await self.enviar_rpc({"id": id_, "error": {"code": -32601, "message": "Solicitud fuera de alcance"}})
            return
        id_valido = (type(id_) is int and -(2**63) <= id_ < 2**63) or (
            isinstance(id_, str) and 0 < len(id_) <= 256 and "\x00" not in id_
        )
        turno_pedido = datos.get("turnId")
        # El conector corre un solo turno por hilo. MCP puede omitir el identificador del turno.
        coincide = datos.get("threadId") == hilo and (turno_pedido == turno or metodo == MCP and turno_pedido is None)
        if not id_valido or not coincide:
            await self._decision(id_, metodo, "decline")
            return
        if id_ in self.pendientes:
            return
        revision = await self._evaluar(metodo, datos)
        if not revision:
            await self._decision(id_, metodo, "decline")
            return
        resumen, borrar = revision
        salida = {
            "v": 1, "tipo": "aprobacion_pedida", "sesion_id": self.sesion_id, "pedido_id": id_,
            "metodo": metodo, "thread_id": hilo, "turn_id": turno, "resumen": resumen,
        }
        if metodo == MCP:
            salida["clase_mcp"] = "mcp_tool_call"
        self.pendientes[id_] = (metodo, datos, resumen, borrar)
        await self.enviar_ws(salida)

    async def responder(self, respuesta):
        id_ = respuesta.get("pedido_id")
        if type(id_) not in (str, int):
            return
        pedido = self.pendientes.pop(id_, None)
        if pedido is None:
            return
        metodo, datos, resumen, borrar = pedido
        accion = "decline"
        if respuesta.get("decision") == "accept" and (resumen, borrar) == await self._evaluar(
            metodo, datos, resumen.get("objetivo"),
        ):
            objetivo = resumen.get("objetivo") or resumen.get("ruta")
            if not borrar or await asyncio.to_thread(self.confirmar, objetivo):
                accion = "accept"
        await self._decision(id_, metodo, accion)

    async def cancelar(self):
        pedidos, self.pendientes = self.pendientes, {}
        for id_, (metodo, _, _, _) in pedidos.items():
            await self._decision(id_, metodo, "decline")
