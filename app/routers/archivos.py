"""Subida y descarga de archivos del proyecto."""
import re
import unicodedata
from http.client import HTTPException as ErrorTransporte
from pathlib import Path, PurePosixPath
from tempfile import TemporaryFile
from typing import Literal
from urllib.parse import quote

from anyio import from_thread
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse, StreamingResponse
from itsdangerous import BadData
from jwt import InvalidTokenError
from psycopg import Connection
from starlette.concurrency import run_in_threadpool

from app import config
from app.db import db_dependency
from app.permisos import (
    archivos_visibles_sql,
    exigir,
    obtener_archivo,
    obtener_proyecto,
    puede_editar_proyecto,
    puede_escribir_en_proyecto,
    puede_lanzar_sesion,
)
from app.security import check_csrf, require_user
from app.services import almacen, auditoria, exportar, gotenberg, jobs, onlyoffice, texto
from app.templates import templates

router = APIRouter()
_EXTENSIONES_MODELO = {"ifc", "rvt"}


def contexto_ficha(db: Connection, user: dict, proyecto: dict) -> dict:
    carpetas = db.execute(
        "SELECT id, padre_id, nombre FROM carpetas WHERE empresa_id = %s AND proyecto_id = %s ORDER BY posicion, id",
        (user["empresa_id"], proyecto["id"]),
    ).fetchall()
    condicion, params = archivos_visibles_sql(user)
    archivos = db.execute(
        f"""SELECT a.id, a.carpeta_id, a.nombre, a.visible_cliente, v.numero, v.tamano_bytes, v.creada_en
              FROM archivos a
              JOIN versiones_archivo v ON v.id = a.version_actual_id AND v.empresa_id = a.empresa_id
                                       AND v.archivo_id = a.id
             WHERE a.proyecto_id = %s AND {condicion} ORDER BY a.nombre, a.id""",
        [proyecto["id"], *params],
    ).fetchall()
    por_id = {archivo["id"]: archivo for archivo in archivos}
    archivos_por_carpeta = {carpeta["id"]: [] for carpeta in carpetas}
    for archivo in archivos:
        archivo["historial"] = []
        archivos_por_carpeta[archivo["carpeta_id"]].append(archivo)
    if por_id:
        historial = db.execute(
            """SELECT archivo_id, numero, creada_en, tamano_bytes FROM versiones_archivo
               WHERE empresa_id = %s AND archivo_id = ANY(%s) ORDER BY numero DESC""",
            (user["empresa_id"], list(por_id)),
        )
        for version in historial:
            por_id[version["archivo_id"]]["historial"].append(version)
    por_carpeta = {c["id"]: c for c in carpetas}
    visibles = set(por_carpeta)
    if user["rol_empresa"] == "cliente":
        visibles.clear()
        for archivo in archivos:
            actual = archivo["carpeta_id"]
            while actual is not None and actual not in visibles:
                visibles.add(actual)
                actual = por_carpeta[actual]["padre_id"]
    ramas = {clave: [] for clave in [None, *visibles]}
    for carpeta in carpetas:
        if carpeta["id"] in visibles:
            ramas[carpeta["padre_id"]].append(carpeta)
            carpeta["hijas"] = ramas[carpeta["id"]]
    puede_subir = puede_escribir_en_proyecto(user, proyecto)
    papelera = []
    if puede_subir:
        condicion, params = archivos_visibles_sql(user, solo_papelera=True)
        papelera = db.execute(
            f"""SELECT a.id, a.nombre, a.en_papelera_en FROM archivos a
                WHERE a.proyecto_id = %s AND {condicion} ORDER BY a.en_papelera_en DESC""",
            [proyecto["id"], *params],
        ).fetchall()
    return {
        "carpetas": ramas[None],
        "archivos_por_carpeta": archivos_por_carpeta,
        "puede_subir": puede_subir,
        "papelera": papelera,
    }


def _nombre_archivo(nombre: str | None) -> str:
    base = (nombre or "").replace("\\", "/").rsplit("/", 1)[-1]
    limpio = "".join(c for c in base if unicodedata.category(c) != "Cc").strip()[:200]
    return "archivo" if limpio in ("", ".", "..") else limpio


def _mime_archivo(archivo: UploadFile) -> str:
    declarada = (archivo.content_type or "").split(";", 1)[0].strip().lower()
    if re.fullmatch(r"[a-z0-9!#$&^_.+-]+/[a-z0-9!#$&^_.+-]+", declarada):
        return declarada
    return "application/octet-stream"


def _ordenar_lamina(lamina):
    segmentos = re.split(r"([0-9]+)", lamina["numero"].casefold())
    return ([int(valor) if indice % 2 else valor for indice, valor in enumerate(segmentos)],
            lamina["nombre"].casefold(), lamina["pdf_id"])


def _laminas_del_modelo(db, user, archivo):
    condicion, params = archivos_visibles_sql(user, alias="pdf")
    filas = db.execute(
        f"""SELECT l.pdf_id, l.numero, l.nombre
              FROM laminas_modelo l
              JOIN archivos pdf ON (pdf.empresa_id, pdf.proyecto_id, pdf.id) = (l.empresa_id, l.proyecto_id, l.pdf_id)
             WHERE l.empresa_id = %s AND l.proyecto_id = %s AND l.modelo_id = %s AND l.version_modelo_id = %s
               AND pdf.version_actual_id IS NOT NULL AND {condicion}""",
        [user["empresa_id"], archivo["proyecto_id"], archivo["id"], archivo["version_actual_id"], *params],
    ).fetchall()
    return sorted(filas, key=_ordenar_lamina)


