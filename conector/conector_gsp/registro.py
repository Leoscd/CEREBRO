"""Registro local rotativo. Los módulos registran eventos sin tokens ni tramas."""
import logging
from logging.handlers import RotatingFileHandler


def configurar(local, consola=False):
    local.ruta.mkdir(parents=True, exist_ok=True)
    log = logging.getLogger(f"gsp-conector.{local.log.resolve()}")
    log.setLevel(logging.INFO)
    log.propagate = False
    for anterior in tuple(log.handlers):
        log.removeHandler(anterior)
        anterior.close()
    formato = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    archivo = RotatingFileHandler(local.log, maxBytes=256 * 1024, backupCount=3, encoding="utf-8")
    archivo.setFormatter(formato)
    log.addHandler(archivo)
    if consola:
        terminal = logging.StreamHandler()
        terminal.setFormatter(formato)
        log.addHandler(terminal)
    return log
