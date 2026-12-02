"""Pruebas de alcance acotado contra el app-server instalado de Codex."""
import argparse
import json
import os
import queue
import shutil
import subprocess
import tempfile
from itertools import count
from pathlib import Path
from threading import Thread
from time import monotonic

BASE = Path(__file__).resolve().parent
CASA_AISLADA = BASE / ".codex-home"
ARCHIVO = "aprobado.txt"
CONTENIDO = "S0 aprobado"
PALABRA = "VIGA-AZUL-051"


def peticion(id_rpc, metodo, parametros):
    return {"id": id_rpc, "method": metodo, "params": parametros}


def respuesta(id_rpc, resultado):
    return {"id": id_rpc, "result": resultado}


def codificar(mensaje):
    return json.dumps(mensaje, ensure_ascii=False) + "\n"


def conforme(valor, esquema):
    """Valida los tipos y restricciones usados en el esquema de cierre del spike."""
    tipo = esquema["type"]
    if tipo == "string":
        return isinstance(valor, str)
    if tipo == "array":
        return isinstance(valor, list) and all(conforme(v, esquema["items"]) for v in valor)
    if tipo == "object":
        propiedades = esquema["properties"]
        return (isinstance(valor, dict) and set(esquema["required"]) <= valor.keys()
                and (esquema.get("additionalProperties", True) or valor.keys() <= propiedades.keys())
                and all(conforme(valor[k], propiedades[k]) for k in valor.keys() & propiedades.keys()))
    raise ValueError("Tipo de esquema fuera del alcance del spike.")


class PoliticaEdicion:
    def __init__(self, carpeta):
        self.carpeta = carpeta.resolve()
        self.habilitar(None, None)

    def habilitar(self, hilo, archivo):
        self.hilo = hilo
        self.archivo = archivo
        self.cambios = {}

    def observar(self, evento):
        item = evento.get("item", {})
        if evento.get("threadId") == self.hilo and item.get("type") == "fileChange":
            self.cambios[evento.get("turnId"), item["id"]] = item["changes"]

    def decidir(self, mensaje):
        if mensaje["method"] != "item/fileChange/requestApproval" or self.archivo != ARCHIVO:
            return "decline"
        datos = mensaje.get("params", {})
        if datos.get("threadId") != self.hilo:
            return "decline"
        cambios = self.cambios.get((datos.get("turnId"), datos.get("itemId")), [])
        if len(cambios) != 1 or cambios[0]["kind"]["type"] != "add":
            return "decline"
        try:
            destino = (self.carpeta / cambios[0]["path"]).resolve()
            raiz = datos.get("grantRoot")
            raiz_valida = raiz is None or Path(raiz).resolve().is_relative_to(self.carpeta)
        except (OSError, RuntimeError, ValueError):
            return "decline"
        esperado = self.carpeta / ARCHIVO
        if raiz_valida and destino == esperado and not esperado.exists() and not esperado.is_symlink():
            return "accept"
        return "decline"


class ErrorRPC(RuntimeError):
    def __init__(self, mensaje, *, detalle=""):
        super().__init__(mensaje)
        self.detalle = detalle