def _pdfs_del_proyecto(db, user, proyecto_id):
    condicion, params = archivos_visibles_sql(user)
    return db.execute(
        f"""SELECT a.id, a.nombre FROM archivos a
             WHERE a.proyecto_id = %s AND a.extension = 'pdf' AND a.version_actual_id IS NOT NULL
               AND {condicion} ORDER BY lower(a.nombre), a.id""",
        [proyecto_id, *params],
    ).fetchall()


def _crear_version(db: Connection, user: dict, archivo_id: int, numero: int, subida: UploadFile) -> int:
    sha256, tamano = almacen.guardar(subida.file)
    return registrar_version(db, user, archivo_id, numero, sha256, tamano, _mime_archivo(subida))


def registrar_version(db: Connection, user: dict, archivo_id: int, numero: int,
                      sha256: str, tamano: int, mime: str, *, origen: str = "subida") -> int:
    version = db.execute(
        """INSERT INTO versiones_archivo (empresa_id, archivo_id, numero, sha256, tamano_bytes, mime,
                                           origen, subida_por)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
        (user["empresa_id"], archivo_id, numero, sha256, tamano, mime, origen, user["id"]),
    ).fetchone()
    archivo = db.execute(
        "UPDATE archivos SET version_actual_id = %s, mime = %s WHERE empresa_id = %s AND id = %s RETURNING extension",
        (version["id"], mime, user["empresa_id"], archivo_id),
    ).fetchone()
    jobs.encolar(db, user["empresa_id"], "archivo.analizar", {"version_id": version["id"]})
    extension = archivo["extension"]
    tipo_job = "archivo.vista_pdf" if extension in gotenberg.EXTENSIONES else {
        "dxf": "archivo.dxf", "dwg": "archivo.dwg", "ifc": "archivo.ifc",
    }.get(extension)
    if tipo_job:
        clave = "vista_ifc" if extension == "ifc" else "vista"
        db.execute("""UPDATE versiones_archivo SET derivados=derivados || jsonb_build_object(%s::text,'pendiente')
                      WHERE empresa_id=%s AND id=%s""", (clave, user["empresa_id"], version["id"]))
        jobs.encolar(db, user["empresa_id"], tipo_job, {"version_id": version["id"]})
    elif texto.es_pdf(almacen.ruta(sha256)):
        jobs.encolar(db, user["empresa_id"], "archivo.indexar", {"version_id": version["id"]})
    return version["id"]


def _tipo_de_vista(blob: Path, mime: str, extension: str) -> str | None:
    firmas = {
        "application/pdf": (b"%PDF-",),
        "image/png": (b"\x89PNG\r\n\x1a\n",),
        "image/jpeg": (b"\xff\xd8\xff",),
        "image/gif": (b"GIF87a", b"GIF89a"),
    }
    if extension in {"svg", "svgz", "html", "htm", "xhtml"}:
        return None
    es_modelo = extension in {"glb", "gltf", "obj", "stl", "ply", "3ds", "off", "ifc"}
    if not es_modelo and mime not in firmas and mime != "image/webp":
        return None
    try:
        with blob.open("rb") as stream:
            cabecera = stream.read(84)
            if extension == "stl":
                triangulos = int.from_bytes(cabecera[80:84], "little")
                binario = len(cabecera) == 84 and stream.seek(0, 2) == 84 + 50 * triangulos
                return "modelo3d" if binario or cabecera.lstrip().startswith(b"solid") else None
    except FileNotFoundError:
        return None
    if es_modelo:
        firma = {"glb": b"glTF", "ifc": b"ISO-10303-21"}.get(extension, b"")
        return "modelo3d" if cabecera and cabecera.startswith(firma) else None
    if mime == "image/webp":
        return "imagen" if cabecera.startswith(b"RIFF") and cabecera[8:12] == b"WEBP" else None
    if cabecera.startswith(firmas[mime]):
        return "pdf" if mime == "application/pdf" else "imagen"
    return None


def _respuesta_archivo(archivo: dict, version: dict | None, *, previsualizar: bool = False) -> FileResponse:
    if version is None:
        raise HTTPException(status_code=404, detail="Versión no encontrada")
    blob = almacen.ruta(version["sha256"])
    if not blob.is_file():
        raise HTTPException(status_code=404, detail="Archivo no disponible")
    inline = previsualizar and _tipo_de_vista(blob, version["mime"], archivo["extension"]) in {"pdf", "imagen"}
    return FileResponse(
        blob, media_type=version["mime"], filename=archivo["nombre"],
        content_disposition_type="inline" if inline else "attachment",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"},
    )


@router.get("/archivos/{archivo_id}")
def pagina_archivo(archivo_id: int, request: Request, user=Depends(require_user),
                   db: Connection = Depends(db_dependency)):
    from app.services import sesiones  # cierre_sesion importa registrar_version de este módulo

    archivo = obtener_archivo(db, user, archivo_id)
    carpeta = db.execute(
        "SELECT nombre FROM carpetas WHERE empresa_id = %s AND proyecto_id = %s AND id = %s",
        (user["empresa_id"], archivo["proyecto_id"], archivo["carpeta_id"]),
    ).fetchone()
    version = _obtener_version(db, archivo)
    historial = db.execute(
        """SELECT v.numero, v.tamano_bytes, v.creada_en, v.origen, v.sha256, v.mime,
                  v.derivados->'pdf' AS pdf, v.derivados->'svg' AS svg, v.derivados->'dxf' AS dxf,
                  v.derivados#>>'{meta,dxf,unidades,declarada}' AS unidad, u.nombre AS autor
           FROM versiones_archivo v
           LEFT JOIN usuarios u ON (u.empresa_id,u.id)=(v.empresa_id,v.subida_por)
           WHERE v.empresa_id = %s AND v.archivo_id = %s ORDER BY v.numero DESC""",
        (user["empresa_id"], archivo_id),
    ).fetchall()
    tipo = _tipo_de_vista(almacen.ruta(version["sha256"]), version["mime"], archivo["extension"]) if version else None
    editor = None
    if version and archivo["extension"] in onlyoffice.TIPOS and config.ONLYOFFICE_URL and config.ONLYOFFICE_JWT_SECRET:
        tipo = "onlyoffice"
        editor = onlyoffice.config_editor(user, archivo, version)
    elif version and archivo["extension"] == "rvt" and version["derivados"].get("ifc_exportado"):
        tipo = "modelo3d"
    elif version and version["derivados"].get("pdf"):
        tipo = "pdf"
    elif version and version["derivados"].get("svg"):
        tipo = "imagen"
    comparacion = "plano" if archivo["extension"] in {"dxf", "dwg"} else "pdf"
    if tipo == "imagen" and comparacion != "plano":
        comparacion = "imagen"
    for anterior in historial:
        if comparacion == "plano":
            anterior["comparable"] = bool(anterior["svg"] and (archivo["extension"] == "dxf" or anterior["dxf"]))
        elif comparacion == "imagen":
            anterior["comparable"] = _tipo_de_vista(
                almacen.ruta(anterior["sha256"]), anterior["mime"], archivo["extension"]
            ) == "imagen"
        else:
            anterior["comparable"] = _pdf_disponible(archivo, anterior) is not None
    proyecto = obtener_proyecto(db, user, archivo["codigo_proyecto"])
    habilitada = puede_lanzar_sesion(user, proyecto)
    activa = None
    if habilitada:
        activa = db.execute(
            """SELECT id, estado, pedido FROM sesiones_trabajo
               WHERE (empresa_id,proyecto_id,usuario_id,archivo_id)=(%s,%s,%s,%s)
               AND estado=ANY(%s) ORDER BY id DESC LIMIT 1""",
            (user["empresa_id"], proyecto["id"], user["id"], archivo_id, list(sesiones.ACTIVAS)),
        ).fetchone()
    nombres_ifc = {}
    if version and version["derivados"].get("meta", {}).get("ifc"):
        from app.services.ifc import TIPOS
        nombres_ifc = {clase: plural for clase, (_, plural) in TIPOS.items()}
    tiene_modelo = bool(version and archivo["extension"] in _EXTENSIONES_MODELO)
    puede_asociar = tiene_modelo and puede_escribir_en_proyecto(user, proyecto)
    equipos = sesiones.equipos(user) if habilitada else []
    return templates.TemplateResponse(
        request, "archivo.html",
        {"user": user, "archivo": archivo, "carpeta": carpeta, "version": version, "historial": historial,
         "proyecto": proyecto, "habilitada": habilitada, "activa": activa, "comparacion": comparacion,
         "ruta_sesion": sesiones.ruta_sesion(proyecto["codigo"], activa["id"]) if activa else "",
         "equipos": equipos,
         "tipo": tipo, "editor": editor, "onlyoffice_url": config.ONLYOFFICE_URL, "nombres_ifc": nombres_ifc,
         "laminas": _laminas_del_modelo(db, user, archivo) if tiene_modelo else [],
         "puede_asociar": puede_asociar,
         "puede_exportar_rvt": bool(habilitada and version and archivo["extension"] == "rvt"
                                    and not version["derivados"].get("ifc_exportado")),
         "equipos_revit": [equipo for equipo in equipos if ((equipo.get("capacidades") or {}).get("revit") or {}).get("disponible")],
         "pdfs_laminas": _pdfs_del_proyecto(db, user, archivo["proyecto_id"]) if puede_asociar else []},
    )


@router.get("/archivos/{archivo_id}/contenido")
def contenido_archivo(archivo_id: int, user=Depends(require_user), db: Connection = Depends(db_dependency)):
    archivo = obtener_archivo(db, user, archivo_id)
    return _respuesta_archivo(archivo, _obtener_version(db, archivo), previsualizar=True)


@router.get("/archivos/{archivo_id}/versiones/{numero}/contenido")
def contenido_historico(archivo_id: int, numero: int, user=Depends(require_user), db: Connection = Depends(db_dependency)):
    archivo = obtener_archivo(db, user, archivo_id)
    return _respuesta_archivo(archivo, _obtener_version(db, archivo, numero), previsualizar=True)


@router.post("/archivos/{archivo_id}/exportar-vista")
def exportar_vista_rvt(archivo_id: int, request: Request, dispositivo_id: int = Form(gt=0, le=2**63 - 1),
                      user=Depends(check_csrf), db: Connection = Depends(db_dependency)):
    from app import conector_hub, conector_protocolo as protocolo
    from app.services import sesiones

    archivo = obtener_archivo(db, user, archivo_id, bloquear=True)
    proyecto = obtener_proyecto(db, user, archivo["codigo_proyecto"])
    if not puede_lanzar_sesion(user, proyecto):
        raise HTTPException(404, "Archivo no encontrado")
    version = _obtener_version(db, archivo)
    if archivo["extension"] != "rvt" or not version:
        raise HTTPException(400, "Elegí una versión RVT para exportar")
    if version["derivados"].get("ifc_exportado") or db.execute(
        """SELECT 1 FROM sesiones_trabajo WHERE (empresa_id, proyecto_id, archivo_id, version_rvt_id)=(%s,%s,%s,%s)
              AND estado=ANY(%s)""",
        (user["empresa_id"], proyecto["id"], archivo_id, version["id"], list(sesiones.ACTIVAS)),
    ).fetchone():
        raise HTTPException(409, "Esta versión ya tiene una vista o una exportación en curso")
    sesion, conexion = sesiones.crear(db, user, proyecto, dispositivo_id, "revit", sesiones.PEDIDO_EXPORTAR_RVT,
                                     archivo, request, version_rvt_id=version["id"])
    db.commit()
    mensaje = protocolo.SesionExportarRvt(
        sesion_id=sesion["id"], pedido=sesiones.PEDIDO_EXPORTAR_RVT,
        proyecto=protocolo.ProyectoSesion(codigo=proyecto["codigo"], nombre=proyecto["nombre"]),
        archivo=protocolo.ArchivoSesion(id=archivo_id, nombre=archivo["nombre"]), sha256_rvt=version["sha256"],
    )
    enviado = from_thread.run(conector_hub.enviar, dispositivo_id, mensaje, conexion)
    sesiones.resultado_lanzamiento(db, sesion, enviado)
    db.commit()
    if not enviado:
        raise HTTPException(409, "La PC se desconectó al iniciar la exportación")
    return RedirectResponse(sesiones.ruta_sesion(proyecto["codigo"], sesion["id"]), status_code=303)


@router.get("/conector/sesiones/{sesion_id}/modelo.rvt")
def descargar_modelo_rvt(sesion_id: int, authorization: str = Header(""), db: Connection = Depends(db_dependency)):
    from app.routers.conector import dispositivo_actual
    from app.services import sesiones

    dispositivo = dispositivo_actual(authorization, db)
    sesion = sesiones.del_dispositivo(db, dispositivo, sesion_id)
    if sesion["version_rvt_id"] is None or sesion["estado"] not in sesiones.ACTIVAS:
        raise HTTPException(404, "Copia de exportación no disponible")
    version = db.execute(
        """SELECT v.sha256 FROM versiones_archivo v
              JOIN archivos a ON (a.empresa_id,a.id)=(v.empresa_id,v.archivo_id)
             WHERE (v.empresa_id,v.archivo_id,v.id)=(%s,%s,%s) AND a.proyecto_id=%s AND a.en_papelera_en IS NULL""",
        (sesion["empresa_id"], sesion["archivo_id"], sesion["version_rvt_id"], sesion["proyecto_id"]),
    ).fetchone()
    if not version or not (blob := almacen.ruta(version["sha256"])).is_file():
        raise HTTPException(404, "Copia de exportación no disponible")
    return FileResponse(blob, media_type="application/octet-stream", filename="modelo-origen.rvt", headers={
        "X-Contenido-SHA256": version["sha256"], "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store",
    })


@router.get("/archivos/{archivo_id}/laminas")
def listar_laminas(archivo_id: int, user=Depends(require_user), db: Connection = Depends(db_dependency)):
    archivo = obtener_archivo(db, user, archivo_id)
    if archivo["extension"] not in _EXTENSIONES_MODELO:
        raise HTTPException(404, "Modelo no encontrado")
    return {"laminas": _laminas_del_modelo(db, user, archivo)}


@router.post("/archivos/{archivo_id}/laminas")
def asociar_lamina(archivo_id: int, request: Request, pdf_id: int = Form(...),
                   numero: str = Form(..., max_length=40), nombre: str = Form(..., max_length=160),
                   user=Depends(check_csrf), db: Connection = Depends(db_dependency)):
    modelo = obtener_archivo(db, user, archivo_id, bloquear=True)
    proyecto = obtener_proyecto(db, user, modelo["codigo_proyecto"])
    exigir(puede_escribir_en_proyecto(user, proyecto))
    if modelo["extension"] not in _EXTENSIONES_MODELO or modelo["version_actual_id"] is None:
        raise HTTPException(400, "Elegí un modelo IFC o RVT con una versión vigente")
    pdf = obtener_archivo(db, user, pdf_id)
    if pdf["proyecto_id"] != modelo["proyecto_id"]:
        raise HTTPException(400, "El PDF tiene que pertenecer al proyecto del modelo")
    version_pdf = _obtener_version(db, pdf)
    ruta_pdf = almacen.ruta(version_pdf["sha256"]) if version_pdf else None
    if pdf["extension"] != "pdf" or not ruta_pdf or not ruta_pdf.is_file() or not texto.es_pdf(ruta_pdf):
        raise HTTPException(400, "Elegí un archivo PDF válido")
    numero, nombre = numero.strip(), nombre.strip()
    if not numero or not nombre:
        raise HTTPException(400, "Ingresá el número y el nombre de lámina")
    cambio = db.execute(
        """INSERT INTO laminas_modelo (empresa_id, proyecto_id, modelo_id, version_modelo_id, pdf_id, numero, nombre)
           VALUES (%s, %s, %s, %s, %s, %s, %s)
           ON CONFLICT (empresa_id, version_modelo_id, pdf_id) DO UPDATE SET numero=EXCLUDED.numero, nombre=EXCLUDED.nombre
           WHERE (laminas_modelo.numero, laminas_modelo.nombre) IS DISTINCT FROM (EXCLUDED.numero, EXCLUDED.nombre)
           RETURNING pdf_id""",
        (user["empresa_id"], proyecto["id"], archivo_id, modelo["version_actual_id"], pdf_id, numero, nombre),
    ).fetchone()
    if cambio:
        auditoria.registrar(db, user, "archivo.asociar_lamina", proyecto_id=proyecto["id"], objeto="archivo",
                            objeto_id=archivo_id, detalle={"pdf_id": pdf_id, "version_id": modelo["version_actual_id"],
                                                          "numero": numero, "nombre": nombre}, request=request)
    db.commit()
    return RedirectResponse(f"/archivos/{archivo_id}#laminas", status_code=303)


@router.get("/onlyoffice/descarga/{token}")
def descarga_onlyoffice(token: str, db: Connection = Depends(db_dependency)):
    try:
        empresa_id, archivo_id, version_id = onlyoffice.leer_token_descarga(token)
    except BadData:
        raise HTTPException(404, "Versión no encontrada")
    version = db.execute(
        """SELECT a.nombre, v.mime, v.sha256 FROM versiones_archivo v
           JOIN archivos a ON a.id=v.archivo_id AND a.empresa_id=v.empresa_id
           WHERE v.empresa_id=%s AND v.archivo_id=%s AND v.id=%s AND a.en_papelera_en IS NULL""",
        (empresa_id, archivo_id, version_id),
    ).fetchone()
    if version is None:
        raise HTTPException(404, "Versión no encontrada")
    return _respuesta_archivo(version, version)


def _editor_autorizado(db, empresa_id, archivo_id, usuario_id, *, bloquear=False):
    user = db.execute("""SELECT id, empresa_id, rol_empresa, cliente_id FROM usuarios
                         WHERE empresa_id=%s AND id=%s AND activo""", (empresa_id, usuario_id)).fetchone()
    if user is None:
        raise HTTPException(404)
    archivo = obtener_archivo(db, user, archivo_id, bloquear=bloquear)
    exigir(archivo["extension"] in onlyoffice.TIPOS and puede_escribir_en_proyecto(user, archivo))
    return user, archivo


def _guardar_callback(db, ids, evento, request):
    empresa_id, archivo_id, base_id, usuario_id = ids
    _editor_autorizado(db, empresa_id, archivo_id, usuario_id)
    base = db.execute("""SELECT id, sha256 FROM versiones_archivo
                         WHERE empresa_id=%s AND archivo_id=%s AND id=%s""",
                      (empresa_id, archivo_id, base_id)).fetchone()
    if not base or evento.get("key") != onlyoffice.clave_documento(archivo_id, base):
        return {"error": 1}
    url = evento.get("url")
    if not onlyoffice.url_guardado_valida(url):
        return {"error": 1}
    sha, tamano = onlyoffice.descargar_version(url)
    # Durante la descarga pueden cambiar la asignación, la papelera o la versión actual.
    user, archivo = _editor_autorizado(db, empresa_id, archivo_id, usuario_id, bloquear=True)
    actual = _obtener_version(db, archivo)
    if actual["sha256"] == sha:
        return {"error": 0}
    if actual["id"] != base_id and actual["derivados"].get("onlyoffice_base") != base_id:
        return {"error": 1}
    huella = onlyoffice.huella_guardado(evento)
    repetido = db.execute("""SELECT 1 FROM versiones_archivo WHERE empresa_id=%s AND archivo_id=%s
                             AND sha256=%s AND derivados->>'onlyoffice_base'=%s
                             AND derivados->>'onlyoffice_evento'=%s""",
                          (empresa_id, archivo_id, sha, str(base_id), huella)).fetchone()
    if repetido:
        return {"error": 0}
    numero = actual["numero"] + 1
    nueva = registrar_version(db, user, archivo_id, numero, sha, tamano, actual["mime"])
    db.execute("""UPDATE versiones_archivo SET derivados=derivados ||
                  jsonb_build_object('onlyoffice_base', %s::bigint, 'onlyoffice_evento', %s::text)
                  WHERE empresa_id=%s AND archivo_id=%s AND id=%s""", (base_id, huella, empresa_id, archivo_id, nueva))
    auditoria.registrar(db, user, "archivo.version_onlyoffice", proyecto_id=archivo["proyecto_id"],
                        objeto="archivo", objeto_id=archivo_id, detalle={"version_id": nueva, "numero": numero},
                        request=request)
    db.commit()
    return {"error": 0}


@router.post("/onlyoffice/callback/{token}")
async def callback_onlyoffice(token: str, request: Request, db: Connection = Depends(db_dependency)):
    try:
        ids = onlyoffice.leer_token_callback(token)
        autorizacion = request.headers.get("authorization", "")
        cuerpo = {} if autorizacion.lower().startswith("bearer ") else await request.json()
        if not isinstance(cuerpo, dict):
            return {"error": 1}
        evento = onlyoffice.evento_firmado(autorizacion, cuerpo)
        if evento["status"] not in (2, 6):
            return {"error": 0}
        return await run_in_threadpool(_guardar_callback, db, ids, evento, request)
    except (BadData, InvalidTokenError, ValueError, HTTPException, OSError, ErrorTransporte):
        await run_in_threadpool(db.rollback)
        return {"error": 1}


@router.get("/archivos/{archivo_id}/vista.pdf")
def vista_pdf(archivo_id: int, user=Depends(require_user), db: Connection = Depends(db_dependency)):
    return _vista_derivada(db, user, archivo_id, "pdf")


@router.get("/archivos/{archivo_id}/vista.dxf")
def vista_dxf(archivo_id: int, user=Depends(require_user), db: Connection = Depends(db_dependency)):
    return _vista_dxf(db, user, archivo_id)


@router.get("/archivos/{archivo_id}/versiones/{numero}/vista.svg")
def svg_historico(archivo_id: int, numero: int, user=Depends(require_user), db: Connection = Depends(db_dependency)):
    return _vista_derivada(db, user, archivo_id, "svg", numero)


@router.get("/archivos/{archivo_id}/versiones/{numero}/vista.dxf")
def dxf_historico(archivo_id: int, numero: int, user=Depends(require_user), db: Connection = Depends(db_dependency)):
    return _vista_dxf(db, user, archivo_id, numero)


def _vista_dxf(db, user, archivo_id, numero=None):
    archivo = obtener_archivo(db, user, archivo_id)
    if archivo["extension"] not in {"dxf", "dwg"}:
        raise HTTPException(404, "Plano no disponible")
    version = _obtener_version(db, archivo, numero)
    origen = version
    if version and archivo["extension"] == "dwg":
        origen = version["derivados"].get("dxf")
    if not origen or not (blob := almacen.ruta(origen["sha256"])).is_file():
        raise HTTPException(404, "Plano no disponible")
    return FileResponse(blob, media_type="image/vnd.dxf", headers={
        "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store",
    })


@router.get("/archivos/{archivo_id}/vista.svg")
def vista_svg(archivo_id: int, user=Depends(require_user), db: Connection = Depends(db_dependency)):
    return _vista_derivada(db, user, archivo_id, "svg")


@router.get("/archivos/{archivo_id}/vista.frag")
def vista_frag(archivo_id: int, user=Depends(require_user), db: Connection = Depends(db_dependency)):
    return _vista_derivada(db, user, archivo_id, "frag")


@router.get("/archivos/{archivo_id}/vista.ifc")
def vista_ifc_exportada(archivo_id: int, user=Depends(require_user), db: Connection = Depends(db_dependency)):
    return _vista_derivada(db, user, archivo_id, "ifc_exportado")


def _pdf_disponible(archivo, version):
    pdf = version.get("pdf")
    if isinstance(pdf, dict) and isinstance(pdf.get("sha256"), str):
        try:
            if almacen.ruta(pdf["sha256"]).is_file():
                return pdf
        except ValueError:
            # Una referencia inválida no debe bloquear el historial ni el PDF original.
            pass
    ruta = almacen.ruta(version["sha256"])
    if _tipo_de_vista(ruta, version["mime"], archivo["extension"]) == "pdf":
        return version
    return None


@router.get("/archivos/{archivo_id}/versiones/{numero}/vista.pdf")
def pdf_historico(archivo_id: int, numero: int, user=Depends(require_user), db: Connection = Depends(db_dependency)):
    return _vista_derivada(db, user, archivo_id, "pdf", numero)


def _vista_derivada(db, user, archivo_id, tipo, numero=None):
    archivo = obtener_archivo(db, user, archivo_id)
    version = _obtener_version(db, archivo, numero)
    derivado = version["derivados"].get(tipo) if version else None
    if version and tipo == "pdf" and numero is not None:
        derivado = _pdf_disponible(archivo, version | {"pdf": derivado})
    if not derivado or not (blob := almacen.ruta(derivado["sha256"])).is_file():
        raise HTTPException(404, "Vista previa no disponible")
    headers = {"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"}
    if tipo == "svg":
        headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; sandbox"
    extension = "ifc" if tipo == "ifc_exportado" else tipo
    return FileResponse(blob, media_type={"pdf": "application/pdf", "svg": "image/svg+xml"}.get(tipo, "application/octet-stream"),
                        filename=f"{Path(archivo['nombre']).stem}.{extension}", content_disposition_type="inline", headers=headers)


def _ruta_importada(ruta):
    partes = ruta.split("/")
    if len(partes) > 9:
        raise HTTPException(400, "Se admiten hasta 8 niveles de carpetas")
    if any(not parte or len(parte) > 120 or parte != _nombre_archivo(parte)
           or ":" in parte or "\\" in parte for parte in partes):
        raise HTTPException(400, "Usá una ruta relativa con nombres válidos de hasta 120 caracteres")
    return partes


def _destino_importacion(db, empresa, proyecto, padre, carpetas):
    for nombre in carpetas:
        fila = db.execute(
            """SELECT id FROM carpetas WHERE empresa_id=%s AND proyecto_id=%s AND padre_id=%s AND nombre=%s""",
            (empresa, proyecto, padre, nombre),
        ).fetchone()
        if not fila:
            fila = db.execute(
                """INSERT INTO carpetas (empresa_id, proyecto_id, padre_id, nombre)
                   VALUES (%s,%s,%s,%s) RETURNING id""", (empresa, proyecto, padre, nombre),
            ).fetchone()
        padre = fila["id"]
    return padre


@router.post("/proyectos/{codigo}/importar")
def importar(codigo: str, request: Request, carpeta_id: int = Form(...), ruta: str = Form(...),
             archivo: UploadFile = File(...), user=Depends(check_csrf), db: Connection = Depends(db_dependency)):
    proyecto = obtener_proyecto(db, user, codigo)
    exigir(puede_escribir_en_proyecto(user, proyecto))
    empresa, pid = user["empresa_id"], proyecto["id"]
    # Serializa importaciones al mismo destino, incluso si todavía no existe la subcarpeta.
    raiz = db.execute(
        """SELECT id FROM carpetas WHERE empresa_id=%s AND proyecto_id=%s AND id=%s
           AND padre_id IS NULL FOR UPDATE""", (empresa, pid, carpeta_id),
    ).fetchone()
    if not raiz:
        raise HTTPException(404, "Carpeta no encontrada")
    *carpetas, nombre = _ruta_importada(ruta)
    base = nombre.casefold()
    if (base in {"thumbs.db", "desktop.ini", ".ds_store"} or base.startswith("~$")
            or base.endswith((".dwl", ".dwl2", ".tmp"))):
        return {"estado": "omitido"}
    sha, tamano = almacen.guardar(archivo.file)
    destino = _destino_importacion(db, empresa, pid, carpeta_id, carpetas)
    registros = db.execute(
        """SELECT id, empresa_id, version_actual_id FROM archivos
           WHERE empresa_id=%s AND proyecto_id=%s AND carpeta_id=%s AND nombre=%s
             AND en_papelera_en IS NULL ORDER BY id FOR UPDATE""", (empresa, pid, destino, nombre),
    ).fetchall()
    mime = _mime_archivo(archivo)
    numero = 1
    if registros:
        for registro in registros:
            vigente = _obtener_version(db, registro)
            if vigente and vigente["sha256"] == sha:
                return {"estado": "igual"}
        if len(registros) > 1:
            raise HTTPException(409, "Hay varios archivos con ese nombre. Elegí cuál actualizar desde la ficha.")
        archivo_id = registros[0]["id"]
        numero = db.execute(
            """SELECT coalesce(max(numero), 0) + 1 AS numero FROM versiones_archivo
               WHERE empresa_id=%s AND archivo_id=%s""", (empresa, archivo_id),
        ).fetchone()["numero"]
    else:
        archivo_id = db.execute(
            """INSERT INTO archivos (empresa_id, proyecto_id, carpeta_id, nombre, extension, mime, creado_por)
               VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
            (empresa, pid, destino, nombre, PurePosixPath(nombre).suffix[1:].lower(), mime, user["id"]),
        ).fetchone()["id"]
    version = registrar_version(db, user, archivo_id, numero, sha, tamano, mime)
    auditoria.registrar(db, user, "archivo.version" if registros else "archivo.subir", proyecto_id=pid,
                        objeto="archivo", objeto_id=archivo_id, request=request,
                        detalle={"nombre": nombre, "version_id": version, "numero": numero, "importado": True})
    db.commit()
    return {"estado": "version" if registros else "importado"}


