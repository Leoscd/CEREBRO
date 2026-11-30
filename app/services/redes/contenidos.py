from fastapi import HTTPException

from app.permisos import es_cliente, obtener_proyecto, puede_escribir_en_proyecto
from app.routers.archivos import _tipo_de_vista
from app.services import almacen


def proyecto_redes(db, user, codigo, *, bloquear=False):
    proyecto = obtener_proyecto(db, user, codigo)
    if es_cliente(user) or not puede_escribir_en_proyecto(user, proyecto):
        raise HTTPException(404, "Proyecto no encontrado.")
    if bloquear:
        proyecto["permite_difusion"] = db.execute(
            "SELECT permite_difusion FROM proyectos WHERE empresa_id=%s AND id=%s FOR SHARE",
            (user["empresa_id"], proyecto["id"]),
        ).fetchone()["permite_difusion"]
    return proyecto


def obtener(db, proyecto, contenido_id, *, bloquear=False):
    lock = " FOR UPDATE" if bloquear else ""
    fila = db.execute("SELECT * FROM contenidos_redes WHERE empresa_id=%s AND proyecto_id=%s AND id=%s" + lock,
                      (proyecto["empresa_id"], proyecto["id"], contenido_id)).fetchone()
    if fila is None:
        raise HTTPException(404, "Contenido no encontrado.")
    return fila


def fotos_difundibles(db, user, proyecto):
    alcance = (user["empresa_id"], proyecto["id"])
    autorizado = db.execute("SELECT permite_difusion FROM proyectos WHERE empresa_id=%s AND id=%s", alcance).fetchone()
    if not autorizado or not autorizado["permite_difusion"]:
        return []
    filas = db.execute("""
        SELECT 'foto_obra' AS origen, f.id, f.sha256, f.reporte_id, a.extension, v.mime,
               coalesce(nullif(f.descripcion,''),a.nombre) AS descripcion
        FROM fotos_obra f JOIN reportes_obra r ON (r.empresa_id,r.proyecto_id,r.id)=(f.empresa_id,f.proyecto_id,f.reporte_id)
        JOIN archivos a ON (a.empresa_id,a.proyecto_id,a.id)=(f.empresa_id,f.proyecto_id,f.archivo_id)
        JOIN versiones_archivo v ON (v.empresa_id,v.archivo_id,v.id)=(f.empresa_id,f.archivo_id,f.version_id)
        WHERE f.empresa_id=%s AND f.proyecto_id=%s AND r.estado='confirmado' AND a.en_papelera_en IS NULL
        UNION ALL
        SELECT 'archivo', a.id, v.sha256, NULL, a.extension, v.mime, a.nombre
        FROM archivos a JOIN versiones_archivo v ON (v.empresa_id,v.archivo_id,v.id)=(a.empresa_id,a.id,a.version_actual_id)
        WHERE a.empresa_id=%s AND a.proyecto_id=%s AND a.en_papelera_en IS NULL AND v.mime LIKE 'image/%%'
          AND NOT EXISTS (SELECT 1 FROM fotos_obra f WHERE f.empresa_id=a.empresa_id AND f.archivo_id=a.id)
        ORDER BY origen,id
        """, alcance + alcance)
    fotos = []
    for fila in filas:
        if _tipo_de_vista(almacen.ruta(fila["sha256"]), fila["mime"], fila["extension"]) != "imagen":
            continue
        fid = fila["id"]
        url = (f"/proyecto/{proyecto['codigo']}/obra/partes/{fila['reporte_id']}/fotos/{fid}"
               if fila["origen"] == "foto_obra" else f"/archivos/{fid}/contenido")
        fotos.append(fila | {"url": url, "clave": f"{fila['origen']}:{fid}"})
    return fotos


def seleccion(claves, disponibles):
    por_clave = {f["clave"]: f for f in disponibles}
    if any(k not in por_clave for k in claves):
        raise HTTPException(400, "La selección contiene una foto que no está disponible para difusión.")
    return [{campo: por_clave[k][campo] for campo in ("origen", "id", "sha256")} for k in dict.fromkeys(claves)]


def vigentes(contenido, disponibles):
    por_version = {(f["origen"], f["id"], f["sha256"]): f for f in disponibles}
    return [por_version[k] for f in contenido["fotos"] if (k := (f["origen"], f["id"], f["sha256"])) in por_version]


def exigir_editable(contenido):
    if contenido["estado"] == "publicado":
        raise HTTPException(409, "El contenido ya fue publicado.")
