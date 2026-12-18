"""Conversión DWG dentro del directorio temporal del trabajo."""
import ctypes
import errno
import os
import shutil
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile


class SinConversor(Exception):
    pass


def _sin_red():
    # El filtro se hereda al reemplazar este proceso por dwg2dxf.
    lib = ctypes.CDLL("libseccomp.so.2")
    lib.seccomp_init.restype = ctypes.c_void_p
    contexto = ctypes.c_void_p(lib.seccomp_init(0x7fff0000))  # SCMP_ACT_ALLOW
    if not contexto:
        raise OSError("No se pudo preparar el aislamiento de red")
    for nombre in (b"socket", b"socketpair", b"io_uring_setup"):
        numero = lib.seccomp_syscall_resolve_name(nombre)
        denegar = 0x00050000 | errno.EPERM  # SCMP_ACT_ERRNO
        if numero < 0 or lib.seccomp_rule_add(contexto, denegar, numero, 0):
            raise OSError("No se pudo restringir el acceso a la red")
    if lib.seccomp_load(contexto):
        raise OSError("No se pudo activar el aislamiento de red")


if __name__ != "__main__":
    from app import config
    from app.services import proceso_aislado


def a_dxf(ruta: Path) -> Path:
    """Devuelve un DXF temporal que el llamador elimina después de leerlo."""
    if ruta.stat().st_size > config.DWG_MAX_MB * 1024**2:
        raise ValueError("El plano supera DWG_MAX_MB.")
    programa = shutil.which("dwg2dxf")
    if not programa:
        raise SinConversor("Instalá dwg2dxf para generar la vista del DWG.")
    with NamedTemporaryFile(prefix="gsp-dwg-", suffix=".dxf", delete=False) as temporal:
        salida = Path(temporal.name)
    comando = [programa, "-y", "-o", str(salida), str(ruta)]
    if sys.platform == "linux":
        comando = [sys.executable, "-I", __file__, *comando]
    try:
        proceso_aislado.ejecutar_comando(
            comando, segundos=config.TRABAJO_PESADO_SEGUNDOS, memoria_mb=config.TRABAJO_PESADO_MEMORIA_MB,
        )
        if not salida.is_file() or salida.is_symlink() or not salida.stat().st_size:
            raise ValueError("El conversor no produjo un DXF.")
    except Exception:
        salida.unlink(missing_ok=True)
        raise
    return salida


if __name__ == "__main__":
    _sin_red()
    os.execv(sys.argv[1], sys.argv[1:])