@router.post("/proyectos/{codigo}/carpetas/{carpeta_id}/archivos")
def subir_archivo(codigo: str, carpeta_id: int, request: Request, archivo: UploadFile = File(...),
                  user=Depends(check_csrf), db: Connection = Depends(db_dependency)):
    proyecto = obtener_proyecto(db, user, codigo)
    carpeta = db.execute(
        "SELECT id FROM carpetas WHERE empresa_id = %s AND proyecto_id = %s AND id = %s",
        (user["empresa_id"], proyecto["id"], carpeta_id),
    ).fetchone()
    if carpeta is None:
        raise HTTPException(status_code=404, detail="Carpeta no encontrada")
    exigir(puede_escribir_en_proyecto(user, proyecto))
    nombre = _nombre_archivo(archivo.filename)
    nuevo = db.execute(
        """INSERT INTO archivos (empresa_id, proyecto_id, carpeta_id, nombre, extension, mime, creado_por)
           VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id""",
        (user["empresa_id"], proyecto["id"], carpeta_id, nombre, PurePosixPath(nombre).suffix[1:].lower(),
         _mime_archivo(archivo), user["id"]),
    ).fetchone()
    version_id = _crear_version(db, user, nuevo["id"], 1, archivo)
    auditoria.registrar(db, user, "archivo.subir", proyecto_id=proyecto["id"], objeto="archivo",
                        objeto_id=nuevo["id"], detalle={"nombre": nombre, "version_id": version_id},
                        request=request)
    db.commit()
    return RedirectResponse(f"/proyecto/{codigo}#archivos", status_code=303)


