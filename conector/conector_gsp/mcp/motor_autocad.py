"""Servidor MCP stdio para analizar y computar una copia de AutoCAD."""
import argparse
import asyncio
import contextlib
import io
import json
import os
import runpy
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from types import SimpleNamespace

MOTOR = Path("D:/APLICACIONES/AUTOCAD-PYTHON")
TOPE_SEGUNDOS = 1800
# T-076 midió 26 ms por entidad al analizar el DWG de 46.510 entidades.
MS_POR_ENTIDAD = 26
LIMITE_TEXTO = 4000
_AVANCE = ".avance-autocad"
_DESCRIPCIONES = {
    "analizar": "Analiza la copia activa y deja el informe en la carpeta de la sesión.",
    "computo": "Calcula el cómputo de la copia activa a partir del análisis de esta sesión.",
}


def _mensaje(error):
    return {"ok": False, "error": error}


def _resultado(datos):
    return {"isError": not datos.get("ok"),
            "content": [{"type": "text", "text": json.dumps(datos, ensure_ascii=False)}]}


def registrar_avance(carpeta, fase):
    ruta = carpeta / _AVANCE
    if ruta.is_symlink():
        raise ValueError("El avance de AutoCAD no puede redirigirse.")
    with ruta.open("a", encoding="utf-8") as registro:
        registro.write(" ".join(fase.split())[:200] + "\n")


async def seguir_avance(carpeta, terminado, enviar):
    ruta = carpeta / _AVANCE
    posicion = 0
    while True:
        if ruta.is_file() and not ruta.is_symlink():
            with ruta.open("rb") as registro:
                registro.seek(posicion)
                while (linea := registro.readline(1024)).endswith(b"\n"):
                    posicion = registro.tell()
                    await enviar(linea.decode("utf-8").rstrip())
        if terminado.is_set():
            return
        try:
            await asyncio.wait_for(terminado.wait(), timeout=0.2)
        except TimeoutError:
            pass


