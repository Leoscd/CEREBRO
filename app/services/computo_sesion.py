"""Lee cantidades desde la versión subida por una sesión de trabajo."""

import json
from decimal import Decimal
from io import BytesIO
from itertools import islice
from pathlib import Path
from zipfile import BadZipFile

from fastapi import HTTPException
from jsonschema import Draft7Validator
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from app.permisos import archivos_visibles_sql, obtener_proyecto
from app.services import almacen, excel, sesiones

_ESQUEMA = Path(__file__).resolve().parents[1] / "sesiones" / "esquema_computo.json"
_FORMATO = json.loads(_ESQUEMA.read_text(encoding="utf-8"))
_VALIDADOR = Draft7Validator(_FORMATO)
_MAX_FILAS = _FORMATO["properties"]["elementos"]["maxItems"]
_MAX_BYTES = 4 * 1024 * 1024
_MAX_AVISOS = 20
_MAX_TEXTO_AVISO = 300
_COLUMNAS = ("Rubro", "Ítem", "Unidad", "Neto", "Desperdicio", "Con desperdicio")


def _constante_invalida(_valor):
    raise ValueError("La cantidad debe ser finita.")


def _revit(contenido):
    try:
        datos = json.loads(contenido.decode("utf-8-sig"), parse_float=Decimal, parse_int=Decimal,
                           parse_constant=_constante_invalida)
    except (ValueError, RecursionError, ArithmeticError) as error:
        raise HTTPException(422, "El JSON de cómputo es inválido.") from error
    error = next(_VALIDADOR.iter_errors(datos), None)
    if error:
        campo = ".".join(map(str, error.absolute_path)) or "raíz"
        raise HTTPException(422, f"El JSON de cómputo no respeta el esquema ({campo}).")
    return [
        {"rubro": f["rubro"].strip(), "item": f["item"].strip(), "unidad": f["unidad"].strip(),
         "cantidad": f["cantidad"], "origen": "revit"}
        for f in datos["elementos"]
    ]


def _avisos_resumen(filas):
    avisos = []
    for _, fila in islice(filas, _MAX_FILAS):
        if fila and isinstance(fila[0], str):
            aviso = fila[0].replace("\x00", "").strip()
            if aviso:
                avisos.append(aviso[:_MAX_TEXTO_AVISO])
                if len(avisos) == _MAX_AVISOS:
                    break
    return avisos


def _inicio_avisos(fila):
    return bool(fila and fila[0] == "Avisos" and all(c in (None, "") for c in fila[1:]))


def _filas_resumen(hoja):
    hoja.reset_dimensions()
    filas = enumerate(hoja.values, 1)
    for _, encabezado in islice(filas, 4):
        if encabezado[:6] == _COLUMNAS and all(c is None for c in encabezado[6:]):
            break
    else:
        raise HTTPException(422, "Las columnas de Resumen no coinciden con el cómputo de AutoCAD.")

    resultado = []
    for numero, fila in filas:
        if numero > _MAX_FILAS + 4:
            raise HTTPException(413, f"El Resumen supera el límite de {_MAX_FILAS} filas.")
        if all(c in (None, "") for c in fila):
            continue
        if _inicio_avisos(fila):
            return resultado, _avisos_resumen(filas)
        if fila[0] in ("Total hormigón", "Total excavación") and all(
            c in (None, "") for c in (*fila[1:2], *fila[4:])
        ):
            # Las filas de totales no forman parte del cómputo importable.
            for _, resto in islice(filas, _MAX_FILAS):
                if _inicio_avisos(resto):
                    return resultado, _avisos_resumen(filas)
            break
        if len(fila) < 6 or any(c is not None for c in fila[6:]):
            raise HTTPException(422, f"Revisá las columnas en Resumen, fila {numero}.")
        rubro, item, unidad, _, _, valor = fila[:6]
        if not all(isinstance(c, str) and c.strip() and "\x00" not in c for c in (rubro, item, unidad)):
            raise HTTPException(422, f"Falta rubro, ítem o unidad válidos en Resumen, fila {numero}.")
        cantidad = Decimal(str(valor)) if type(valor) in (int, float) else None
        if cantidad is None or not cantidad.is_finite() or cantidad < 0:
            raise HTTPException(422, f"Cantidad con desperdicio inválida en Resumen, fila {numero}.")
        resultado.append({"rubro": rubro.strip(), "item": item.strip(), "unidad": unidad.strip(),
                          "cantidad": cantidad, "origen": "autocad"})
    return resultado, []


