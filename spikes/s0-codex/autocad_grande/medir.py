"""Mide AutoCAD sobre copias que el operador abre y cierra manualmente."""
import argparse
import ctypes
import hashlib
import json
import os
import shutil
import sys
from contextlib import ExitStack
from ctypes import wintypes
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

RAIZ = Path(__file__).resolve().parents[3]
DATOS = RAIZ / "data" / "t076"
MOTOR = Path("D:/APLICACIONES/AUTOCAD-PYTHON")


class MemoriaProceso(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD), ("fallos", wintypes.DWORD),
        *((nombre, ctypes.c_size_t) for nombre in (
            "pico", "actual", "cuota_pico_paginada", "cuota_paginada",
            "cuota_pico_no_paginada", "cuota_no_paginada", "pagina", "pagina_pico",
        )),
    ]


def pico_python():
    proceso = ctypes.windll.kernel32.GetCurrentProcess
    proceso.restype = wintypes.HANDLE
    consultar = ctypes.windll.psapi.GetProcessMemoryInfo
    consultar.argtypes = [wintypes.HANDLE, ctypes.POINTER(MemoriaProceso), wintypes.DWORD]
    consultar.restype = wintypes.BOOL
    memoria = MemoriaProceso()
    memoria.cb = ctypes.sizeof(memoria)
    if not consultar(proceso(), ctypes.byref(memoria), memoria.cb):
        raise ctypes.WinError()
    return memoria.pico


def sha256(ruta):
    with ruta.open("rb") as archivo:
        return hashlib.file_digest(archivo, "sha256").hexdigest()


def registrar(carpeta, etapa, **datos):
    registro = {"etapa": etapa, "reloj_s": perf_counter(), "pico_memoria_python_bytes": pico_python(), **datos}
    with (carpeta / "mediciones.jsonl").open("a", encoding="utf-8") as archivo:
        archivo.write(json.dumps(registro, ensure_ascii=False) + "\n")


def huellas(carpeta, etapa, fuente, copia):
    resultado = {"fuente": sha256(fuente) if fuente else None, "copia": sha256(copia)}
    registrar(carpeta, etapa, **resultado)
    return resultado


def registrar_caso(carpeta, copia, fuente, etapa, *, verificar_igualdad=False):
    inicial = huellas(carpeta, etapa, fuente, copia)
    if verificar_igualdad and inicial["fuente"] != inicial["copia"]:
        raise ValueError("La copia inicial difiere de su referencia.")
    (carpeta / "caso.json").write_text(
        json.dumps({"copia": str(copia), "fuente": str(fuente) if fuente else None,
                    "sha256": inicial["fuente"]}),
        encoding="utf-8",
    )
    print(copia)


def preparar(carpeta, fuente):
    if fuente.suffix.lower() != ".dwg" or not fuente.is_file():
        raise ValueError("Elegí un DWG de referencia.")
    carpeta.mkdir(parents=True, exist_ok=False)
    copia = carpeta / "copia T076.dwg"
    shutil.copyfile(fuente, copia)
    registrar_caso(carpeta, copia, fuente, "copia recién creada", verificar_igualdad=True)


def registrar_copia(carpeta, copia, fuente):
    if copia.suffix.lower() != ".dwg" or not copia.is_file():
        raise ValueError("Indicá el DWG de ensayo autorizado.")
    if fuente is not None and (not fuente.is_file() or copia.samefile(fuente)):
        raise ValueError("La referencia de huella tiene que ser otro archivo.")
    carpeta.mkdir(parents=True, exist_ok=False)
    registrar_caso(carpeta, copia, fuente, "archivo de ensayo existente")


def verificar_abierta(adaptador, copia):
    documento = adaptador._documento()
    if Path(documento.FullName).resolve(strict=True) != copia:
        raise ValueError("Abrí la copia de este caso y dejala activa.")
    return documento


def verificar_cerrada(copia):
    import pywintypes
    from win32com.client import GetActiveObject

    try:
        aplicacion = GetActiveObject("AutoCAD.Application")
    except pywintypes.com_error as error:
        if error.hresult != -2147221021:
            raise
        return
    if any(Path(doc.FullName).resolve() == copia for doc in aplicacion.Documents if doc.FullName):
        raise ValueError("Cerrá la copia de este caso sin guardar.")


