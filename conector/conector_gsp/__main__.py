"""Vinculación, consola y bandeja del conector."""
import argparse
import asyncio
import socket
import sys
from pathlib import Path

from . import bandeja
from .canal import Canal
from .capacidades import detectar
from .config import ConfigLocal, directorio_local
from .credenciales import CredencialesWindows
from .registro import configurar
from .vinculacion import ErrorVinculacion, vincular


def main(argv=None):
    p = argparse.ArgumentParser(prog="conector_gsp", description="Conector local del gestor de proyectos")
    p.add_argument("--datos", type=Path, default=directorio_local(), help="Carpeta de configuración y registro")
    p.add_argument("--consola", action="store_true", help="Mantiene el canal en la consola sin abrir la bandeja")
    acciones = p.add_subparsers(dest="accion")
    v = acciones.add_parser("vincular", help="Vincula el equipo con un código de Mis dispositivos")
    v.add_argument("codigo")
    v.add_argument("--servidor", required=True)
    v.add_argument("--nombre", default=socket.gethostname())
    args = p.parse_args(argv)

    local = ConfigLocal(args.datos)
    credenciales = CredencialesWindows()
    try:
        log = configurar(local, consola=args.consola)
        if args.accion == "vincular":
            vincular(local, credenciales, args.codigo, args.servidor, args.nombre)
            log.info("Equipo vinculado y verificado con el gestor.")
            print("Equipo vinculado. Iniciá el conector para mantener la conexión.")
            return 0
        config = local.leer()
        canal = Canal(config, credenciales, lambda: detectar(local), log=log)
        if args.consola:
            asyncio.run(canal.ejecutar())
        else:
            bandeja.iniciar(canal, local.log)
    except (ErrorVinculacion, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    except Exception as error:
        print(f"El conector falló ({type(error).__name__}).", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