def _autocad(contenido):
    try:
        excel._validar_paquete(contenido)
        libro = load_workbook(BytesIO(contenido), read_only=True, data_only=True, keep_links=False)
        try:
            if "Resumen" not in libro.sheetnames:
                raise HTTPException(422, 'La planilla de cómputo debe tener una hoja "Resumen".')
            return _filas_resumen(libro["Resumen"])
        finally:
            libro.close()
    except excel.ExcelInvalido as error:
        raise HTTPException(413 if error.estado == 413 else 422, str(error)) from error
    except (BadZipFile, InvalidFileException, OSError, SyntaxError, KeyError, IndexError,
            ValueError, RuntimeError, ArithmeticError) as error:
        raise HTTPException(422, "No se pudo leer la planilla de cómputo.") from error


def leer(db, usuario, proyecto, sesion_id):
    """Devuelve el cómputo y su versión, dentro del alcance del panel de sesiones."""
    try:
        visible = obtener_proyecto(db, usuario, proyecto["codigo"])
    except HTTPException as error:
        raise HTTPException(404, "Sesión no encontrada.") from error
    if visible["id"] != proyecto["id"]:
        raise HTTPException(404, "Sesión no encontrada.")
    sesion = sesiones.del_usuario(db, usuario, visible, sesion_id)
    if sesion["estado"] != "terminada":
        raise HTTPException(409, "La sesión todavía no está terminada.")

    condicion, parametros = archivos_visibles_sql(usuario)
    salidas = db.execute(
        f"""SELECT s.archivo_id,s.version_id,s.ruta,v.sha256,v.tamano_bytes
              FROM sesion_archivos s
              JOIN archivos a ON (a.empresa_id,a.proyecto_id,a.id)=(s.empresa_id,s.proyecto_id,s.archivo_id)
              JOIN versiones_archivo v ON (v.empresa_id,v.archivo_id,v.id)=(s.empresa_id,s.archivo_id,s.version_id)
             WHERE (s.empresa_id,s.proyecto_id,s.sesion_id)=(%s,%s,%s) AND {condicion}
               AND s.ruta ~* '(^|/)computo[.]json$|_computo[.]xlsx$'
             LIMIT 2""",
        (usuario["empresa_id"], visible["id"], sesion_id, *parametros),
    ).fetchall()
    if not salidas:
        raise HTTPException(404, "La sesión no tiene un archivo de cómputo.")
    if len(salidas) != 1:
        raise HTTPException(422, "La sesión tiene más de un archivo de cómputo.")
    salida = salidas[0]
    if salida["tamano_bytes"] > _MAX_BYTES:
        raise HTTPException(413, "El archivo de cómputo supera los 4 MB.")
    try:
        with almacen.ruta(salida["sha256"]).open("rb") as archivo:
            contenido = archivo.read(_MAX_BYTES + 1)
    except OSError as error:
        raise HTTPException(404, "La versión del archivo de cómputo no está disponible.") from error
    if len(contenido) > _MAX_BYTES:
        raise HTTPException(413, "El archivo de cómputo supera los 4 MB.")
    nombre = salida["ruta"].rsplit("/", 1)[-1]
    filas, avisos = (_revit(contenido), []) if nombre.lower() == "computo.json" else _autocad(contenido)
    return {"filas": filas, "avisos": avisos,
            "archivo": {"archivo_id": salida["archivo_id"], "version_id": salida["version_id"], "nombre": nombre}}