def _bloques_zip(temporal):
    with temporal:
        while bloque := temporal.read(1024 * 1024):
            yield bloque


@router.get("/proyectos/{codigo}/exportar.zip")
def exportar_proyecto(codigo: str, request: Request, versiones: Literal["vigentes", "todas"] = "vigentes",
                      user=Depends(require_user), db: Connection = Depends(db_dependency)):
    proyecto = obtener_proyecto(db, user, codigo)
    # En producción /tmp consume RAM. El ZIP puede superar la memoria del contenedor.
    config.ALMACEN_DIR.mkdir(parents=True, exist_ok=True)
    temporal = TemporaryFile(dir=config.ALMACEN_DIR)
    try:
        detalle = exportar.armar(db, user, proyecto, versiones == "todas", temporal)
        auditoria.registrar(db, user, "proyecto.exportar", proyecto_id=proyecto["id"], objeto="proyecto",
                            objeto_id=proyecto["id"], detalle=detalle, request=request)
        db.commit()
    except Exception:
        temporal.close()
        raise
    return StreamingResponse(_bloques_zip(temporal), media_type="application/zip", headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(proyecto['codigo'])}.zip",
        "Cache-Control": "private, no-store",
    })


@router.get("/archivos/{archivo_id}/descargar")
def descargar_archivo(archivo_id: int, user=Depends(require_user), db: Connection = Depends(db_dependency)):
    archivo = obtener_archivo(db, user, archivo_id)
    return _respuesta_archivo(archivo, _obtener_version(db, archivo))


