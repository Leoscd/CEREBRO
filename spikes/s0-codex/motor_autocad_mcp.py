"""MCP stdio del analizador de AutoCAD y comparación de los tres caminos de S0."""
import argparse
import contextlib
import io
import json
import os
import runpy
import subprocess
import sys
import tempfile
from hashlib import file_digest
from pathlib import Path
from time import monotonic

from cliente import BASE, CASA_AISLADA, Cliente, ErrorRPC, _binario, codificar, respuesta

MOTOR = Path("D:/APLICACIONES/AUTOCAD-PYTHON")
PYTHON_MOTOR = MOTOR / ".venv" / "Scripts" / "python.exe"
TRABAJO = CASA_AISLADA / ".trabajo" / "T-053"
SALIDAS = BASE / "data" / "T-053"
PROGRAMA = Path(__file__).resolve()
SERVIDOR = "motor-autocad"
LIMITE_SALIDA = 4000
TIEMPO_MOTOR = 240
TOOL = {
    "name": "analizar",
    "description": "Lee el dibujo activo autorizado y genera el informe local del spike.",
    "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    "annotations": {"readOnlyHint": True, "destructiveHint": False},
}


def recortar(texto):
    sufijo = "\n[Salida recortada]"
    if len(texto) <= LIMITE_SALIDA:
        return texto
    return texto[: LIMITE_SALIDA - len(sufijo)] + sufijo


def responder(mensaje, ejecutar):
    if "id" not in mensaje:
        return None
    metodo = mensaje["method"]
    params = mensaje.get("params") or {}
    if metodo == "initialize":
        resultado = {"protocolVersion": params["protocolVersion"], "capabilities": {"tools": {}},
                     "serverInfo": {"name": SERVIDOR, "version": "0.1.0"}}
    elif metodo == "ping":
        resultado = {}
    elif metodo == "tools/list":
        resultado = {"tools": [TOOL]}
    elif metodo == "tools/call" and params.get("name") == "analizar" and params.get("arguments") in (None, {}):
        lectura = ejecutar()
        resultado = {"content": [{"type": "text", "text": json.dumps(lectura, ensure_ascii=False)}],
                     "isError": not lectura["ok"]}
    else:
        return {"jsonrpc": "2.0", "id": mensaje["id"], "error": {"code": -32601, "message": "Operación fuera del spike"}}
    return {"jsonrpc": "2.0", **respuesta(mensaje["id"], resultado)}


def _rutas(dibujo, salida):
    dibujo = dibujo.resolve()
    salida = salida.resolve()
    if (TRABAJO.resolve() != TRABAJO or SALIDAS.resolve() != SALIDAS
            or not dibujo.is_relative_to(TRABAJO) or not salida.is_relative_to(SALIDAS)):
        raise ValueError("El dibujo y los informes tienen que permanecer en T-053.")
    if dibujo.suffix.casefold() != ".dwg" or not dibujo.is_file() or not salida.is_dir():
        raise ValueError("Falta la copia DWG o su directorio de salida.")
    return dibujo, salida


def _huella(dibujo):
    with dibujo.open("rb") as archivo:
        return file_digest(archivo, "sha256").hexdigest()


def _motor_activo(dibujo, salida):
    """Ejecuta el punto de entrada de -m motor.analizar con la conexión ya validada."""
    dibujo, salida = _rutas(dibujo, salida)
    rastreo = salida / "fases.log"

    def registrar(fase):
        try:
            with rastreo.open("a", encoding="utf-8") as registro:
                registro.write(fase + "\n")
        except PermissionError:
            # Un bloqueo de escritura del sandbox debe poder distinguirse de un fallo COM.
            print("Fase: " + fase, file=sys.stderr)

    registrar("huella previa")
    antes = _huella(dibujo)
    os.chdir(MOTOR)
    sys.path.insert(0, str(MOTOR))
    fase = "conexión"
    capturado = io.StringIO()
    try:
        registrar(fase)
        import win32com.client as w32
        from motor import com

        registrar("GetActiveObject")
        app = com.Com(w32.GetActiveObject("AutoCAD.Application"))
        fase = "documento COM"
        registrar(fase)
        doc = app.ActiveDocument
        fase = "identidad del dibujo"
        registrar(fase)
        if Path(doc.FullName).resolve() != dibujo:
            raise ValueError("El documento activo no es la copia autorizada.")
        entidades = doc.ModelSpace.Count
        registrar(f"lectura COM confirmada ({entidades} entidades en ModelSpace)")
        fase = "análisis"
        registrar(fase)
        # La conexión original puede iniciar AutoCAD si COM falla. Se presta el documento activo.
        from types import SimpleNamespace

        com.conectar = lambda: SimpleNamespace(ActiveDocument=doc)
        sys.argv = ["motor.analizar", "--salida", str(salida)]
        with contextlib.redirect_stdout(capturado):
            runpy.run_module("motor.analizar", run_name="__main__")
        registrar("análisis completado")
        informes = sorted(p.name for p in salida.iterdir() if p.suffix in {".json", ".png"})
        igual = _huella(dibujo) == antes
        return {"ok": igual and any(n.endswith(".json") for n in informes), "fase": fase, "informes": informes,
                "entidades_modelo": entidades, "dwg_igual": igual, "salida": recortar(capturado.getvalue())}
    except Exception as error:
        return {"ok": False, "fase": fase, "error": type(error).__name__,
                "codigo_com": getattr(error, "hresult", None),
                "salida": recortar(str(error)), "dwg_igual": _huella(dibujo) == antes}


