"""Lanza un conector de prueba con el tope y los registros del spike T-076."""
import asyncio
import json
import os
import sys
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
DATOS = (RAIZ / "data" / "t076").resolve()
PILOTO = RAIZ.parents[1] / "L009" / "etapa3-piloto"
PERFIL_PILOTO = PILOTO / "data" / "piloto-m4" / "conector"
MCP_MODOS = {"servir", "analizar", "computo"}


def dibujo_grande():
    caso = json.loads((DATOS / "grande" / "caso.json").read_text(encoding="utf-8"))
    dibujo = Path(caso["copia"]).resolve(strict=True)
    raiz = (PERFIL_PILOTO.parent / "autocad-t063").resolve(strict=True)
    if dibujo.parent != raiz or dibujo.name != "AutoCAD - PILOTO T063.dwg":
        raise ValueError("El caso grande no señala el DWG de prueba del piloto.")
    return dibujo


def motor_instrumentado():
    salida = Path(sys.argv[3]).resolve(strict=True)
    dibujo = Path(sys.argv[2]).resolve(strict=True)
    interno = dibujo.is_relative_to(DATOS) and salida != DATOS and salida.is_relative_to(DATOS)
    if not interno and (dibujo != dibujo_grande() or salida.parent != dibujo.parent / ".gsp-sesiones"):
        raise ValueError("El motor del spike solo recibe el archivo de ensayo vinculado.")
    sys.path.insert(0, str(RAIZ if interno else PILOTO))
    from conector.conector_gsp.mcp import motor_autocad

    motor_autocad.__file__ = __file__
    clase_motor = motor_autocad.Motor

    async def iniciar(*comando, **opciones):
        with (salida / "motor-stderr.log").open("ab") as registro:
            return await asyncio.create_subprocess_exec(*comando, **(opciones | {"stderr": registro}))

    def con_stderr(comando, cwd, limite, *, entorno):
        return clase_motor(comando, cwd, limite, entorno=entorno, iniciar=iniciar)

    motor_autocad.Motor = con_stderr
    motor_autocad.main()


def conector_instrumentado(usar_piloto):
    sys.path.insert(0, str(PILOTO if usar_piloto else RAIZ))
    from conector.conector_gsp import __main__ as conector, sesion
    from conector.conector_gsp.mcp import motor_autocad

    ruta = (PERFIL_PILOTO if usar_piloto else DATOS / "conector").resolve(strict=True)
    config = conector.ConfigLocal(ruta).leer()
    if config is None or not config.carpetas:
        raise ValueError("Vinculá el perfil aislado del spike.")
    diagnostico = DATOS / "diagnostico"
    diagnostico.mkdir(exist_ok=True)
    if usar_piloto:
        if config.servidor.rstrip("/") != "http://127.0.0.1:18363":
            raise ValueError("El perfil del piloto debe señalar el gestor local de prueba.")
        raiz = dibujo_grande().parent
        configurar = conector.configurar
        destino_logs = conector.ConfigLocal(diagnostico)

        class ConfigMedida(conector.ConfigLocal):
            def leer(self):
                configuracion = super().leer()
                return replace(configuracion, carpetas={"PR-2026-002": str(raiz)}) if configuracion else None

        conector.ConfigLocal = ConfigMedida
        conector.configurar = lambda _local, consola=False: configurar(destino_logs, consola)
    elif any(not Path(carpeta).resolve().is_relative_to(DATOS) for carpeta in config.carpetas.values()):
        raise ValueError("El perfil debe vincular únicamente carpetas de data/t076.")

    class AppServerMedido(sesion.AppServer):
        async def siguiente(self):
            mensaje = await super().siguiente()
            if mensaje.get("method") == "turn/completed":
                turno = (mensaje.get("params") or {}).get("turn") or {}
                with (diagnostico / "turnos.jsonl").open("a", encoding="utf-8") as registro:
                    registro.write(json.dumps({"estado": turno.get("status"), "error": turno.get("error")},
                                              ensure_ascii=False) + "\n")
            return mensaje

    os.environ["GSP_AUTOCAD_TOPE"] = "1800"
    motor_autocad.__file__ = __file__
    sesion.AppServer = AppServerMedido
    return conector.main(["--datos", str(ruta), "--consola"])


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in MCP_MODOS:
        motor_instrumentado()
    else:
        if sys.argv[1:] not in ([], ["--piloto"]):
            raise SystemExit("Usá conector_medicion.py [--piloto].")
        raise SystemExit(conector_instrumentado(sys.argv[1:] == ["--piloto"]))
