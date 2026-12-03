"""Valida el informe y archiva las salidas comprobadas de la sesión."""
import json
from io import BytesIO
from pathlib import Path, PurePosixPath

from fastapi import HTTPException
from fpdf import FPDF
from jsonschema import Draft7Validator
from psycopg.types.json import Jsonb

from app.routers.archivos import _mime_archivo, _nombre_archivo, registrar_version
from app.services import almacen, auditoria, jobs, partes
from app.services.pdf_parte import _parrafo, _seccion
from app.services.redes import contenidos
from app.services.tiempo import dia_local

_ESQUEMA = Path(__file__).resolve().parents[1] / "sesiones" / "esquema_informe.json"
_VALIDADOR = Draft7Validator(json.loads(_ESQUEMA.read_text(encoding="utf-8")))


def _alcance(sesion):
    return sesion["empresa_id"], sesion["proyecto_id"], sesion["id"]


def _actor(sesion):
    return {"empresa_id": sesion["empresa_id"], "id": sesion["usuario_id"]}


def _ruta(ruta):
    # Identificador compartido por la PC en la subida y en el informe. Jamás se abre como ruta del servidor.
    return ruta.replace("\\", "/").strip()


def _nuevo_archivo(db, sesion, nombre, extension, mime):
    empresa, proyecto, _ = _alcance(sesion)
    db.execute(
        """INSERT INTO carpetas(empresa_id,proyecto_id,nombre) VALUES (%s,%s,'Salidas de sesión')
           ON CONFLICT (proyecto_id,padre_id,nombre) DO NOTHING""", (empresa, proyecto),
    )
    return db.execute(
        """INSERT INTO archivos(empresa_id,proyecto_id,carpeta_id,nombre,extension,mime,creado_por)
           SELECT empresa_id,proyecto_id,id,%s,%s,%s,%s FROM carpetas
            WHERE (empresa_id,proyecto_id)=(%s,%s) AND padre_id IS NULL AND nombre='Salidas de sesión'
           RETURNING id""",
        (nombre, extension, mime, sesion["usuario_id"], empresa, proyecto),
    ).fetchone()["id"]


def subir(db, sesion, archivo, archivo_id, ruta, request):
    nombre = _nombre_archivo(archivo.filename)
    clave = _ruta(ruta if ruta is not None else nombre)
    if not clave or any(ord(c) < 32 or ord(c) == 127 for c in clave):
        raise HTTPException(400, "Identificá la ruta de salida que vas a incluir en el informe.")
    empresa, proyecto, sesion_id = _alcance(sesion)
    if archivo_id is not None and not db.execute(
        """SELECT id FROM archivos WHERE (empresa_id,proyecto_id,id)=(%s,%s,%s)
           AND en_papelera_en IS NULL FOR UPDATE""", (empresa, proyecto, archivo_id),
    ).fetchone():
        raise HTTPException(404, "Archivo no encontrado en el proyecto de la sesión.")
    subida = db.execute(
        """SELECT s.archivo_id,s.version_id,v.sha256 FROM sesion_archivos s
             JOIN versiones_archivo v ON (v.empresa_id,v.archivo_id,v.id)=(s.empresa_id,s.archivo_id,s.version_id)
            WHERE (s.empresa_id,s.proyecto_id,s.sesion_id,s.ruta)=(%s,%s,%s,%s)""",
        (empresa, proyecto, sesion_id, clave),
    ).fetchone()
    if subida is not None and archivo_id not in (None, subida["archivo_id"]):
        raise HTTPException(409, "Esa ruta ya se subió a otro archivo en esta sesión.")
    sha, tamano = almacen.guardar(archivo.file)
    if subida is not None:
        if subida["sha256"] != sha:
            raise HTTPException(409, "Esa ruta ya se subió con otro contenido.")
        return {k: subida[k] for k in ("archivo_id", "version_id")}

    mime = _mime_archivo(archivo)
    if archivo_id is None:
        archivo_id = _nuevo_archivo(db, sesion, nombre, PurePosixPath(nombre).suffix[1:].lower(), mime)
        numero = 1
    else:
        numero = db.execute(
            """SELECT coalesce(max(numero),0)+1 AS numero FROM versiones_archivo
                WHERE (empresa_id,archivo_id)=(%s,%s)""", (empresa, archivo_id),
        ).fetchone()["numero"]
    version_id = registrar_version(db, _actor(sesion), archivo_id, numero, sha, tamano, mime, origen="sesion")
    db.execute(
        """INSERT INTO sesion_archivos(empresa_id,proyecto_id,sesion_id,ruta,archivo_id,version_id)
           VALUES (%s,%s,%s,%s,%s,%s)""", (empresa, proyecto, sesion_id, clave, archivo_id, version_id),
    )
    resultado = {"archivo_id": archivo_id, "version_id": version_id}
    auditoria.registrar(db, _actor(sesion), "sesion.archivo_subido", proyecto_id=proyecto,
                        objeto="sesion", objeto_id=sesion_id, detalle=resultado, request=request)
    return resultado