def _comando(dibujo, salida):
    return [str(PYTHON_MOTOR), "-B", str(PROGRAMA), "motor", str(dibujo), str(salida)]


def _resultado(codigo, stdout, stderr):
    try:
        resultado = json.loads(stdout)
        if not isinstance(resultado, dict) or "ok" not in resultado:
            raise ValueError("Formato de salida inesperado")
        return resultado | {"codigo": codigo}
    except ValueError:
        return {"ok": False, "fase": "inicio", "codigo": codigo, "salida": recortar(stderr or stdout)}


def _lanzar(dibujo, salida):
    inicio = monotonic()
    try:
        r = subprocess.run(_comando(dibujo, salida), cwd=MOTOR, capture_output=True, encoding="utf-8",
                           errors="replace", timeout=TIEMPO_MOTOR)
        resultado = _resultado(r.returncode, r.stdout, r.stderr)
    except subprocess.TimeoutExpired:
        resultado = {"ok": False, "fase": "timeout", "salida": "El analizador superó el tiempo de espera."}
    return resultado | {"segundos": round(monotonic() - inicio, 2)}


def _fallo_app_server(error):
    mensaje = str(error)
    if isinstance(error, ErrorRPC) and error.detalle:
        mensaje += " " + error.detalle
    return {"ok": False, "fase": "app-server", "salida": recortar(mensaje)}


def _servir(dibujo, salida):
    _rutas(dibujo, salida)
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    for linea in sys.stdin:
        resultado = responder(json.loads(linea), lambda: _lanzar(dibujo, salida))
        if resultado is not None:
            sys.stdout.write(codificar(resultado))
            sys.stdout.flush()


