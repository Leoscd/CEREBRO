"""Ordena los turnos del conector y comunica su resultado al gestor."""
import asyncio
import json
import math
import os
import shutil
import sys
import tomllib
from dataclasses import dataclass, field
from hashlib import file_digest, sha256
from pathlib import Path
from time import monotonic
from urllib.request import Request, build_opener

from websockets.exceptions import ConnectionClosed

from . import archivos, fallos
from .aprobaciones import Aprobaciones
from .carpetas import dentro, trabajo
from .codex_app_server import AppServer, ErrorAppServer, ErrorRPC, binario_codex, entorno_aislado
from .documento_activo import DocumentoActivo, _ARGUMENTOS, _ruta_activa
from .kit_sync import ErrorKit, sincronizar
from .mcp import motor_autocad
from .seguridad import AUTOCAD_LECTURA, REVIT_EDICION, REVIT_EXPORTACION, REVIT_LECTURA, Politica, confirmar_borrado, instalar_hook
from .vinculacion import _SinRedireccion

_ESQUEMA = Path(__file__).resolve().parents[2] / "app" / "sesiones" / "esquema_informe.json"
_DISCIPLINAS = {"general", "revit", "autocad", "sketchup"}
_CONFIG = (
    'sandbox_mode = "workspace-write"\n'
    'approval_policy = "on-request"\n'
    'approvals_reviewer = "user"\n'
    'web_search = "disabled"\n'
    'cli_auth_credentials_store = "file"\n'
    'allow_login_shell = false\n'
)


def conforme(valor, esquema):
    """Comprueba los tipos y restricciones usados por el esquema del informe."""
    tipo = esquema["type"]
    if tipo == "string":
        return isinstance(valor, str) and "\x00" not in valor
    if tipo == "array":
        return isinstance(valor, list) and all(conforme(v, esquema["items"]) for v in valor)
    if tipo == "object":
        props = esquema["properties"]
        return (isinstance(valor, dict) and set(esquema["required"]) <= valor.keys()
                and (esquema.get("additionalProperties", True) or valor.keys() <= props.keys())
                and all(conforme(valor[k], props[k]) for k in valor.keys() & props.keys()))
    return False


def _dibujo_autocad(raiz, nombre):
    candidatos = [raiz / nombre] if nombre else [r for r in raiz.iterdir() if r.suffix.casefold() == ".dwg"]
    if len(candidatos) != 1 or (nombre and Path(nombre).name != nombre):
        raise ErrorRPC("Elegí el archivo de la sesión o vinculá una carpeta con una sola copia DWG.")
    try:
        dibujo = dentro(raiz, candidatos[0], existe=True)
    except (OSError, RuntimeError, ValueError):
        raise ErrorRPC("La copia DWG elegida no está en la carpeta vinculada.") from None
    if not dibujo.is_file() or dibujo.suffix.casefold() != ".dwg":
        raise ErrorRPC("La copia elegida tiene que ser un archivo DWG.")
    return dibujo


def _config_sesion(carpeta, disciplina, raiz, nombre, *, exportacion=False):
    config = _CONFIG + '\n[sandbox_workspace_write]\nnetwork_access = false\n'
    if os.name == "nt":
        config += '\n[windows]\nsandbox = "unelevated"\n'
    if disciplina == "revit":
        index = os.environ.get("GSP_REVIT_MCP_INDEX")
        node = shutil.which("node")
        config += '\n[mcp_servers.revit-mcp]\ndisabled_tools = ["send_code_to_revit"]\n'
        if node and index and Path(index).is_file():
            herramientas = REVIT_EXPORTACION if exportacion else REVIT_LECTURA | REVIT_EDICION
            config += (f"command = {json.dumps(node)}\nargs = {json.dumps([str(Path(index).resolve())])}\n"
                       f"enabled_tools = {json.dumps(sorted(herramientas))}\n"
                       'default_tools_approval_mode = "prompt"\n')
            for herramienta in sorted(herramientas & REVIT_LECTURA):
                config += f'\n[mcp_servers.revit-mcp.tools.{herramienta}]\napproval_mode = "approve"\n'
        else:
            config += "enabled = false\n"
    elif disciplina == "autocad":
        dibujo = _dibujo_autocad(raiz, nombre)
        motor = Path(os.environ.get("GSP_AUTOCAD_MOTOR", str(motor_autocad.MOTOR)))
        try:
            tope = float(os.environ.get("GSP_AUTOCAD_TOPE", motor_autocad.TOPE_SEGUNDOS))
        except ValueError:
            raise ErrorRPC("El tiempo máximo de AutoCAD tiene que ser un número positivo.") from None
        if not math.isfinite(tope) or tope <= 0:
            raise ErrorRPC("El tiempo máximo de AutoCAD tiene que ser un número positivo.")
        programa = str(Path(motor_autocad.__file__).resolve())
        argumentos = ["-B", programa, "servir", str(dibujo), str(carpeta), "--motor", str(motor), "--tope", str(tope)]
        config += (f'\n[mcp_servers.motor-autocad]\ncommand = {json.dumps(sys.executable)}\n'
                   f"args = {json.dumps(argumentos)}\nenabled_tools = {json.dumps(sorted(AUTOCAD_LECTURA))}\n"
                   f"tool_timeout_sec = {tope + 10}\n")
    (carpeta / "config.toml").write_text(config, encoding="utf-8")
    return tomllib.loads(config)