def _salidas(db, sesion):
    return db.execute(
        """SELECT s.ruta,a.id AS archivo_id,a.nombre,v.id AS version_id,v.numero,v.mime,v.sha256,a.extension
             FROM sesion_archivos s
             JOIN archivos a ON (a.empresa_id,a.proyecto_id,a.id)=(s.empresa_id,s.proyecto_id,s.archivo_id)
             JOIN versiones_archivo v ON (v.empresa_id,v.archivo_id,v.id)=(s.empresa_id,s.archivo_id,s.version_id)
            WHERE (s.empresa_id,s.proyecto_id,s.sesion_id)=(%s,%s,%s)
            ORDER BY s.subido_en,s.ruta""", _alcance(sesion),
    ).fetchall()


def _estado_archivos(informe, subidos):
    por_ruta = {a["ruta"]: a for a in subidos}
    return [
        {
            "nombre": _nombre_archivo(salida["ruta"]),
            "descripcion": salida["descripcion"],
            "vinculado": por_ruta.get(_ruta(salida["ruta"])),
        }
        for salida in informe["archivos_salida"]
    ]


def detalle_panel(db, sesion):
    subidos = _salidas(db, sesion)
    informe = sesion["informe"]
    return {
        "archivos_subidos": subidos,
        "archivos_del_informe": _estado_archivos(informe, subidos) if informe else [],
    }


def error_informe(informe):
    error = next(_VALIDADOR.iter_errors(informe), None)
    if error is None:
        return None
    campo = ".".join(str(parte) for parte in error.absolute_path) or "raíz"
    return f"Informe inválido en {campo}. Revisá que respete el esquema de cierre."


def _markdown(titulo, secciones):
    lineas = [f"# {titulo}"]
    for nombre, parrafos in secciones:
        if parrafos:
            lineas.extend(("", f"## {nombre}"))
            for parrafo in parrafos:
                lineas.extend("> " + linea.replace("\t", "    ") for linea in parrafo.splitlines())
    return "\n".join(lineas)


def _pdf(titulo, secciones):
    # Renderiza los encabezados y el texto citado del Markdown de la sesión como contenido literal.
    pdf = FPDF()
    pdf.set_auto_page_break(True, 16)
    pdf.add_page()
    for linea in _markdown(titulo, secciones).splitlines():
        if linea.startswith("# "):
            pdf.set_font("Helvetica", "B", 15)
            _parrafo(pdf, linea[2:])
            pdf.set_font("Helvetica", size=10)
        elif linea.startswith("## "):
            _seccion(pdf, linea[3:], [""])
        elif linea.startswith("> "):
            _parrafo(pdf, linea[2:])
    return BytesIO(bytes(pdf.output()))