def medir_funcion(carpeta, nombre, funcion):
    def medida(*args, **kwargs):
        registrar(carpeta, nombre, evento="inicio")
        inicio = perf_counter()
        try:
            resultado = funcion(*args, **kwargs)
            if nombre == "detectar_unidad":
                documento, extension, declarada, cotas = args[:4]
                unidad, aviso = resultado
                registrar(carpeta, "decisión de unidades", INSUNITS=documento.GetVariable("INSUNITS"),
                          extension=extension, declarada=declarada, cotas=cotas, unidad=unidad, aviso=aviso)
            return resultado
        finally:
            registrar(carpeta, nombre, evento="fin", duracion_s=perf_counter() - inicio)
    return medida


def analizar(carpeta, fuente, copia):
    from conector.conector_gsp.mcp import motor_autocad as adaptador

    doc = verificar_abierta(adaptador, copia)
    registrar(carpeta, "preflight COM", entidades=doc.ModelSpace.Count)
    huellas(carpeta, "antes de analizar", fuente, copia)
    salida = carpeta / "salida"
    salida.mkdir(exist_ok=False)
    os.environ.update(TMP=str(salida), TEMP=str(salida), MPLCONFIGDIR=str(salida), PYTHONDONTWRITEBYTECODE="1")

    def ejecutar_modulo(nombre, run_name):
        if nombre != "motor.analizar" or run_name != "__main__":
            raise ValueError("El adaptador no llamó al análisis esperado.")
        from motor import analizar as analizador

        with ExitStack() as cambios:
            for etapa in ("leer", "agrupar", "detectar_unidad", "muros_de_segmentos", "a_json", "imagen"):
                cambios.enter_context(patch.object(
                    analizador, etapa, medir_funcion(carpeta, etapa, getattr(analizador, etapa)),
                ))
            cambios.enter_context(patch.object(
                analizador.com, "entidades", medir_funcion(carpeta, "seleccionar entidades COM", analizador.com.entidades),
            ))
            analizador.main()

    try:
        inicio = perf_counter()
        with patch.object(adaptador.runpy, "run_module", ejecutar_modulo):
            adaptador.motor_activo("analizar", copia, salida, lambda fase: registrar(carpeta, fase))
        registrar(carpeta, "análisis terminado", duracion_s=perf_counter() - inicio)
    finally:
        huellas(carpeta, "después de analizar", fuente, copia)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("etapa", choices=("preparar", "registrar-copia", "verificar", "analizar", "cerrar"))
    parser.add_argument("caso", help="Nombre de carpeta de prueba dentro de data/t076")
    parser.add_argument("--fuente", type=Path)
    parser.add_argument("--copia", type=Path)
    parser.add_argument("--guardado", action="store_true", help="Registrá el cierre con guardado indicado por Leo.")
    args = parser.parse_args()
    if Path(args.caso).name != args.caso or args.caso in {"", ".", ".."}:
        parser.error("Indicá un nombre simple para el caso.")
    carpeta = (DATOS / args.caso).resolve()
    if not carpeta.is_relative_to(DATOS.resolve()) or carpeta == DATOS.resolve():
        parser.error("El caso debe permanecer dentro de data/t076.")
    sys.path[:0] = [str(RAIZ), str(MOTOR)]
    if args.etapa == "preparar":
        if args.fuente is None:
            parser.error("Indicá la fuente que Leo eligió.")
        preparar(carpeta, args.fuente.resolve(strict=True))
        return
    if args.etapa == "registrar-copia":
        if args.copia is None:
            parser.error("Indicá el archivo de ensayo que Leo autorizó.")
        fuente = args.fuente.resolve(strict=True) if args.fuente else None
        registrar_copia(carpeta, args.copia.resolve(strict=True), fuente)
        return
    caso = json.loads((carpeta / "caso.json").read_text(encoding="utf-8"))
    fuente = Path(caso["fuente"]).resolve(strict=True) if caso["fuente"] else None
    copia = Path(caso.get("copia", carpeta / "copia T076.dwg"))
    if copia.resolve(strict=True) != copia or (fuente and (copia.samefile(fuente) or sha256(fuente) != caso["sha256"])):
        raise ValueError("La copia o la fuente difiere del caso preparado.")
    if args.etapa == "cerrar":
        verificar_cerrada(copia)
        huellas(carpeta, "cerrada con guardado" if args.guardado else "cerrada sin guardar", fuente, copia)
    elif args.etapa == "verificar":
        from conector.conector_gsp.mcp import motor_autocad as adaptador

        huellas(carpeta, "abierta antes de COM", fuente, copia)
        doc = verificar_abierta(adaptador, copia)
        registrar(carpeta, "COM verificado", entidades=doc.ModelSpace.Count, INSUNITS=doc.GetVariable("INSUNITS"))
        huellas(carpeta, "abierta después de COM", fuente, copia)
    else:
        analizar(carpeta, fuente, copia)


if __name__ == "__main__":
    main()