def _obtener_version(db: Connection, archivo: dict, numero: int | None = None) -> dict | None:
    columna = "id" if numero is None else "numero"
    valor = archivo["version_actual_id"] if numero is None else numero
    return db.execute(
        f"SELECT * FROM versiones_archivo WHERE empresa_id = %s AND archivo_id = %s AND {columna} = %s",
        (archivo["empresa_id"], archivo["id"], valor),
    ).fetchone()


@router.get("/archivos/{archivo_id}/versiones/{numero}/descargar")
def descargar_version(archivo_id: int, numero: int, user=Depends(require_user),
                      db: Connection = Depends(db_dependency)):
    archivo = obtener_archivo(db, user, archivo_id)
    return _respuesta_archivo(archivo, _obtener_version(db, archivo, numero))


def _confirmar_cambio(db: Connection, user: dict, archivo: dict, accion: str, request: Request,
                      detalle: dict | None = None) -> RedirectResponse:
    auditoria.registrar(db, user, accion, proyecto_id=archivo["proyecto_id"], objeto="archivo",
                        objeto_id=archivo["id"], detalle=detalle, request=request)
    db.commit()
    return RedirectResponse(f"/proyecto/{archivo['codigo_proyecto']}#archivos", status_code=303)


@router.post("/archivos/{archivo_id}/versiones")
def subir_version(archivo_id: int, request: Request, archivo: UploadFile = File(...),
                  user=Depends(check_csrf), db: Connection = Depends(db_dependency)):
    registro = obtener_archivo(db, user, archivo_id, bloquear=True)
    exigir(puede_escribir_en_proyecto(user, registro))
    # El lock del archivo serializa el correlativo y el puntero a la versión actual.
    fila = db.execute(
        """SELECT coalesce(max(numero), 0) + 1 AS numero FROM versiones_archivo
            WHERE empresa_id = %s AND archivo_id = %s""",
        (user["empresa_id"], archivo_id),
    ).fetchone()
    version_id = _crear_version(db, user, archivo_id, fila["numero"], archivo)
    return _confirmar_cambio(db, user, registro, "archivo.version", request,
                             {"version_id": version_id, "numero": fila["numero"]})


