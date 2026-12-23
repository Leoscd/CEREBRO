"""Exportación de un proyecto a ZIP con nombres aptos para Windows."""
import csv
import re
from collections import defaultdict
from io import TextIOWrapper
from pathlib import PurePosixPath
from zipfile import ZIP_DEFLATED, ZipFile

from fastapi import HTTPException

from app import config
from app.permisos import archivos_visibles_sql, es_cliente
from app.services import almacen, tiempo


def _nombre(valor):
    limpio = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", valor).rstrip(" .") or "_"
    base = limpio.split(".")[0].rstrip().upper()
    if re.fullmatch(r"CON|PRN|AUX|NUL|(?:COM|LPT)[1-9¹²³]", base):
        return "_" + limpio
    return limpio


def _unico(usados, nombre):
    candidato = nombre
    extension = PurePosixPath(nombre).suffix
    numero = 1
    while candidato.casefold() in usados:
        numero += 1
        candidato = f"{nombre.removesuffix(extension)} ({numero}){extension}"
    usados.add(candidato.casefold())
    return candidato


def _carpetas(db, user, proyecto, versiones, usados):
    filas = db.execute(
        """SELECT id, padre_id, nombre FROM carpetas
           WHERE empresa_id=%s AND proyecto_id=%s ORDER BY id""",
        (user["empresa_id"], proyecto["id"]),
    ).fetchall()
    por_id = {fila["id"]: fila for fila in filas}
    rutas = {None: ""}

    def incluir(clave):
        if clave not in rutas:
            fila = por_id[clave]
            padre = incluir(fila["padre_id"])
            rutas[clave] = padre + _unico(usados[padre], _nombre(fila["nombre"])) + "/"
        return rutas[clave]

    if es_cliente(user):
        for version in versiones:
            incluir(version["carpeta_id"])
    else:
        for clave in por_id:
            incluir(clave)
    return rutas


def _versiones(db, user, proyecto, todas):
    condicion, params = archivos_visibles_sql(user)
    return db.execute(
        f"""SELECT a.id, a.nombre, a.carpeta_id, v.id=a.version_actual_id AS vigente,
                   v.numero, v.creada_en, u.nombre AS autor, v.origen, v.tamano_bytes, v.sha256
              FROM archivos a
              JOIN versiones_archivo v ON (v.empresa_id, v.archivo_id)=(a.empresa_id, a.id)
              LEFT JOIN usuarios u ON (u.empresa_id, u.id)=(v.empresa_id, v.subida_por)
             WHERE a.proyecto_id=%s AND a.version_actual_id IS NOT NULL
               AND (%s OR v.id=a.version_actual_id) AND {condicion}
             ORDER BY a.id, v.numero""",
        [proyecto["id"], todas, *params],
    ).fetchall()


def _celda(valor):
    # No interpretar texto ingresado por usuarios como una fórmula en Excel.
    return "'" + valor if valor.lstrip().startswith(("=", "+", "-", "@")) else valor


def armar(db, user, proyecto, todas, temporal):
    versiones = _versiones(db, user, proyecto, todas)
    total = sum(v["tamano_bytes"] for v in versiones)
    limite = config.ARCHIVO_MAX_MB * 4
    if total > limite * 1024 * 1024:
        raise HTTPException(413, f"La descarga supera el máximo de {limite} MB. Descargá los archivos por separado.")
    raiz = _nombre(f"{proyecto['codigo']} {proyecto['nombre']}") + "/"
    usados = defaultdict(set)
    usados[""].update({"indice.csv", "_versiones"})
    carpetas = _carpetas(db, user, proyecto, versiones, usados)
    nombres = {}
    with ZipFile(temporal, "w", compression=ZIP_DEFLATED, allowZip64=True) as z:
        for carpeta in carpetas.values():
            z.mkdir(raiz + carpeta)
        for v in versiones:
            carpeta = carpetas[v["carpeta_id"]]
            if v["id"] not in nombres:
                nombres[v["id"]] = _unico(usados[carpeta], _nombre(v["nombre"]))
            nombre = nombres[v["id"]]
            if not v["vigente"]:
                ext = PurePosixPath(nombre).suffix
                nombre = f"{nombre.removesuffix(ext)}_v{v['numero']}{ext}"
                carpeta = "_versiones/" + carpeta
            v["ruta"] = carpeta + nombre
            try:
                z.write(almacen.ruta(v["sha256"]), raiz + v["ruta"])
            except FileNotFoundError as error:
                raise HTTPException(404, "Falta un archivo del proyecto. No se generó el ZIP.") from error
        with z.open(raiz + "indice.csv", "w") as salida, TextIOWrapper(
            salida, encoding="utf-8-sig", newline=""
        ) as texto:
            indice = csv.writer(texto, delimiter=";")
            indice.writerow(["Ruta", "Versión", "Fecha", "Autor", "Origen", "Tamaño (bytes)", "SHA-256"])
            for v in versiones:
                indice.writerow([_celda(v["ruta"]), v["numero"], tiempo.a_local(v["creada_en"]).isoformat(),
                                 _celda(v["autor"] or ""), v["origen"], v["tamano_bytes"], v["sha256"]])
    temporal.seek(0)
    return {"archivos": len(versiones), "bytes": total}
