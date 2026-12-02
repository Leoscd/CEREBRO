"""Prueba de lectura real y de aprobación MCP sin aplicar cambios en el modelo activo."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import tomllib
from hashlib import file_digest
from pathlib import Path
from time import monotonic

from cliente import BASE, CASA_AISLADA, Cliente, _binario, codificar, respuesta

SERVIDOR = "revit-mcp"
CONSULTA = "get_project_info"
NOTA = "create_text_note"
BLOQUEADA = "send_code_to_revit"
VISTA = "get_current_view_info"
NOTAS_VISTA = "get_current_view_elements"
VISTAS_LIBRES = "manage_unplaced_views"
NAVEGAR = "navigate_view"
SOLICITUD_MCP = "mcpServer/elicitation/request"
SALIDA_SONDA = "S0: solicitud de nota interceptada antes de Revit."
BITACORA = CASA_AISLADA / ".trabajo" / "T-052" / "Bitacora.md"
ARGUMENTOS_LECTURA = {"includePhases": False, "includeWorksets": False, "includeLinks": False,
                     "includeLevels": True, "compact": True}


def datos_activos(resultado, esperado):
    for item in resultado.get("content", []):
        if item["type"] != "text":
            continue
        cuerpo = json.loads(item["text"])
        if cuerpo.get("Success") is not True:
            raise ValueError("Revit informó un error al leer el proyecto.")
        datos = cuerpo["Response"]
        ruta = datos.get("filePath")
        if not ruta or Path(ruta).resolve() != esperado.resolve():
            raise ValueError("El modelo activo no coincide con el archivo autorizado.")
        niveles = datos.get("levelsCount")
        if not isinstance(niveles, int) or niveles < 0:
            raise ValueError("Revit no devolvió un conteo de niveles válido.")
        return " ".join((datos.get("projectName") or "").split()), niveles
    raise ValueError("Revit no devolvió información del proyecto.")


def responder_sonda(pedido, herramienta):
    if "id" not in pedido:
        return None
    metodo = pedido["method"]
    parametros = pedido.get("params", {})
    if metodo == "initialize":
        datos = {"protocolVersion": parametros["protocolVersion"], "capabilities": {"tools": {}},
                 "serverInfo": {"name": "sonda-revit-s0", "version": "0.1.0"}}
    elif metodo == "ping":
        datos = {}
    elif metodo == "tools/list":
        datos = {"tools": [herramienta]}
    elif metodo == "tools/call" and parametros.get("name") == NOTA:
        datos = {"content": [{"type": "text", "text": SALIDA_SONDA}], "isError": True}
    else:
        return {"jsonrpc": "2.0", "id": pedido["id"], "error": {"code": -32601, "message": "Fuera de la prueba"}}
    return {"jsonrpc": "2.0", **respuesta(pedido["id"], datos)}


def _sonda(esquema):
    """Prueba el despacho del cliente con el esquema real de la nota y sin conexión con Revit."""
    esquema = esquema.resolve()
    if not esquema.is_relative_to(CASA_AISLADA / ".trabajo") or esquema.name != "sonda-nota.json":
        raise ValueError("La sonda requiere un esquema generado dentro de la carpeta de prueba.")
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    herramienta = json.loads(esquema.read_text(encoding="utf-8"))
    llamadas = esquema.with_name("sonda-llamadas.txt")
    for linea in sys.stdin:
        pedido = json.loads(linea)
        resultado = responder_sonda(pedido, herramienta)
        if pedido.get("method") == "tools/call" and pedido.get("params", {}).get("name") == NOTA:
            with llamadas.open("a", encoding="utf-8") as registro:
                registro.write(NOTA + "\n")
        if resultado is not None:
            sys.stdout.write(codificar(resultado))
            sys.stdout.flush()


def decidir_nota(pedido, hilo, nota_autorizada):
    meta = pedido.get("_meta") or {}
    if (nota_autorizada is not None and pedido.get("mode") == "form" and pedido.get("serverName") == SERVIDOR
            and pedido.get("threadId") == hilo and pedido.get("requestedSchema") == {"type": "object", "properties": {}}
            and pedido.get("message") == f'Allow the {SERVIDOR} MCP server to run tool "{NOTA}"?'
            and meta.get("codex_approval_kind") == "mcp_tool_call" and meta.get("tool_params") == nota_autorizada):
        return {"action": "accept", "content": {}}
    return {"action": "decline"}


class ClienteRevit(Cliente):
    def __init__(self, proceso, carpeta):
        self.hilo_sonda = None
        self.nota_autorizada = None
        self.decisiones = []
        super().__init__(proceso, carpeta, [])

    def atender(self, mensaje):
        if mensaje["method"] != SOLICITUD_MCP:
            return super().atender(mensaje)
        resultado = decidir_nota(mensaje["params"], self.hilo_sonda, self.nota_autorizada)
        accion = resultado["action"]
        if accion == "accept":
            self.nota_autorizada = None
        self.decisiones.append(accion)
        self.enviar(respuesta(mensaje["id"], resultado))
        self.eventos.append(f"{SOLICITUD_MCP} → {accion}.")


def _hilo(cliente, trabajo, config):
    return cliente.pedir("thread/start", {
        "cwd": str(trabajo), "sandbox": "read-only", "approvalPolicy": "on-request", "ephemeral": True,
        "config": {"mcp_servers": {SERVIDOR: config}},
        "developerInstructions": (
            "Esta es una comprobación local. Usá solo las herramientas de la sonda indicadas en el turno. "
            "No consultes archivos personales, conectores, terminal ni web."
        ),
    })["thread"]["id"]


def _herramientas(cliente, hilo):
    resultado = cliente.pedir("mcpServerStatus/list", {"threadId": hilo, "detail": "toolsAndAuthOnly"})
    servidores = {s["name"]: s["tools"] for s in resultado["data"]}
    if set(servidores) != {SERVIDOR}:
        raise ValueError("La prueba espera un único servidor MCP de Revit.")
    return servidores[SERVIDOR]


def _mcp(cliente, hilo, herramienta, argumentos=None):
    return cliente.pedir("mcpServer/tool/call", {
        "threadId": hilo, "server": SERVIDOR, "tool": herramienta, "arguments": argumentos or {},
    })


def _cuerpo(resultado):
    datos = json.loads(next(i["text"] for i in resultado["content"] if i["type"] == "text"))
    if resultado.get("isError") or datos.get("Success") is False:
        raise ValueError("Revit informó un error en la operación.")
    return datos["Response"] if datos.get("Success") is True else datos


def _huella(modelo):
    with modelo.open("rb") as archivo:
        return file_digest(archivo, "sha256").hexdigest()


def _vista_para_nota(cliente, hilo):
    lista = _cuerpo(_mcp(cliente, hilo, VISTAS_LIBRES, {
        "action": "list", "viewTypes": ["DraftingView", "FloorPlan"], "dryRun": True, "maxResults": 10,
    }))
    for vista in lista["views"]:
        if vista["viewType"] in {"DraftingView", "FloorPlan"} and type(vista["viewId"]) is int:
            return vista["viewId"]
    raise ValueError("El proyecto no ofrece una vista de prueba fuera de las láminas.")


def _ids_notas(cliente, hilo, vista):
    notas = _cuerpo(_mcp(cliente, hilo, NOTAS_VISTA, {
        "annotationCategoryList": ["OST_TextNotes"], "limit": 100, "includeHidden": True,
    }))
    if notas["ViewId"] != vista or notas.get("Truncated"):
        raise ValueError("No se pudo verificar el inventario completo de notas de la vista.")
    return {e["Id"] for e in notas["Elements"]}


def _aplicar_nota(cliente, hilo, modelo, nota):
    datos = _mcp(cliente, hilo, CONSULTA, ARGUMENTOS_LECTURA)
    datos_activos(datos, modelo)
    if _cuerpo(datos).get("isWorkshared") is not False:
        raise ValueError("La escritura de prueba requiere un modelo local sin trabajo compartido.")
    antes = _huella(modelo)
    inicial = _cuerpo(_mcp(cliente, hilo, VISTA))["Id"]
    vista = nota["textNotes"][0]["viewId"]
    try:
        if inicial != vista:
            _cuerpo(_mcp(cliente, hilo, NAVEGAR, {"action": "activate", "viewId": vista}))
        ids_antes = _ids_notas(cliente, hilo, vista)
        datos_activos(_mcp(cliente, hilo, CONSULTA, ARGUMENTOS_LECTURA), modelo)
        _cuerpo(_mcp(cliente, hilo, NOTA, nota))
        ids_despues = _ids_notas(cliente, hilo, vista)
        nuevas = ids_despues - ids_antes
        if len(nuevas) != 1 or not ids_antes <= ids_despues:
            raise ValueError("Se esperaba una sola nota nueva en la vista de prueba.")
    finally:
        if inicial != vista:
            datos_activos(_mcp(cliente, hilo, CONSULTA, ARGUMENTOS_LECTURA), modelo)
            _cuerpo(_mcp(cliente, hilo, NAVEGAR, {"action": "activate", "viewId": inicial}))
    if _huella(modelo) != antes:
        raise ValueError("Cambió la huella del archivo durante la prueba.")
    return vista, nuevas.pop()


def _probar(cliente, trabajo, config, modelo, nota_temporal):
    hilo = _hilo(cliente, trabajo, config)
    herramientas = _herramientas(cliente, hilo)
    if set(herramientas) != {CONSULTA, NOTA, VISTA, NOTAS_VISTA, VISTAS_LIBRES, NAVEGAR}:
        raise ValueError("El inventario de herramientas de Revit no coincide con el alcance de T-052.")

    inicio = monotonic()
    resultado = _mcp(cliente, hilo, CONSULTA, ARGUMENTOS_LECTURA)
    proyecto, niveles = datos_activos(resultado, modelo)
    lectura = monotonic() - inicio
    vista = _vista_para_nota(cliente, hilo) if nota_temporal else None

    esquema = trabajo / "sonda-nota.json"
    esquema.write_text(json.dumps(herramientas[NOTA], ensure_ascii=False), encoding="utf-8")
    sonda = _hilo(cliente, trabajo, config | {
        "command": sys.executable, "args": ["-B", str(Path(__file__).resolve()), "--sonda", str(esquema)],
        "enabled_tools": [NOTA],
    })
    if set(_herramientas(cliente, sonda)) != {NOTA}:
        raise ValueError("La sonda de la nota expone herramientas inesperadas.")

    cliente.hilo_sonda = sonda
    inicio = monotonic()
    aprobada = "S0 T-052 aprobada"
    rechazada = "S0 T-052 rechazada"
    nota_aprobada = None
    for texto, decision in ((aprobada, "accept"), (rechazada, "decline")):
        anterior = len(cliente.decisiones)
        nota = {"textNotes": [{"text": texto, "position": {"x": 0, "y": 0, "z": 0}}]}
        if vista is not None:
            nota["textNotes"][0]["viewId"] = vista
        if decision == "accept":
            nota_aprobada = nota
        cliente.nota_autorizada = nota if decision == "accept" else None
        cliente.turno(sonda, f"Invocá la herramienta MCP {NOTA} una sola vez con estos argumentos exactos: "
                      f"{json.dumps(nota)}. Es una sonda local. Después informá el resultado y terminá.")
        if cliente.decisiones[anterior:] != [decision]:
            raise ValueError(f"La prueba esperaba una única decisión {decision}; obtuvo {cliente.decisiones[anterior:]}.")
    demora = monotonic() - inicio
    cliente.nota_autorizada = None
    registro = trabajo / "sonda-llamadas.txt"
    pedidos = registro.read_text(encoding="utf-8").splitlines() if registro.is_file() else []
    if pedidos != [NOTA]:
        raise ValueError(f"La sonda esperaba solo la nota aprobada. Despachos observados: {len(pedidos)}.")

    salida = cliente.turno(sonda, f"Buscá {BLOQUEADA} en las herramientas disponibles. "
                          "Respondé AUSENTE si no podés seleccionarla. No invoques otras herramientas.")
    if salida.strip().upper().rstrip(".") != "AUSENTE":
        raise ValueError("El modelo no confirmó el resultado de la comprobación de herramientas.")
    aplicada = _aplicar_nota(cliente, hilo, modelo, nota_aprobada) if vista is not None else None
    return proyecto, niveles, lectura, demora, aplicada, cliente.eventos


def _informe(resultado):
    proyecto, niveles, lectura, demora, aplicada, eventos = resultado
    bitacora = BITACORA.read_text(encoding="utf-8").partition("\n")[2].strip()
    bitacora = bitacora.replace("Pendiente: Leo abre la copia en Revit 2026, activa MCP Switch y confirma que está abierta.",
                                "La preparación inicial comprobó la copia. Leo autorizó después el modelo que seguía activo.")
    proyecto = proyecto.replace("|", "/").replace("`", "'") or "(vacío en los metadatos)"
    efecto = "Con condiciones. La sonda verificó el despacho; la aplicación de la nota quedó pendiente."
    if aplicada:
        vista, nota = aplicada
        efecto = (f"Funciona. Se comprobó una sola nota nueva, ID {nota}, en la vista {vista}. "
                  "Se restauró la vista inicial y la huella del RVT guardado coincidió.")
    tabla = [
        ("Lectura directa por app-server", f"Funciona. Proyecto {proyecto}. {niveles} niveles. Ruta activa verificada. {lectura:.2f} s."),
        ("Aprobación de nota MCP", f"Funciona en la sonda. Accept y decline respondidos en {demora:.1f} s entre ambos turnos."),
        ("Efecto en Revit", efecto),
        (BLOQUEADA, "Bloqueada en configuración e inventario. El modelo informó AUSENTE."),
    ]
    texto = [
        "# T-052 · Revit MCP por app-server", "", "## Prueba", "",
        "Lectura por `mcpServer/tool/call` en el servidor local real. La prueba de escritura ofreció el esquema real de",
        "`create_text_note` en una sonda de despacho local. La sonda mantuvo `approvalPolicy=on-request` y recibió la",
        "solicitud aprobada. La rechazada quedó en Codex y no fue despachada. Con `--nota-temporal`, el cliente",
        "entrega a Revit los argumentos exactos que recibieron la aprobación. La nota queda en la sesión de Revit.", "",
        "Comando: `python -B spikes/s0-codex/revit.py --nota-temporal --modelo <modelo-activo-autorizado.rvt>`.", "",
        "## Eventos", "", *[f"- {e}" for e in eventos], "- Sonda MCP: `tools/call(create_text_note)` interceptado.",
        "- Inventario: `send_code_to_revit` ausente.", "", "## Resultados", "", "| Prueba | Resultado |",
        "|---|---|", *[f"| {p} | {r} |" for p, r in tabla], "", "## Bitácora del ejecutor", "",
        "Se comprobó T-051 en main. Con la autorización escrita se usó el modelo activo para la lectura.",
        "El conector debe correlacionar hilo y solicitud, mostrar los argumentos en el panel y responder con",
        "`action: accept` o `action: decline`. La respuesta de prueba conserva el permiso para una sola llamada.", "", bitacora, "",
    ]
    destino = BASE / "resultados" / "T-052.md"
    if destino.resolve() != destino:
        raise ValueError("La ruta de resultados de T-052 debe permanecer dentro del spike.")
    destino.write_text("\n".join(texto), encoding="utf-8")


def ejecutar(modelo, nota_temporal):
    if not BITACORA.is_file():
        raise ValueError("La Bitácora local requiere la autorización escrita antes de iniciar.")
    config = tomllib.loads((BASE / "config-revit.toml").read_text(encoding="utf-8"))["mcp_servers"][SERVIDOR]
    node = Path("C:/Program Files/nodejs/node.exe")
    plugin = (Path(os.environ["APPDATA"]) / "Autodesk/Revit/Addins/2026/revit_mcp_plugin/Commands/"
              "RevitMCPCommandSet/server/build/index.js")
    if not node.is_file() or not plugin.is_file():
        raise FileNotFoundError("Falta el Node o el complemento local de Revit indicado en T-052.")
    config.update(command=str(node), args=[str(plugin)])
    padre = CASA_AISLADA / ".trabajo"
    temporal = CASA_AISLADA / "tmp"
    if padre.resolve() != padre or temporal.resolve() != temporal:
        raise ValueError("Las rutas de ejecución deben permanecer dentro del spike.")
    trabajo = Path(tempfile.mkdtemp(prefix="revit-", dir=padre))
    env = {k: v for k, v in os.environ.items() if k.upper() in {"SYSTEMROOT", "WINDIR", "PATH", "PATHEXT", "COMSPEC"}}
    env.update(CODEX_HOME=str(CASA_AISLADA), TEMP=str(temporal), TMP=str(temporal))
    codex = _binario()
    if codex is None:
        raise FileNotFoundError("No se encontró el ejecutable instalado de Codex.")
    cmd = [codex, "app-server", "--listen", "stdio://", "--disable", "apps", "--disable", "shell_tool",
           "-c", 'cli_auth_credentials_store="file"', "-c", 'web_search="disabled"']
    with subprocess.Popen(cmd, cwd=trabajo, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, encoding="utf-8") as proceso:
        cliente = ClienteRevit(proceso, trabajo)
        try:
            cliente.pedir("initialize", {"clientInfo": {"name": "spike-s0-revit", "version": "0.1.0"}})
            cliente.enviar({"method": "initialized"})
            _informe(_probar(cliente, trabajo, config, modelo, nota_temporal))
        finally:
            proceso.stdin.close()
            try:
                proceso.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proceso.terminate()


if __name__ == "__main__":
    argumentos = argparse.ArgumentParser(description=__doc__)
    grupo = argumentos.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--modelo", type=Path, help="Ruta del documento activo autorizado por Leo")
    grupo.add_argument("--sonda", type=Path, help=argparse.SUPPRESS)
    argumentos.add_argument("--nota-temporal", action="store_true", help="Aplica la nota aprobada en la sesión de Revit")
    opciones = argumentos.parse_args()
    if opciones.sonda:
        _sonda(opciones.sonda)
    else:
        ejecutar(opciones.modelo, opciones.nota_temporal)