@router.post("/archivos/{archivo_id}/papelera")
def enviar_a_papelera(archivo_id: int, request: Request, user=Depends(check_csrf),
                      db: Connection = Depends(db_dependency)):
    archivo = obtener_archivo(db, user, archivo_id, bloquear=True)
    exigir(puede_escribir_en_proyecto(user, archivo))
    db.execute("UPDATE archivos SET en_papelera_en = now() WHERE empresa_id = %s AND id = %s",
               (user["empresa_id"], archivo_id))
    return _confirmar_cambio(db, user, archivo, "archivo.papelera", request)


@router.post("/archivos/{archivo_id}/restaurar")
def restaurar_archivo(archivo_id: int, request: Request, user=Depends(check_csrf),
                      db: Connection = Depends(db_dependency)):
    archivo = obtener_archivo(db, user, archivo_id, solo_papelera=True, bloquear=True)
    exigir(puede_escribir_en_proyecto(user, archivo))
    db.execute("UPDATE archivos SET en_papelera_en = NULL WHERE empresa_id = %s AND id = %s",
               (user["empresa_id"], archivo_id))
    return _confirmar_cambio(db, user, archivo, "archivo.restaurar", request)


@router.post("/archivos/{archivo_id}/visibilidad")
def cambiar_visibilidad(archivo_id: int, request: Request, visible_cliente: str = Form(""),
                        user=Depends(check_csrf), db: Connection = Depends(db_dependency)):
    archivo = obtener_archivo(db, user, archivo_id, bloquear=True)
    exigir(puede_editar_proyecto(user, archivo))
    visible = visible_cliente == "1"
    db.execute("UPDATE archivos SET visible_cliente = %s WHERE empresa_id = %s AND id = %s",
               (visible, user["empresa_id"], archivo_id))
    return _confirmar_cambio(db, user, archivo, "archivo.visibilidad", request, {"visible_cliente": visible})