def _preparar(local, raiz, sesion_id, disciplina, nombre, *, exportacion=False):
    carpeta = trabajo(raiz, sesion_id)
    kit = local.ruta / "kit"
    shutil.copyfile(kit / "AGENTS.md", carpeta / "AGENTS.md")
    if disciplina != "general":
        shutil.copyfile(kit / "disciplinas" / disciplina / "AGENTS.md", carpeta / "AGENTS-disciplina.md")
    shutil.copytree(kit / "skills", carpeta / ".agents" / "skills")
    return carpeta, _config_sesion(carpeta, disciplina, raiz, nombre, exportacion=exportacion)


def _descargar_rvt(servidor, token, sesion_id, carpeta, esperado):
    solicitud = Request(f"{servidor}/conector/sesiones/{sesion_id}/modelo.rvt", headers={
        "Authorization": f"Bearer {token}", "Accept": "application/octet-stream",
    })
    temporal = carpeta / "modelo-origen.tmp"
    copia = carpeta / "modelo-origen.rvt"
    firma = sha256()
    try:
        with build_opener(_SinRedireccion()).open(solicitud, timeout=60) as respuesta, temporal.open("xb") as salida:
            if respuesta.headers.get("X-Contenido-SHA256") != esperado:
                raise ErrorRPC("La descarga no corresponde a la versión RVT solicitada.")
            while bloque := respuesta.read(1024 * 1024):
                firma.update(bloque)
                salida.write(bloque)
        if firma.hexdigest() != esperado:
            raise ErrorRPC("La copia RVT descargada tiene una huella distinta.")
        temporal.rename(copia)
    finally:
        temporal.unlink(missing_ok=True)
    return copia


async def _copia_revit_activa(pedir, hilo, copia):
    try:
        respuesta = await pedir("mcpServer/tool/call", {
            "threadId": hilo, "server": "revit-mcp", "tool": "get_project_info", "arguments": _ARGUMENTOS,
        })
        return _ruta_activa(respuesta) == copia
    except (AttributeError, ErrorRPC, KeyError, OSError, RuntimeError, TypeError, ValueError):
        return False


def _archivos_exportados(directorio, formato):
    if directorio.resolve(strict=True) != directorio:
        raise ErrorRPC("La carpeta de exportación fue redirigida.")
    return sorted(ruta for ruta in directorio.iterdir()
                  if ruta.suffix.casefold() == "." + formato and not ruta.is_symlink() and ruta.is_file())


def _estado_laminas(directorio):
    estado = {}
    for ruta in _archivos_exportados(directorio, "pdf"):
        try:
            with ruta.open("rb") as archivo:
                datos = os.fstat(archivo.fileno())
                archivo.seek(max(0, datos.st_size - 1024))
                completo = archivo.read().rstrip().endswith(b"%%EOF")
            estado[ruta] = (datos.st_size, datos.st_mtime_ns, completo)
        except OSError:
            estado[ruta] = (0, 0, False)
    return estado


async def _esperar_laminas(directorio, interrupcion, reloj):
    # Algunas versiones del MCP responden mientras Revit todavía escribe las láminas.
    anterior = None
    ultimo_cambio = reloj()
    limite = ultimo_cambio + 300
    while not interrupcion.is_set():
        actual = await asyncio.to_thread(_estado_laminas, directorio)
        ahora = reloj()
        if actual != anterior:
            anterior, ultimo_cambio = actual, ahora
        if ahora - ultimo_cambio >= 60 and all(completo for _, _, completo in actual.values()):
            return
        if ahora >= limite:
            raise ErrorRPC("Las láminas PDF de Revit no terminaron de escribirse dentro del plazo.")
        await asyncio.sleep(2)
    raise ErrorRPC("Se interrumpió la espera de las láminas PDF.")


