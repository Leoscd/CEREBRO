"""Vinculación, consola y bandeja del conector."""
import argparse
import asyncio
import socket
import subprocess
import sys
from pathlib import Path

from . import bandeja
from .canal import Canal
from .capacidades import detectar
from .codex_app_server import binario_codex, entorno_aislado
from .config import ConfigLocal, directorio_local
from .credenciales import CredencialesWindows
from .registro import configurar
from .seguridad import instalar_hook
from .sesion import Orquestador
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
    autenticar = acciones.add_parser("login", help="Inicia sesión en el perfil aislado de Codex")
    autenticar.add_argument("--revisar-controles", action="store_true", help="Abre Codex aislado para usar /hooks")
    carpeta = acciones.add_parser("carpeta", help="Vincula una carpeta de prueba desde la consola")
    carpeta.add_argument("codigo")
    carpeta.add_argument("ruta", type=Path)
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
        if args.accion == "login":
            codex = binario_codex()
            if codex is None:
                raise ValueError("Instalá Codex antes de iniciar sesión.")
            casa = local.ruta / "codex-home"
            entorno = entorno_aislado(casa)
            instalar_hook(casa.resolve())
            comando = [codex] if args.revisar_controles else [codex, "login"]
            return subprocess.run(comando, cwd=local.ruta, env=entorno).returncode
        if args.accion == "carpeta":
            local.vincular_carpeta(args.codigo, args.ruta)
            print("Carpeta vinculada.")
            return 0
        config = local.leer()
        orquestador = Orquestador(local, credenciales, log)
        canal = Canal(config, credenciales, lambda: detectar(local), log=log, despachar=orquestador.despachar,
                      al_conectar=orquestador.al_conectar, al_desconectar=orquestador.desconectar)
        if args.consola:
            asyncio.run(canal.ejecutar())
        else:
            bandeja.iniciar(canal, local.log, elegir_carpeta=local.vincular_carpeta)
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