def _archivar_informe(db, usuario, proyecto, sesion, informe, subidos):
    archivos = [
        f"{a['nombre']}{' · no subido' if not a['vinculado'] else ''} · {a['descripcion']}"
        for a in _estado_archivos(informe, subidos)
    ]
    titulo = f"Sesión de trabajo N.º {sesion['id']}"
    pdf = _pdf(titulo, [
        ("Resumen", [informe["resumen"]]),
        ("Pasos", informe["pasos"]),
        ("Archivos informados", archivos),
        ("Verificaciones", informe["verificaciones"]),
        ("Pendientes", informe["pendientes"]),
        ("Lecciones propuestas", informe["lecciones_propuestas"]),
    ])
    sha, tamano = almacen.guardar(pdf)
    archivo_id, version_id = partes.archivar_adjunto(
        db, usuario, proyecto, "Bitácora", titulo + ".pdf", "pdf", "application/pdf", sha, tamano, origen="sesion",
    )
    for tipo in ("archivo.analizar", "archivo.indexar"):
        jobs.encolar(db, usuario["empresa_id"], tipo, {"version_id": version_id})
    return archivo_id, version_id


def _lecciones(db, usuario, sesion, informe):
    for numero, leccion in enumerate(informe["lecciones_propuestas"], 1):
        titulo = leccion.strip().partition("\n")[0][:120] or "Lección de la sesión"
        sha, _ = almacen.guardar(_pdf("Lección propuesta", [("Lección", [leccion])]))
        documento = db.execute(
            """INSERT INTO biblioteca_documentos
                 (empresa_id,titulo,tipo,version,sha256,nombre_archivo,subido_por,sesion_origen_id)
               VALUES (%s,%s,'leccion',%s,%s,%s,%s,%s) RETURNING id""",
            (usuario["empresa_id"], titulo, f"Sesión {sesion['id']}", sha,
             f"sesion-{sesion['id']}-leccion-{numero}.pdf", usuario["id"], sesion["id"]),
        ).fetchone()
        jobs.encolar(db, usuario["empresa_id"], "biblioteca.indexar", {"biblioteca_id": documento["id"]})


def _borrador_redes(db, usuario, proyecto, sesion, subidos):
    salidas_png = {(a["archivo_id"], a["sha256"]) for a in subidos
                   if a["extension"] == "png" and a["mime"] == "image/png"}
    if not proyecto["permite_difusion"] or not salidas_png:
        return
    disponibles = contenidos.fotos_difundibles(db, usuario, proyecto)
    claves = [f["clave"] for f in disponibles if f["origen"] == "archivo" and (f["id"], f["sha256"]) in salidas_png]
    if claves:
        db.execute(
            """INSERT INTO contenidos_redes(empresa_id,proyecto_id,tipo,titulo,fotos,creado_por)
               VALUES (%s,%s,'carrusel',%s,%s,%s)""",
            (usuario["empresa_id"], proyecto["id"], f"Salidas de sesión N.º {sesion['id']}",
             Jsonb(contenidos.seleccion(claves, disponibles)), usuario["id"]),
        )


def publicar(db, sesion, informe):
    usuario = _actor(sesion)
    empresa, proyecto_id, sesion_id = _alcance(sesion)
    proyecto = db.execute(
        "SELECT id,empresa_id,permite_difusion,now() AS cierre FROM proyectos WHERE (empresa_id,id)=(%s,%s) FOR SHARE",
        (empresa, proyecto_id),
    ).fetchone()
    subidos = _salidas(db, sesion)
    archivo_id, version_id = _archivar_informe(db, usuario, proyecto, sesion, informe, subidos)
    _lecciones(db, usuario, sesion, informe)
    _borrador_redes(db, usuario, proyecto, sesion, subidos)
    db.execute(
        """UPDATE sesiones_trabajo SET informe=%s,informe_archivo_id=%s,informe_fecha=%s
           WHERE (empresa_id,proyecto_id,id)=(%s,%s,%s)""",
        (Jsonb(informe), archivo_id, dia_local(proyecto["cierre"]), empresa, proyecto_id, sesion_id),
    )
    auditoria.registrar(db, usuario, "sesion.cerrada", proyecto_id=proyecto_id, objeto="sesion", objeto_id=sesion_id,
                        detalle={"informe_archivo_id": archivo_id, "informe_version_id": version_id})