def _salidas_rvt(carpeta, exportacion, copia, esperado):
    with copia.open("rb") as archivo:
        if file_digest(archivo, "sha256").hexdigest() != esperado:
            raise ErrorRPC("La copia RVT cambió durante la exportación.")
    salidas = []
    for formato in ("ifc", "pdf"):
        generados = _archivos_exportados(exportacion / formato, formato)
        if formato == "ifc" and len(generados) != 1:
            raise ErrorRPC("La exportación tiene que generar un archivo IFC.")
        salidas.extend({"ruta": ruta.relative_to(carpeta).as_posix(), "tipo": formato, "descripcion": ruta.stem}
                       for ruta in generados)
    return salidas


def _evento(id_, hilo, turno, clase, datos):
    salida = json.dumps(datos, ensure_ascii=False)
    if len(salida.encode()) > 12 * 1024:
        datos = {"texto": salida[:1800], "recortado": True}
    return {"v": 1, "tipo": "evento", "sesion_id": id_, "thread_id": hilo, "turn_id": turno,
            "clase": clase, "datos": datos}


def _tokens(datos):
    total = (datos.get("tokenUsage") or {}).get("total") or {}
    valores = (total.get("inputTokens", 0), total.get("outputTokens", 0))
    return tuple(v if type(v) is int and 0 <= v < 2**63 else 0 for v in valores)


@dataclass
class _Sesion:
    inicio: float = field(default_factory=monotonic)
    etapa: str = ""
    fallo: fallos.Fallo | None = None
    interrupcion: asyncio.Event = field(default_factory=asyncio.Event)
    aprobaciones: Aprobaciones | None = None
    tarea: asyncio.Task | None = None
    respuestas: set = field(default_factory=set)
    uso: tuple[int, int] = (0, 0)


