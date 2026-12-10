"""Lanza un conector de prueba con el tope y los registros del spike T-076."""
import asyncio
import json
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
DATOS = (RAIZ / "data" / "t076").resolve()
MCP_MODOS = {"servir", "analizar", "computo"}
sys.path.insert(0, str(RAIZ))

from conector.conector_gsp.mcp import motor_autocad  # noqa: E402


def motor_instrumentado():
    salida = Path(sys.argv[3]).resolve(strict=True)
    dibujo = Path(sys.argv[2]).resolve(strict=True)
    if salida == DATOS or not salida.is_relative_to(DATOS) or not dibujo.is_relative_to(DATOS):
        raise ValueError("El motor del spike solo recibe copias de data/t076.")
    motor_autocad.__file__ = __file__
    clase_motor = motor_autocad.Motor

    async def iniciar(*comando, **opciones):
        with (salida / "motor-stderr.log").open("ab") as registro:
            return await asyncio.create_subprocess_exec(*comando, **(opciones | {"stderr": registro}))

    def con_stderr(comando, cwd, limite, *, entorno):
        return clase_motor(comando, cwd, limite, entorno=entorno, iniciar=iniciar)

    motor_autocad.Motor = con_stderr
    motor_autocad.main()


def conector_instrumentado():
    from conector.conector_gsp import __main__ as conector, sesion

    ruta = (DATOS / "conector").resolve(strict=True)
    config = conector.ConfigLocal(ruta).leer()
    if config is None or not config.carpetas:
        raise ValueError("Vinculá el perfil aislado del spike.")
    if any(not Path(carpeta).resolve().is_relative_to(DATOS) for carpeta in config.carpetas.values()):
        raise ValueError("El perfil debe vincular únicamente carpetas de data/t076.")

    class AppServerMedido(sesion.AppServer):
        async def siguiente(self):
            mensaje = await super().siguiente()
            if mensaje.get("method") == "turn/completed":
                turno = (mensaje.get("params") or {}).get("turn") or {}
                with (ruta / "turnos.jsonl").open("a", encoding="utf-8") as registro:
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
        raise SystemExit(conector_instrumentado())
