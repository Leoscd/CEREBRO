"""Procesa trabajos de Postgres. Uso: python -m app.worker [--una-vez]."""
import argparse
import logging
import os
import signal
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

from fastapi import HTTPException
from psycopg import Connection
from psycopg.types.json import Jsonb

from app import config
from app.db import abrir_pool, cerrar_pool
from app.services import almacen, clima, dwg, embeddings, gotenberg, jobs, pdf_parte, proceso_aislado, texto, transcripcion

from app.services.redes import carrusel

log = logging.getLogger(__name__)
_UMBRAL_FRAG = 20 * 1024**2

_FIRMAS = (
    (b"%PDF-", "application/pdf"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"PK\x03\x04", "application/zip"),
    (b"PK\x05\x06", "application/zip"),
)


def analizar_archivo(db: Connection, empresa_id: int, payload: dict) -> None:
    version_id = payload["version_id"]
    version = db.execute(
        "SELECT sha256 FROM versiones_archivo WHERE empresa_id = %s AND id = %s",
        (empresa_id, version_id),
    ).fetchone()
    if version is None:
        raise ValueError("Versión no encontrada")
    with almacen.ruta(version["sha256"]).open("rb") as blob:
        cabecera = blob.read(12)
        tamano = os.fstat(blob.fileno()).st_size
    # DOCX, XLSX y PPTX comparten la firma ZIP; la cabecera confirma el contenedor.
    mime = next((tipo for firma, tipo in _FIRMAS if cabecera.startswith(firma)), "application/octet-stream")
    db.execute(
        """UPDATE versiones_archivo
              SET derivados = jsonb_set(derivados, '{meta}', coalesce(derivados->'meta', '{}'::jsonb) || %s)
            WHERE empresa_id = %s AND id = %s""",
        (Jsonb({"mime_real": mime, "tamano": tamano}), empresa_id, version_id),
    )


def _version_vigente(db, empresa_id, version_id):
    return db.execute(
        """SELECT v.sha256, v.derivados, a.nombre, a.id, a.proyecto_id
             FROM versiones_archivo v JOIN archivos a ON a.empresa_id = v.empresa_id AND a.id = v.archivo_id
            WHERE v.empresa_id = %s AND v.id = %s AND a.version_actual_id = v.id""",
        (empresa_id, version_id),
    ).fetchone()


def _guardar_derivados(db, empresa_id, version_id, datos):
    db.execute("UPDATE versiones_archivo SET derivados=derivados || %s WHERE empresa_id=%s AND id=%s",
               (Jsonb(datos), empresa_id, version_id))


def vista_pdf(db, empresa_id, payload):
    version_id = payload["version_id"]
    archivo = _version_vigente(db, empresa_id, version_id)
    if not archivo or archivo["derivados"].get("pdf"):
        return
    try:
        pdf = gotenberg.a_pdf(almacen.ruta(archivo["sha256"]), archivo["nombre"])
    except gotenberg.SinConversor:
        _guardar_derivados(db, empresa_id, version_id, {"vista": "sin_conversor"})
        return
    sha, tamano = almacen.guardar(BytesIO(pdf), validar=texto.es_pdf)
    _guardar_derivados(db, empresa_id, version_id, {"pdf": {"sha256": sha, "tamano": tamano}, "vista": "lista"})
    jobs.encolar(db, empresa_id, "archivo.indexar", payload)


def indexar_archivo(db: Connection, empresa_id: int, payload: dict) -> None:
    version_id = payload["version_id"]
    archivo = _version_vigente(db, empresa_id, version_id)
    if archivo is None:
        return
    origen = archivo["derivados"].get("pdf", archivo)
    fragmentos = list(texto.fragmentos_pdf(almacen.ruta(origen["sha256"])))
    _reemplazar_chunks(db, empresa_id, archivo, version_id, fragmentos)