class Orquestador:
    def __init__(self, local, credenciales, log, *, iniciar_app=None, sincronizar_kit=sincronizar,
                 subir=archivos.subir, confirmar=confirmar_borrado, reloj=monotonic):
        self.local = local
        self.credenciales = credenciales
        self.log = log
        self.iniciar_app = iniciar_app or AppServer.iniciar
        self.sincronizar_kit = sincronizar_kit
        self.subir = subir
        self.confirmar = confirmar
        self.reloj = reloj
        self.activas = {}

    async def al_conectar(self, token):
        config = self.local.leer()
        if config:
            try:
                await asyncio.to_thread(self.sincronizar_kit, self.local, config.servidor, token)
            except (ErrorKit, OSError):
                self.log.info("No se pudo actualizar el kit antes de anunciar el equipo.")
        return list(self.activas)

    async def _informar(self, enviar, id_, estado, *, error=None, informe=None, uso=(0, 0), hilo=None, turno=None):
        if estado == "fallida":
            activa = self.activas.get(id_) or _Sesion()
            fallo = activa.fallo or fallos.Fallo("conector", error or "No se pudo completar la sesión.")
            error = fallo.registrar(self.log, id_, activa.etapa, activa.inicio)
        await enviar({"v": 1, "tipo": "sesion_fin", "sesion_id": id_, "estado": estado, "error": error,
                      "informe": informe, "tokens_entrada": uso[0], "tokens_salida": uso[1],
                      "thread_id": hilo, "turn_id": turno})

    async def despachar(self, mensaje, enviar):
        id_, tipo = mensaje["sesion_id"], mensaje["tipo"]
        activa = self.activas.get(id_)
        if tipo == "sesion_iniciar":
            if activa is not None:
                return
            if self.activas:
                await self._informar(enviar, id_, "fallida", error="Ya hay una sesión en curso en esta PC.")
                return
            activa = _Sesion()
            self.activas[id_] = activa
            activa.tarea = asyncio.create_task(self._ejecutar(id_, activa, mensaje, enviar))
        elif activa is not None and tipo == "sesion_interrumpir":
            activa.interrupcion.set()
        elif activa is not None and tipo == "aprobacion_respuesta" and activa.aprobaciones is not None:
            async def decidir():
                try:
                    await activa.aprobaciones.responder(mensaje)
                except ErrorRPC:
                    self.log.info("La sesión cerró antes de recibir la decisión.")

            tarea = asyncio.create_task(decidir())
            activa.respuestas.add(tarea)
            tarea.add_done_callback(activa.respuestas.discard)

    async def desconectar(self):
        tareas = [a.tarea for a in self.activas.values()]
        for tarea in tareas:
            tarea.cancel()
        await asyncio.gather(*tareas, return_exceptions=True)

    async def _siguiente(self, rpc, interrupcion):
        evento = asyncio.create_task(rpc.siguiente())
        detenido = asyncio.create_task(interrupcion.wait())
        try:
            await asyncio.wait({evento, detenido}, return_when=asyncio.FIRST_COMPLETED)
            return None if interrupcion.is_set() else evento.result()
        finally:
            for tarea in (evento, detenido):
                if not tarea.done():
                    tarea.cancel()
            await asyncio.gather(evento, detenido, return_exceptions=True)

    async def _turno(self, rpc, activa, id_, hilo, turno, enviar):
        texto, ultimo_consumo = "", None
        ultimo_error = None
        while True:
            mensaje = await self._siguiente(rpc, activa.interrupcion)
            if mensaje is None:
                await activa.aprobaciones.cancelar()
                await rpc.pedir("turn/interrupt", {"threadId": hilo, "turnId": turno}, segundos=8)
                return "interrumpida", "", activa.uso
            metodo = mensaje.get("method")
            datos = mensaje.get("params") or {}
            if "id" in mensaje:
                await activa.aprobaciones.atender(mensaje, hilo, turno)
                continue
            if datos.get("threadId") != hilo:
                continue
            activa.aprobaciones.observar(metodo, datos)
            if metodo == "turn/completed" and (fin := datos.get("turn") or {}).get("id") == turno:
                estados = {"completed": "terminada", "interrupted": "interrumpida"}
                estado = estados.get(fin.get("status"), "fallida")
                if estado == "fallida":
                    activa.fallo = fallos.codex(fin["error"]) if fin.get("error") else ultimo_error
                    if activa.fallo is None:
                        activa.fallo = fallos.codex(None)
                return estado, texto, activa.uso
            if datos.get("turnId") != turno:
                continue
            item = datos.get("item") or {}
            if metodo == "error":
                ultimo_error = fallos.codex(datos.get("error"), datos.get("willRetry") is True)
            elif metodo == "thread/tokenUsage/updated":
                entrada, salida = _tokens(datos)
                activa.uso = max(activa.uso[0], entrada), max(activa.uso[1], salida)
                ahora = self.reloj()
                if ultimo_consumo is None or ahora - ultimo_consumo >= 10:
                    await enviar({"v": 1, "tipo": "consumo", "sesion_id": id_, "thread_id": hilo, "turn_id": turno,
                                  "tokens_entrada": activa.uso[0], "tokens_salida": activa.uso[1]})
                    ultimo_consumo = ahora
            elif metodo == "item/agentMessage/delta":
                await enviar(_evento(id_, hilo, turno, metodo, {"texto": datos.get("delta", "")}))
            elif metodo in ("item/started", "item/completed"):
                if metodo == "item/completed" and item.get("type") == "agentMessage":
                    texto = item.get("text", "")
                await enviar(_evento(id_, hilo, turno, metodo, {"elemento": item.get("type", "")}))

    async def _comprobar_perfil(self, rpc, raiz, hook):
        await rpc.pedir("initialize", {"clientInfo": {"name": "gsp-conector", "version": "1.0.0"}})
        await rpc.enviar({"method": "initialized"})
        cuenta = await rpc.pedir("account/read", {"refreshToken": False})
        if not cuenta.get("account"):
            raise ErrorRPC("Iniciá sesión con el comando login del conector.")
        datos = await rpc.pedir("hooks/list", {"cwds": [str(raiz)]})
        if not any(h.get("eventName") == "preToolUse" and h.get("enabled")
                   and h.get("trustStatus") in ("trusted", "managed") and h.get("sourcePath")
                   and Path(h["sourcePath"]).resolve() == hook.resolve()
                   for fila in datos.get("data", []) for h in fila.get("hooks", [])):
            raise ErrorRPC("Revisá y confiá en el control local del perfil aislado desde /hooks.")

    async def _ejecutar(self, id_, activa, mensaje, enviar):
        hilo = turno = None
        try:
            config = self.local.leer()
            proyecto = mensaje.get("proyecto") or {}
            codigo, disciplina = proyecto.get("codigo"), mensaje.get("disciplina")
            exportar_rvt = disciplina == "revit_exportar"
            if exportar_rvt:
                disciplina = "revit"
            if not config or not isinstance(codigo, str) or codigo not in config.carpetas:
                raise ErrorRPC("Vinculá una carpeta para el proyecto desde el conector.")
            if disciplina not in _DISCIPLINAS or not (token := self.credenciales.leer(config.servidor)):
                raise ErrorRPC("La sesión no tiene disciplina o credencial válida.")
            raiz = Path(config.carpetas[codigo]).resolve(strict=True)
            seleccionado = mensaje.get("archivo") or {}
            nombre = seleccionado.get("nombre")
            await asyncio.to_thread(self.sincronizar_kit, self.local, config.servidor, token)
            carpeta, ajustes = _preparar(self.local, raiz, id_, disciplina, nombre, exportacion=exportar_rvt)
            copia, exportacion = None, None
            if exportar_rvt:
                if not ajustes.get("mcp_servers", {}).get("revit-mcp", {}).get("command"):
                    raise ErrorRPC("Configurá el MCP de Revit en el conector antes de exportar.")
                copia = await asyncio.to_thread(_descargar_rvt, config.servidor, token, id_, carpeta, mensaje["sha256_rvt"])
                exportacion = carpeta / "exportacion"
                for formato in ("ifc", "pdf"):
                    (exportacion / formato).mkdir(parents=True, exist_ok=False)
                activa.etapa = "Copia de Revit lista"
                await enviar(_evento(id_, None, None, "exportacion_rvt.copia_lista", {
                    "texto": "Abrí esta copia en Revit y encendé MCP Switch.", "ruta": str(copia),
                    "sha256": mensaje["sha256_rvt"],
                }))
            raiz_trabajo = carpeta if exportar_rvt else raiz
            esquema = json.loads(_ESQUEMA.read_text(encoding="utf-8"))
            casa = self.local.ruta / "codex-home"
            entorno = entorno_aislado(casa) | {"GSP_RAIZ_SESION": str(raiz_trabajo), "GSP_DISCIPLINA": disciplina}
            if exportacion:
                entorno["GSP_EXPORTACION_RVT"] = str(exportacion)
            hook = instalar_hook(casa.resolve())
            codex = binario_codex()
            if not codex:
                raise ErrorRPC("Instalá Codex antes de ejecutar una sesión.")
            comando = [codex, "app-server", "--listen", "stdio://"]
            async with await self.iniciar_app(comando, raiz_trabajo, entorno) as rpc:
                await self._comprobar_perfil(rpc, raiz_trabajo, hook)
                hilo = (await rpc.pedir("thread/start", {
                    "cwd": str(raiz_trabajo), "sandbox": "workspace-write", "approvalPolicy": "on-request",
                    "approvalsReviewer": "user", "ephemeral": True, "config": ajustes,
                    "developerInstructions": (
                        (carpeta / "AGENTS.md").read_text(encoding="utf-8")
                        + (("\n\n" + (carpeta / "AGENTS-disciplina.md").read_text(encoding="utf-8"))
                           if disciplina != "general" else "")
                        + f"\n\nUsá {carpeta} como carpeta de temporales y sus skills."
                    ),
                }))["thread"]["id"]
                documento = DocumentoActivo(rpc.pedir, hilo, raiz, nombre, log=self.log) if disciplina == "revit" else None
                objetivo = documento.objetivo if documento else None
                contexto = {"proyecto": proyecto, "archivo": mensaje.get("archivo")}
                if copia:
                    async def objetivo_exportacion(_servidor, herramienta, resumen, _previo=None):
                        if herramienta != "batch_export":
                            return resumen["objetivo"]
                        return str(copia) if await _copia_revit_activa(rpc.pedir, hilo, copia) else None

                    objetivo = objetivo_exportacion
                    contexto.update(copia_rvt=str(copia), destino_ifc=str(exportacion / "ifc"), destino_pdf=str(exportacion / "pdf"))
                    hasta = self.reloj() + 600
                    while not await _copia_revit_activa(rpc.pedir, hilo, copia):
                        if activa.interrupcion.is_set() or self.reloj() >= hasta:
                            raise ErrorRPC("La copia descargada no quedó activa en Revit.")
                        await asyncio.sleep(3)
                activa.aprobaciones = Aprobaciones(id_, Politica(raiz_trabajo, disciplina, exportacion=exportacion),
                                                   rpc.enviar, enviar, self.confirmar, log=self.log, objetivo_mcp=objetivo)
                turno = (await rpc.pedir("turn/start", {
                    "threadId": hilo, "input": [{"type": "text", "text": json.dumps(contexto, ensure_ascii=False) + "\n" + mensaje["pedido"],
                                                "text_elements": []}], "outputSchema": esquema,
                }))["turn"]["id"]
                terminar_avance = asyncio.Event()
                avance = None
                if disciplina == "autocad":
                    async def publicar(fase):
                        fase = fallos.limpiar(fase)
                        if diagnostico := motor_autocad.diagnostico(fase):
                            tipo, codigo = diagnostico
                            fallos.Fallo(tipo, fase, codigo).registrar(self.log, id_, activa.etapa, activa.inicio)
                        else:
                            activa.etapa = fase
                        await enviar(_evento(id_, hilo, turno, "item/mcpToolCall/progress", {"texto": fase}))

                    avance = asyncio.create_task(motor_autocad.seguir_avance(carpeta, terminar_avance, publicar))
                try:
                    estado, texto, uso = await self._turno(rpc, activa, id_, hilo, turno, enviar)
                finally:
                    if avance is not None:
                        terminar_avance.set()
                        await avance
            if estado != "terminada":
                await self._informar(enviar, id_, estado, hilo=hilo, turno=turno, uso=uso)
                return
            informe = json.loads(texto)
            if not conforme(informe, esquema):
                raise ErrorRPC("El informe de salida no cumple el esquema.")
            if exportacion:
                activa.etapa = "Esperando los PDF de Revit."
                await enviar(_evento(id_, hilo, turno, "item/mcpToolCall/progress", {"texto": activa.etapa}))
                await _esperar_laminas(exportacion / "pdf", activa.interrupcion, self.reloj)
                informe["archivos_salida"] = await asyncio.to_thread(
                    _salidas_rvt, carpeta, exportacion, copia, mensaje["sha256_rvt"],
                )
                laminas = sum(salida["tipo"] == "pdf" for salida in informe["archivos_salida"])
                informe["resumen"] = f"Salida verificada en la PC: un IFC y {laminas} láminas PDF."
                if not laminas:
                    informe["pendientes"].append("Revit no dejó láminas PDF en la carpeta de exportación.")
            validas, omitidas = archivos.salidas(raiz_trabajo, informe["archivos_salida"])
            for ruta, archivo in validas:
                if archivo.name.casefold() == "motor-stderr.log":
                    omitidas.append(ruta)
                    continue
                if exportacion and archivo.parent != exportacion / archivo.suffix.casefold()[1:]:
                    omitidas.append(ruta)
                    continue
                id_archivo = seleccionado.get("id") if not exportacion and archivo.name == seleccionado.get("nombre") else None
                try:
                    await asyncio.to_thread(self.subir, config.servidor, token, id_, ruta, archivo, id_archivo)
                except OSError:
                    omitidas.append(ruta)
            if omitidas:
                if exportacion:
                    raise ErrorRPC("No se pudieron subir todas las salidas de la exportación RVT.")
                informe["pendientes"] += [f"Salida no subida: {Path(r).name}" for r in omitidas]
            await self._informar(enviar, id_, estado, informe=informe, uso=uso, hilo=hilo, turno=turno)
        except ConnectionClosed:
            self.log.info("Se cerró el canal antes de informar el resultado de la sesión.")
        except (ErrorRPC, ErrorKit, OSError, KeyError, TypeError, ValueError) as error:
            estado = "interrumpida" if activa.interrupcion.is_set() else "fallida"
            explicacion = str(error) if isinstance(error, (ErrorRPC, ErrorKit)) else "No se pudo completar la sesión."
            if isinstance(error, ErrorAppServer):
                activa.fallo = fallos.Fallo("app-server", explicacion, error.codigo if error.codigo is not None else "-")
            elif estado == "interrumpida":
                self.log.info("Sesión %s terminó en %s.", id_, estado)
            try:
                await self._informar(enviar, id_, estado, error=explicacion, uso=activa.uso, hilo=hilo, turno=turno)
            except (ConnectionClosed, OSError, RuntimeError):
                self.log.info("La conexión se cerró antes de informar el resultado.")
        finally:
            for tarea in activa.respuestas:
                tarea.cancel()
            await asyncio.gather(*activa.respuestas, return_exceptions=True)
            self.activas.pop(id_, None)