def _entorno(temporal):
    env = {k: v for k, v in os.environ.items() if k.upper() in {"SYSTEMROOT", "WINDIR", "PATH", "PATHEXT", "COMSPEC"}}
    env.update(CODEX_HOME=str(CASA_AISLADA), TEMP=str(temporal), TMP=str(temporal), TMPDIR=str(temporal),
               PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    return env


def _comparar(dibujo):
    if not (TRABAJO / "Bitacora.md").is_file():
        raise ValueError("Falta la Bitácora de autorización de T-053.")
    if not PYTHON_MOTOR.is_file():
        raise FileNotFoundError("No se encontró el Python instalado del motor.")
    if TRABAJO.resolve() != TRABAJO or SALIDAS.resolve() != SALIDAS:
        raise ValueError("La carpeta de T-053 debe estar dentro del spike.")
    SALIDAS.mkdir(parents=True, exist_ok=True)
    base = Path(tempfile.mkdtemp(prefix="ejecucion-", dir=SALIDAS))
    dibujo, base = _rutas(dibujo, base)
    salidas = {k: base / k for k in ("mcp", "shell", "referencia", "tmp")}
    for ruta in salidas.values():
        ruta.mkdir()

    # La referencia usa los mismos argumentos y el mismo entorno fuera del sandbox de app-server.
    env = _entorno(salidas["tmp"])
    informe = {}
    inicio = monotonic()
    try:
        ref = subprocess.run(_comando(dibujo, salidas["referencia"]), cwd=MOTOR, env=env,
                             capture_output=True, encoding="utf-8", errors="replace", timeout=TIEMPO_MOTOR)
        informe["referencia"] = _resultado(ref.returncode, ref.stdout, ref.stderr)
    except subprocess.TimeoutExpired:
        informe["referencia"] = {"ok": False, "fase": "timeout", "salida": "La referencia no terminó."}
    informe["referencia"]["segundos"] = round(monotonic() - inicio, 2)

    codex = _binario()
    if codex is None:
        raise FileNotFoundError("Falta el Codex ya instalado.")
    cmd = [codex, "app-server", "--listen", "stdio://", "--disable", "apps",
           "-c", 'cli_auth_credentials_store="file"', "-c", 'web_search="disabled"',
           "-c", 'windows.sandbox="unelevated"']
    with subprocess.Popen(cmd, cwd=base, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, encoding="utf-8") as proceso:
        eventos = []
        cliente = Cliente(proceso, base, eventos)
        try:
            cliente.pedir("initialize", {"clientInfo": {"name": "spike-s0-autocad", "version": "0.1.0"}})
            cliente.enviar({"method": "initialized"})
            config = {"command": sys.executable, "args": ["-B", str(PROGRAMA), "servir", str(dibujo), str(salidas["mcp"])],
                      "enabled_tools": ["analizar"], "tool_timeout_sec": TIEMPO_MOTOR + 5}
            hilo = cliente.pedir("thread/start", {
                "cwd": str(base), "approvalPolicy": "never", "sandbox": "workspace-write",
                "ephemeral": True, "config": {"mcp_servers": {SERVIDOR: config}},
            })["thread"]["id"]
            estado = cliente.pedir("mcpServerStatus/list", {"threadId": hilo, "detail": "toolsAndAuthOnly"})
            inventario = {s["name"]: set(s["tools"]) for s in estado["data"]}
            if inventario != {SERVIDOR: {"analizar"}}:
                raise ValueError("El hilo de AutoCAD expuso herramientas inesperadas.")
            try:
                res = cliente.pedir("mcpServer/tool/call", {
                    "threadId": hilo, "server": SERVIDOR, "tool": "analizar", "arguments": {},
                }, segundos=TIEMPO_MOTOR + 15)
                informe["mcp"] = json.loads(res["content"][0]["text"])
            except (ErrorRPC, TimeoutError, ValueError) as error:
                informe["mcp"] = _fallo_app_server(error)
            inicio = monotonic()
            try:
                res = cliente.pedir("command/exec", {
                    "command": _comando(dibujo, salidas["shell"]), "cwd": str(base),
                    "sandboxPolicy": {"type": "workspaceWrite", "writableRoots": [str(base)],
                                      "networkAccess": False, "excludeSlashTmp": True, "excludeTmpdirEnvVar": True},
                    "timeoutMs": TIEMPO_MOTOR * 1000,
                }, segundos=TIEMPO_MOTOR + 15)
                informe["shell"] = _resultado(res["exitCode"], res["stdout"], res["stderr"])
            except (ErrorRPC, TimeoutError, ValueError) as error:
                informe["shell"] = _fallo_app_server(error)
            informe["shell"]["segundos"] = round(monotonic() - inicio, 2)
        finally:
            proceso.stdin.close()
            try:
                proceso.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proceso.terminate()
    for modo, resultado in informe.items():
        rastreo = salidas[modo] / "fases.log"
        resultado["fases"] = rastreo.read_text(encoding="utf-8").splitlines() if rastreo.is_file() else []
    mediciones = base / "mediciones.json"
    mediciones.write_text(json.dumps({"resultados": informe, "eventos": eventos}, ensure_ascii=False, indent=2),
                          encoding="utf-8")
    print(mediciones.relative_to(BASE))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modo", choices=("comparar", "servir", "motor"))
    parser.add_argument("dibujo", type=Path)
    parser.add_argument("salida", type=Path, nargs="?")
    args = parser.parse_args()
    if args.modo == "comparar":
        _comparar(args.dibujo)
    elif args.salida is None:
        parser.error("Falta la carpeta de salida.")
    elif args.modo == "servir":
        _servir(args.dibujo, args.salida)
    else:
        datos = _motor_activo(args.dibujo, args.salida)
        print(json.dumps(datos, ensure_ascii=True))
        raise SystemExit(0 if datos["ok"] else 1)


if __name__ == "__main__":
    main()