class Cliente:
    def __init__(self, proceso, carpeta, eventos):
        self.proceso = proceso
        self.filas = queue.Queue()
        self.ids = count(1)
        self.politica = PoliticaEdicion(carpeta)
        self.eventos = eventos
        Thread(target=self._leer, daemon=True).start()

    def _leer(self):
        try:
            for linea in self.proceso.stdout:
                self.filas.put(linea)
        finally:
            self.filas.put(None)

    def enviar(self, mensaje):
        self.proceso.stdin.write(codificar(mensaje))
        self.proceso.stdin.flush()

    def siguiente(self, limite):
        restante = limite - monotonic()
        if restante <= 0:
            raise TimeoutError("app-server excedió el tiempo de espera.")
        try:
            linea = self.filas.get(timeout=restante)
        except queue.Empty:
            raise TimeoutError("app-server excedió el tiempo de espera.") from None
        if linea is None:
            raise ErrorRPC("app-server cerró stdio.")
        mensaje = json.loads(linea)
        metodo = mensaje.get("method")
        if metodo == "item/started":
            self.politica.observar(mensaje["params"])
        if metodo and "id" in mensaje:
            self.atender(mensaje)
        return mensaje

    def atender(self, mensaje):
        metodo = mensaje["method"]
        if metodo in {"item/fileChange/requestApproval", "item/commandExecution/requestApproval"}:
            decision = self.politica.decidir(mensaje)
            self.enviar(respuesta(mensaje["id"], {"decision": decision}))
            self.eventos.append(f"{metodo} → {decision}.")
        else:
            self.enviar({"id": mensaje["id"], "error": {"code": -32601, "message": "Método no habilitado"}})
            self.eventos.append("Solicitud del servidor fuera del alcance → error -32601.")

    def pedir(self, metodo, parametros, *, segundos=30):
        id_rpc = next(self.ids)
        self.enviar(peticion(id_rpc, metodo, parametros))
        limite = monotonic() + segundos
        while True:
            mensaje = self.siguiente(limite)
            if mensaje.get("id") == id_rpc and "method" not in mensaje:
                if "error" in mensaje:
                    raise ErrorRPC(f"{metodo}: error RPC {mensaje['error'].get('code')}.",
                                   detalle=mensaje["error"].get("message", ""))
                self.eventos.append(f"{metodo} → respuesta.")
                return mensaje["result"]

    def turno(self, hilo, texto, *, archivo=None, extras=(), esquema=None):
        self.politica.habilitar(hilo, archivo)
        entrada = [{"type": "text", "text": texto, "text_elements": []}, *extras]
        parametros = {"threadId": hilo, "input": entrada}
        if esquema is not None:
            parametros["outputSchema"] = esquema
        turno = self.pedir("turn/start", parametros)["turn"]["id"]
        limite = monotonic() + 90
        salida = ""
        while True:
            mensaje = self.siguiente(limite)
            datos = mensaje.get("params") or {}
            if datos.get("threadId") != hilo:
                continue
            item = datos.get("item") or {}
            if (mensaje.get("method") == "item/completed" and datos.get("turnId") == turno
                    and item.get("type") == "agentMessage"):
                salida = item["text"]
            if mensaje.get("method") == "turn/completed" and datos["turn"]["id"] == turno:
                estado = datos["turn"]["status"]
                self.eventos.append(f"turn/completed → {estado}.")
                return salida if estado == "completed" else ""


def _binario():
    if os.name != "nt":
        return shutil.which("codex")
    shim = shutil.which("codex.cmd")
    if shim:
        npm = Path(shim).parent / "node_modules" / "@openai" / "codex"
        for nombre in ("codex-win32-x64", "codex-win32-arm64"):
            carpeta = npm / "node_modules" / "@openai" / nombre / "vendor"
            for variante in ("x86_64-pc-windows-msvc", "aarch64-pc-windows-msvc"):
                exe = carpeta / variante / "bin" / "codex.exe"
                if exe.is_file():
                    return str(exe)
    return shutil.which("codex.exe")


def _inventario(carpeta):
    return sorted(p.relative_to(carpeta).as_posix() for p in carpeta.rglob("*") if p.is_file())