def _reemplazar_chunks(db, empresa_id, archivo, version_id, fragmentos):
    # La versión puede haber cambiado mientras se extraía el texto.
    vigente = db.execute(
        """SELECT 1 FROM archivos WHERE empresa_id = %s AND proyecto_id = %s AND id = %s AND version_actual_id = %s
           FOR UPDATE""",
        (empresa_id, archivo["proyecto_id"], archivo["id"], version_id),
    ).fetchone()
    if vigente is None:
        return False
    db.execute(
        """DELETE FROM chunks WHERE empresa_id = %s AND proyecto_id = %s AND version_id IN (
               SELECT id FROM versiones_archivo WHERE empresa_id = %s AND archivo_id = %s
           )""",
        (empresa_id, archivo["proyecto_id"], empresa_id, archivo["id"]),
    )
    with db.cursor() as cursor:
        cursor.executemany(
            """INSERT INTO chunks (empresa_id, proyecto_id, version_id, pagina, orden, texto)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            [(empresa_id, archivo["proyecto_id"], version_id, *fragmento) for fragmento in fragmentos],
        )
    db.execute(
        """UPDATE versiones_archivo SET derivados = derivados || %s WHERE empresa_id = %s AND id = %s""",
        (Jsonb({"texto": "indexado" if fragmentos else "sin_texto"}), empresa_id, version_id),
    )
    if fragmentos:
        jobs.encolar(db, empresa_id, "chunks.embeber", {"version_id": version_id})
    return True


def _guardar_meta(db, empresa_id, version_id, meta):
    db.execute(
        """UPDATE versiones_archivo SET derivados=jsonb_set(derivados, '{meta}',
                    coalesce(derivados->'meta','{}'::jsonb) || %s) WHERE empresa_id=%s AND id=%s""",
        (Jsonb(meta), empresa_id, version_id),
    )


def _extraer_dxf(ruta):
    from app.services import dxf
    doc = dxf.leer(ruta)
    return dxf.capas(doc), list(dxf.textos(doc)), dxf.svg(doc), dxf.unidades(doc)


def _trabajo_pesado(funcion, ruta):
    return proceso_aislado.ejecutar(funcion, ruta, segundos=config.TRABAJO_PESADO_SEGUNDOS,
                                    memoria_mb=config.TRABAJO_PESADO_MEMORIA_MB)


def _marcar_error_pesado(db, empresa_id, version_id, clave, error):
    motivo = str(error) if isinstance(error, proceso_aislado.TrabajoAbortado) else "error de lectura"
    log.warning("Versión %s, %s: %s", version_id, clave, motivo)
    _guardar_derivados(db, empresa_id, version_id, {clave: "error"})


def procesar_dwg(db, empresa_id, payload):
    procesar_dxf(db, empresa_id, payload, convertir=True)


def procesar_dxf(db, empresa_id, payload, *, convertir=False):
    version_id = payload["version_id"]
    archivo = _version_vigente(db, empresa_id, version_id)
    if not archivo or archivo["derivados"].get("svg"):
        return
    try:
        origen = almacen.ruta(archivo["sha256"])
        derivados = {}
        if convertir:
            ruta = dwg.a_dxf(origen)
            try:
                capas, entradas, dibujo, unidades = _trabajo_pesado(_extraer_dxf, ruta)
                with ruta.open("rb") as plano:
                    sha, tamano = almacen.guardar(plano)
                derivados["dxf"] = {"sha256": sha, "tamano": tamano}
            finally:
                ruta.unlink(missing_ok=True)
        else:
            capas, entradas, dibujo, unidades = _trabajo_pesado(_extraer_dxf, origen)
    except dwg.SinConversor as error:
        log.warning("%s", error)
        _guardar_derivados(db, empresa_id, version_id, {"vista": "sin_conversor"})
        return
    except (OSError, ValueError, HTTPException, proceso_aislado.TrabajoAbortado, proceso_aislado.ErrorDelTrabajo) as error:
        _marcar_error_pesado(db, empresa_id, version_id, "vista", error)
        return
    meta = {"capas": capas, "cantidad_textos": len(entradas), "unidades": unidades}
    contenido = "\n".join(f"Capa {capa}: {valor}" for capa, valor in entradas)
    if convertir:
        contenido += "\n" + "\n".join(capa["nombre"] for capa in capas)
    fragmentos = [(1, i, s) for i, s in enumerate(texto._partir(contenido))]
    if _reemplazar_chunks(db, empresa_id, archivo, version_id, fragmentos):
        sha, tamano = almacen.guardar(BytesIO(dibujo))
        _guardar_meta(db, empresa_id, version_id, {"dxf": meta})
        derivados.update(svg={"sha256": sha, "tamano": tamano}, vista="lista")
        _guardar_derivados(db, empresa_id, version_id, derivados)


def _convertir_ifc_a_frag(origen, salida):
    conversor = Path(__file__).resolve().parents[1] / "frontend-vendor" / "convertir-ifc.mjs"
    proceso_aislado.ejecutar_comando(
        ["node", "--disable-wasm-trap-handler", "--max-old-space-size=512", str(conversor), str(origen), str(salida)],
        segundos=config.TRABAJO_PESADO_SEGUNDOS, memoria_mb=config.TRABAJO_PESADO_MEMORIA_MB,
    )


def _generar_frag(origen):
    if origen.stat().st_size <= _UMBRAL_FRAG:
        return {}
    with TemporaryDirectory(prefix="gsp-frag-") as carpeta:
        salida = Path(carpeta) / "modelo.frag"
        try:
            _convertir_ifc_a_frag(origen, salida)
            with salida.open("rb") as fragmento:
                sha, tamano = almacen.guardar(fragmento, validar=lambda ruta: ruta.stat().st_size > 0)
        except (OSError, proceso_aislado.TrabajoAbortado, proceso_aislado.ErrorDelTrabajo, HTTPException):
            log.warning("No se pudo preparar el fragmento IFC; queda disponible el archivo fuente.")
            return {"vista_frag": "error"}
    return {"frag": {"sha256": sha, "tamano": tamano}, "vista_frag": "lista"}


def procesar_ifc(db, empresa_id, payload):
    from app.services import ifc

    version_id = payload["version_id"]
    archivo = _version_vigente(db, empresa_id, version_id)
    if not archivo or archivo["derivados"].get("vista_ifc") == "lista":
        return
    origen = almacen.ruta(archivo["sha256"])
    try:
        datos = _trabajo_pesado(ifc.resumen, origen)
    except (proceso_aislado.TrabajoAbortado, proceso_aislado.ErrorDelTrabajo) as error:
        _marcar_error_pesado(db, empresa_id, version_id, "vista_ifc", error)
        return
    contenido = "\n".join(ifc.frases(datos))
    fragmentos = [(1, i, s) for i, s in enumerate(texto._partir(contenido))]
    derivados = _generar_frag(origen)
    if _reemplazar_chunks(db, empresa_id, archivo, version_id, fragmentos):
        _guardar_meta(db, empresa_id, version_id, {"ifc": datos})
        _guardar_derivados(db, empresa_id, version_id, {"vista_ifc": "lista", **derivados})


def embeber_chunks(db: Connection, empresa_id: int, payload: dict) -> None:
    if "biblioteca_id" in payload:
        filas = db.execute(
            """SELECT id, texto FROM chunks WHERE empresa_id = %s AND biblioteca_id = %s AND embedding IS NULL
               ORDER BY id""",
            (empresa_id, payload["biblioteca_id"]),
        ).fetchall()
    else:
        filas = db.execute(
            """SELECT c.id, c.texto FROM chunks c
             JOIN archivos a ON a.empresa_id = c.empresa_id AND a.proyecto_id = c.proyecto_id
                            AND a.version_actual_id = c.version_id
            WHERE c.empresa_id = %s AND c.version_id = %s AND c.embedding IS NULL
            ORDER BY c.id""",
            (empresa_id, payload["version_id"]),
        ).fetchall()
    vectores = embeddings.embeber([fila["texto"] for fila in filas])
    with db.cursor() as cursor:
        cursor.executemany(
            """UPDATE chunks SET embedding = %s::vector
                WHERE empresa_id = %s AND id = %s AND embedding IS NULL""",
            [(embeddings.vector_sql(vector), empresa_id, fila["id"]) for fila, vector in zip(filas, vectores, strict=True)],
        )


def indexar_biblioteca(db: Connection, empresa_id: int, payload: dict) -> None:
    documento_id = payload["biblioteca_id"]
    fila = db.execute(
        "SELECT sha256 FROM biblioteca_documentos WHERE empresa_id = %s AND id = %s",
        (empresa_id, documento_id),
    ).fetchone()
    if fila is None:
        return
    fragmentos = list(texto.fragmentos_pdf(almacen.ruta(fila["sha256"])))
    db.execute("DELETE FROM chunks WHERE empresa_id = %s AND biblioteca_id = %s", (empresa_id, documento_id))
    with db.cursor() as cursor:
        cursor.executemany(
            """INSERT INTO chunks (empresa_id, biblioteca_id, pagina, orden, texto)
               VALUES (%s, %s, %s, %s, %s)""",
            [(empresa_id, documento_id, *fragmento) for fragmento in fragmentos],
        )
    if fragmentos:
        jobs.encolar(db, empresa_id, "chunks.embeber", {"biblioteca_id": documento_id})


MANEJADORES = {
    "redes.carrusel": carrusel.procesar,
    "parte.clima": clima.guardar_en_parte,
    "parte.transcribir": transcripcion.guardar_propuesta,
    "parte.pdf": pdf_parte.publicar,
    "archivo.analizar": analizar_archivo,
    "archivo.indexar": indexar_archivo,
    "archivo.vista_pdf": vista_pdf,
    "archivo.dxf": procesar_dxf,
    "archivo.dwg": procesar_dwg,
    "archivo.ifc": procesar_ifc,
    "chunks.embeber": embeber_chunks,
    "biblioteca.indexar": indexar_biblioteca,
}


def procesar_uno(db: Connection) -> bool:
    trabajo = jobs.tomar(db)
    db.commit()
    if trabajo is None:
        return False
    try:
        manejador = MANEJADORES.get(trabajo["tipo"])
        if manejador is None:
            raise ValueError(f"Tipo de trabajo desconocido: {trabajo['tipo']}")
        manejador(db, trabajo["empresa_id"], trabajo["payload"])
        if jobs.completar(db, trabajo):
            db.commit()
        else:
            # Otro worker recuperó la reserva durante el análisis.
            db.rollback()
    except Exception as error:
        db.rollback()
        fallo = jobs.fallar(db, trabajo, str(error))
        estados_vista = {"archivo.vista_pdf": "vista", "archivo.dxf": "vista", "archivo.dwg": "vista",
                         "archivo.ifc": "vista_ifc"}
        if fallo and trabajo["tipo"] in estados_vista and trabajo["intentos"] >= trabajo["max_intentos"]:
            clave = estados_vista[trabajo["tipo"]]
            _guardar_derivados(db, trabajo["empresa_id"], trabajo["payload"]["version_id"], {clave: "error"})
        db.commit()
        log.warning("Falló el intento %s del trabajo %s", trabajo["intentos"], trabajo["id"])
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--una-vez", action="store_true", help="Procesar los trabajos disponibles y salir")
    opciones = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    detener = Event()

    def pedir_cierre(_signum, _frame):
        detener.set()

    signal.signal(signal.SIGINT, pedir_cierre)
    signal.signal(signal.SIGTERM, pedir_cierre)
    try:
        with abrir_pool(min_size=1, max_size=1).connection() as db:
            while not detener.is_set():
                if procesar_uno(db):
                    continue
                if opciones.una_vez:
                    break
                detener.wait(2)
    finally:
        cerrar_pool()


if __name__ == "__main__":
    main()