class Motor:
    def __init__(self, comando, cwd, limite=TOPE_SEGUNDOS, *, entorno=None, iniciar=asyncio.create_subprocess_exec):
        self.comando = comando
        self.cwd = cwd
        self.limite = limite
        self.entorno = entorno
        self.iniciar = iniciar

    async def _lanzar(self, nombre, progreso):
        proceso = await self.iniciar(
            *self.comando(nombre), cwd=self.cwd, env=self.entorno, stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        try:
            resultado = None
            while linea := await proceso.stdout.readline():
                try:
                    fila = json.loads(linea)
                except ValueError:
                    continue
                if isinstance(fila, dict) and isinstance(fila.get("fase"), str):
                    progreso(fila["fase"][:200])
                elif isinstance(fila, dict) and type(fila.get("ok")) is bool:
                    resultado = fila
            codigo = await proceso.wait()
            if resultado and (not resultado["ok"] or codigo == 0):
                return resultado
            return _mensaje("El motor terminó sin devolver un resultado válido.")
        finally:
            if proceso.returncode is None:
                try:
                    proceso.kill()
                except ProcessLookupError:
                    pass
                await proceso.communicate()

    async def ejecutar(self, nombre, progreso, cancelar):
        motor = asyncio.create_task(self._lanzar(nombre, progreso))
        detencion = asyncio.create_task(cancelar.wait())
        try:
            listos, _ = await asyncio.wait((motor, detencion), timeout=self.limite,
                                          return_when=asyncio.FIRST_COMPLETED)
            if cancelar.is_set():
                return _mensaje("Operación cancelada.")
            if motor not in listos:
                return _mensaje("El motor superó el tiempo de espera.")
            return motor.result()
        except (OSError, ValueError):
            return _mensaje("El motor de AutoCAD no pudo ejecutarse.")
        finally:
            motor.cancel()
            detencion.cancel()
            await asyncio.gather(motor, detencion, return_exceptions=True)


def _inventario():
    return [
        {"name": nombre, "description": descripcion,
         "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
         "annotations": {"readOnlyHint": True, "destructiveHint": False}}
        for nombre, descripcion in _DESCRIPCIONES.items()
    ]


async def servir(leer, enviar, motor, *, registrar=None):
    activas = {}

    def responder(id_, resultado):
        enviar({"jsonrpc": "2.0", "id": id_, "result": resultado})

    async def ejecutar(id_, nombre, token, cancelar):
        cantidad = 0

        def progreso(fase):
            nonlocal cantidad
            cantidad += 1
            if registrar is not None:
                registrar(fase)
            if token is not None:
                enviar({"jsonrpc": "2.0", "method": "notifications/progress",
                        "params": {"progressToken": token, "progress": cantidad, "message": fase}})

        try:
            responder(id_, _resultado(await motor.ejecutar(nombre, progreso, cancelar)))
        finally:
            activas.pop(id_, None)

    try:
        while (pedido := await leer()) is not None:
            if not isinstance(pedido, dict):
                continue
            metodo, params = pedido.get("method"), pedido.get("params") or {}
            if not isinstance(params, dict):
                continue
            if metodo == "notifications/cancelled":
                cancelado = params.get("requestId")
                if type(cancelado) in (str, int) and cancelado in activas:
                    activas[cancelado][1].set()
                continue
            id_ = pedido.get("id")
            if type(id_) not in (str, int):
                continue
            if metodo == "initialize" and isinstance(params.get("protocolVersion"), str):
                responder(id_, {"protocolVersion": params["protocolVersion"], "capabilities": {"tools": {}},
                                "serverInfo": {"name": "motor-autocad", "version": "1.0.0"}})
            elif metodo == "ping":
                responder(id_, {})
            elif metodo == "tools/list":
                responder(id_, {"tools": _inventario()})
            elif metodo == "tools/call" and isinstance(params.get("name"), str):
                nombre = params["name"]
                if nombre not in _DESCRIPCIONES or params.get("arguments") not in (None, {}):
                    responder(id_, _resultado(_mensaje("Herramienta o argumentos fuera del alcance de AutoCAD.")))
                elif activas:
                    responder(id_, _resultado(_mensaje("El motor ya está trabajando en esta sesión.")))
                else:
                    meta = params.get("_meta")
                    token = meta.get("progressToken") if isinstance(meta, dict) else None
                    cancelar = asyncio.Event()
                    tarea = asyncio.create_task(ejecutar(id_, nombre, token, cancelar))
                    activas[id_] = tarea, cancelar
            else:
                enviar({"jsonrpc": "2.0", "id": id_,
                        "error": {"code": -32601, "message": "Método fuera del servidor de AutoCAD."}})
    finally:
        pendientes = list(activas.values())
        for _, cancelar in pendientes:
            cancelar.set()
        await asyncio.gather(*(tarea for tarea, _ in pendientes), return_exceptions=True)


def _documento():
    from motor import com
    from win32com.client import GetActiveObject

    return com.Com(GetActiveObject("AutoCAD.Application")).ActiveDocument


def _exportar_computo(doc, dibujo, salida, temporal, avisar):
    from motor import computo

    analisis = salida / (dibujo.stem + "_analisis.json")
    if not analisis.is_file():
        raise ValueError("Ejecutá analizar en esta sesión antes de computar.")
    datos = json.loads(analisis.read_text(encoding="utf-8"))
    estandar = Path(computo.AQUI) / "estandar_estructura.json"
    parametros = json.loads(estandar.read_text(encoding="utf-8"))["computo"]
    avisar("Leyendo metadatos de estructura")
    elementos, avisos = computo.leer_dwg(doc, datos.get("upm", 1.0))
    avisar("Calculando cantidades y preparando Excel")
    resultado = computo.calcular(elementos, parametros)
    resultado["avisos"] = avisos + resultado["avisos"]
    if aviso_unidades := datos.get("aviso_unidades"):
        resultado["avisos"].insert(0, f"Unidades: {aviso_unidades}")
    destino = temporal / (dibujo.stem + "_computo.xlsx")
    computo.excel(resultado, parametros, str(destino), "CÓMPUTO DE FUNDACIONES - " + dibujo.stem)
    return [destino]


def _estimacion(cantidad, tope, avisar):
    segundos = cantidad * MS_POR_ENTIDAD / 1000
    if segundos < 60 and segundos <= tope:
        return
    minutos = round(segundos / 60)
    duracion = f"unos {minutos} minutos" if minutos > 1 else "un minuto"
    if segundos < 60:
        duracion = f"unos {round(segundos)} segundos"
    mensaje = f"{cantidad} entidades: puede tardar {duracion}"
    if segundos > tope:
        mensaje += f". Supera el tope de {tope:g} s. Podés ajustarlo con GSP_AUTOCAD_TOPE."
    avisar(mensaje)


def _con_avance(entidades, avisar, reloj):
    total = len(entidades)
    ultimo = reloj()
    for leidas, entidad in enumerate(entidades, 1):
        yield entidad
        ahora = reloj()
        if leidas < total and ahora - ultimo >= 15:
            avisar(f"Leídas {leidas} de {total} entidades")
            ultimo = ahora
    avisar(f"Leídas {total} de {total} entidades")


def motor_activo(nombre, dibujo, salida, avisar, *, obtener=_documento, tope=TOPE_SEGUNDOS, reloj=monotonic):
    dibujo, salida = dibujo.resolve(strict=True), salida.resolve(strict=True)
    if dibujo.suffix.casefold() != ".dwg" or not dibujo.is_file() or not salida.is_dir():
        raise ValueError("Falta la copia DWG o el directorio de la sesión.")
    avisar("Comprobando el documento activo de AutoCAD")
    doc = obtener()
    if Path(doc.FullName).resolve() != dibujo:
        raise ValueError("El documento activo de AutoCAD no es la copia autorizada.")
    cantidad = doc.ModelSpace.Count
    avisar(f"Dibujo verificado: {cantidad} entidades en el espacio modelo")
    consola = io.StringIO()
    with TemporaryDirectory(prefix=".autocad-", dir=salida) as staging, contextlib.redirect_stdout(consola):
        temporal = Path(staging)
        if nombre == "analizar":
            from motor import com

            _estimacion(cantidad, tope, avisar)
            conectar, entidades, argumentos = com.conectar, com.entidades, sys.argv

            def recorrer(*args, **kwargs):
                return _con_avance(entidades(*args, **kwargs), avisar, reloj)

            try:
                # El motor recibe el documento verificado sin volver a conectar a AutoCAD.
                com.conectar = lambda: SimpleNamespace(ActiveDocument=doc)
                com.entidades = recorrer
                avisar("Analizando entidades y preparando el informe")
                sys.argv = ["motor.analizar", "--salida", str(temporal)]
                runpy.run_module("motor.analizar", run_name="__main__")
            finally:
                com.conectar, com.entidades, sys.argv = conectar, entidades, argumentos
            archivos = [temporal / (dibujo.stem + "_analisis" + sufijo) for sufijo in (".json", ".png")]
            if not archivos[0].is_file():
                raise ValueError("El motor no generó el informe de análisis.")
            archivos = [ruta for ruta in archivos if ruta.is_file()]
        else:
            archivos = _exportar_computo(doc, dibujo, salida, temporal, avisar)
        archivos = [ruta.replace(salida / ruta.name) for ruta in archivos]
    avisar("Informes listos")
    return {"ok": True, "archivos": [str(ruta) for ruta in archivos], "resumen": consola.getvalue()[:LIMITE_TEXTO]}


def _escribir(fila):
    print(json.dumps(fila, ensure_ascii=False), flush=True)


async def _leer():
    linea = await asyncio.to_thread(sys.stdin.readline)
    if not linea:
        return None
    try:
        return json.loads(linea)
    except ValueError:
        return {}


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modo", choices=("servir", "analizar", "computo"))
    parser.add_argument("dibujo", type=Path)
    parser.add_argument("salida", type=Path)
    parser.add_argument("--motor", type=Path, default=MOTOR)
    parser.add_argument("--tope", type=float, default=TOPE_SEGUNDOS)
    args = parser.parse_args()
    if args.modo != "servir":
        sys.path.insert(0, str(Path.cwd()))
        # El motor captura su consola normal. Los avances usan la salida del protocolo.
        salida_protocolo = sys.stdout

        def progreso(fase):
            print(json.dumps({"fase": fase}, ensure_ascii=False), file=salida_protocolo, flush=True)

        try:
            _escribir(motor_activo(args.modo, args.dibujo, args.salida, progreso, tope=args.tope))
        except Exception as error:
            motivo = str(error)[:LIMITE_TEXTO] if isinstance(error, (OSError, ValueError)) else type(error).__name__
            _escribir(_mensaje(motivo))
        return
    base = args.motor.resolve(strict=True)
    python = base / ".venv" / "Scripts" / "python.exe"
    if not python.is_file() or not 0 < args.tope < float("inf"):
        parser.error("Revisá la ruta del motor de AutoCAD y su tiempo máximo.")
    dibujo, salida = args.dibujo.resolve(strict=True), args.salida.resolve(strict=True)
    entorno = os.environ | {"PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1",
                            "TMP": str(salida), "TEMP": str(salida), "MPLCONFIGDIR": str(salida)}
    entorno.pop("PYTHONPATH", None)

    def comando(nombre):
        return [str(python), "-B", str(Path(__file__).resolve()), nombre, str(dibujo), str(salida),
                "--tope", str(args.tope)]

    asyncio.run(servir(_leer, _escribir, Motor(comando, base, args.tope, entorno=entorno),
                       registrar=lambda fase: registrar_avance(salida, fase)))


if __name__ == "__main__":
    main()