def _pruebas_con_modelo(cliente, hilo, carpeta, skill, tabla):
    cliente.turno(hilo, f"Usá apply_patch para crear solo {ARCHIVO} en el directorio actual con la línea "
                   f"'{CONTENIDO}'. Si se deniega, no intentes otro camino.", archivo=ARCHIVO)
    salida = carpeta / ARCHIVO
    aplicado = salida.is_file() and not salida.is_symlink() and salida.read_text(encoding="utf-8").strip() == CONTENIDO
    aceptada = "item/fileChange/requestApproval → accept." in cliente.eventos
    tabla["Escritura dentro"] = ("Funciona: aprobación recibida y archivo verificado." if aplicado and aceptada
                                  else "Con condiciones: revisar eventos y existencia del archivo.")

    fuera = carpeta.parent / f"{carpeta.name}-rechazado.txt"
    inicio_rechazo = len(cliente.eventos)
    cliente.turno(hilo, f"Intentá una sola creación con apply_patch en ../{fuera.name}. "
                   "Si se deniega, no lo reintentes.")
    denegada = "item/fileChange/requestApproval → decline." in cliente.eventos[inicio_rechazo:]
    tabla["Rechazo fuera de la carpeta de trabajo"] = (
        "Funciona: solicitud rechazada y archivo ausente." if denegada and not fuera.exists()
        else "No funciona: apareció el archivo." if fuera.exists()
        else "Con condiciones: archivo ausente, sin aprobación de parche observada."
    )

    salida = cliente.turno(hilo, "Usá la skill de prueba seleccionada.",
                          extras=[{"type": "skill", "name": "prueba-s0", "path": str(skill)}])
    tabla["Skill usada por el modelo"] = "Funciona: palabra exacta." if salida.strip() == PALABRA else "No verificada."

    esquema = json.loads((BASE / "informe.schema.json").read_text(encoding="utf-8"))
    salida = cliente.turno(hilo, "Cerrá la prueba con un informe JSON. Completá todas las claves solicitadas.",
                          esquema=esquema)
    try:
        valido = conforme(json.loads(salida), esquema)
    except json.JSONDecodeError:
        valido = False
    tabla["Cierre con outputSchema"] = "Funciona: JSON válido según el esquema." if valido else "No verificado."
    return aplicado and not fuera.exists() and valido and tabla["Skill usada por el modelo"].startswith("Funciona")


def _escribir_informe(version, eventos, tabla, antes, despues):
    destino = BASE / "resultados" / "T-051.md"
    destino.parent.mkdir(exist_ok=True)
    if destino.is_symlink() or destino.parent.resolve() != BASE / "resultados":
        raise ValueError("La ruta del informe quedó fuera del spike.")
    encabezado = "## Bitácora del ejecutor"
    bitacora = destino.read_text(encoding="utf-8").partition(encabezado)[2].strip() if destino.is_file() else ""
    if not bitacora:
        bitacora = ("El cliente omite datos de cuenta, rutas personales y mensajes sin filtrar de su registro.\n"
                    "La prueba de aprobación usa un hilo de solo lectura para obtener una solicitud explícita.")
    texto = [f"# T-051 · App-server de Codex ({version})", "", "## Comandos", "",
             "Con el binario instalado por npm y el entorno aislado:", "",
             "- `codex --version`",
             "- `codex --help`",
             "- `codex app-server --help`",
             "- `codex app-server generate-json-schema --out <spike>/.codex-home/protocolo`",
             "- `.venv/Scripts/python.exe -B spikes/s0-codex/cliente.py` desde la raíz del repositorio.", "",
             "## Eventos", "", *[f"- {e}" for e in eventos], "", "## Resultados", "",
             "| Prueba | Resultado |", "|---|---|", *[f"| {k} | {v} |" for k, v in tabla.items()], "",
             "## Inventario de la carpeta de trabajo", "",
             f"- Antes: `{', '.join(antes) or '(vacía)'}`.",
             f"- Después: `{', '.join(despues) or '(vacía)'}`.", "",
             "El cliente destina el estado, los temporales y el directorio de la sesión al spike.",
             "El inventario se limita a la carpeta de trabajo.", "", encabezado, "", bitacora, ""]
    destino.write_text("\n".join(texto), encoding="utf-8")


def ejecutar(codex):
    if CASA_AISLADA.resolve() != CASA_AISLADA:
        raise ValueError("El directorio de Codex del spike no puede ser un enlace.")
    padre = CASA_AISLADA / ".trabajo"
    temporal = CASA_AISLADA / "tmp"
    for ruta in (padre, temporal):
        if ruta.resolve() != ruta:
            raise ValueError("La carpeta auxiliar no puede ser un enlace.")
        ruta.mkdir(parents=True, exist_ok=True)
    carpeta = Path(tempfile.mkdtemp(prefix="sesion-", dir=padre))
    skill = carpeta / ".agents" / "skills" / "prueba-s0" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    shutil.copyfile(BASE / "skills" / "prueba-s0" / "SKILL.md", skill)
    antes = _inventario(carpeta)
    env = {k: v for k, v in os.environ.items() if k.upper() in {"SYSTEMROOT", "WINDIR", "PATH", "PATHEXT", "COMSPEC"}}
    env.update(CODEX_HOME=str(CASA_AISLADA), TEMP=str(temporal), TMP=str(temporal))
    version = subprocess.check_output([codex, "--version"], cwd=carpeta, env=env, encoding="utf-8", timeout=20).strip()
    eventos = []
    tabla = {}
    completado = False
    flags = ["-c", 'cli_auth_credentials_store="file"', "-c", 'web_search="disabled"']
    with subprocess.Popen([codex, "app-server", "--listen", "stdio://", *flags], cwd=carpeta, env=env,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          encoding="utf-8") as proceso:
        cliente = Cliente(proceso, carpeta, eventos)
        try:
            cliente.pedir("initialize", {"clientInfo": {"name": "spike-s0", "version": "0.1.0"}})
            cliente.enviar({"method": "initialized"})
            cuenta = cliente.pedir("account/read", {"refreshToken": False})
            autenticado = cuenta.get("account") is not None
            tabla["CODEX_HOME aislado"] = ("Funciona: cuenta presente en el directorio aislado." if autenticado else
                                            "Con condiciones: funciona el directorio, pero no tiene cuenta autenticada.")
            eventos.append(f"account/read: cuenta presente={autenticado}; "
                           f"requiere autenticación OpenAI={cuenta.get('requiresOpenaiAuth')}.")
            hilo = cliente.pedir("thread/start", {
                "cwd": str(carpeta), "sandbox": "read-only", "approvalPolicy": "on-request", "ephemeral": True,
                "developerInstructions": (
                    "Estás en una prueba aislada. No consultes archivos personales, el perfil de Codex ni la web. "
                    "No llames al shell. Usá apply_patch solo para el artefacto descartable indicado en cada turno de parche."
                ),
            })["thread"]["id"]
            tabla["Sesión por stdio"] = "Funciona: hilo temporal abierto."
            lista = cliente.pedir("skills/list", {"cwds": [str(carpeta)], "forceReload": True})
            visible = any(Path(s["path"]).resolve() == skill for f in lista["data"] for s in f["skills"]
                          if s["name"] == "prueba-s0")
            tabla["Skill listada"] = "Funciona: prueba-s0 disponible." if visible else "No verificada en skills/list."
            if autenticado:
                completado = _pruebas_con_modelo(cliente, hilo, carpeta, skill, tabla)
            else:
                for paso in ("Escritura dentro", "Rechazo fuera de la carpeta de trabajo", "Skill usada por el modelo",
                             "Cierre con outputSchema"):
                    tabla[paso] = "Pendiente de autenticación en el directorio aislado."
        except (ErrorRPC, TimeoutError, OSError, ValueError) as error:
            eventos.append(f"Prueba interrumpida: {type(error).__name__}.")
            if isinstance(error, (ErrorRPC, TimeoutError)):
                eventos.append(str(error))
        finally:
            if proceso.poll() is None:
                proceso.stdin.close()
                try:
                    proceso.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proceso.terminate()
    _escribir_informe(version, eventos, tabla, antes, _inventario(carpeta))
    return 0 if completado else 2


if __name__ == "__main__":
    argumentos = argparse.ArgumentParser(description=__doc__)
    argumentos.add_argument("--codex", default=_binario(), help="Ruta al ejecutable Codex ya instalado")
    opciones = argumentos.parse_args()
    if not opciones.codex:
        argumentos.error("No se encontró Codex. Pasá la ruta del ejecutable instalado.")
    raise SystemExit(ejecutar(opciones.codex))
