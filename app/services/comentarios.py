"""Hilos de un archivo ya autorizado por obtener_archivo."""
from sys import float_info

from fastapi import HTTPException
from psycopg.types.json import Jsonb

from app.permisos import es_cliente, puede_escribir_en_proyecto
from app.services import notificaciones


def _finito(n):
    return type(n) in (int, float) and abs(n) <= float_info.max


def _rectangulo(r):
    if not isinstance(r, list) or len(r) != 4 or not all(map(_finito, r)):
        return False
    x, y, ancho, alto = r
    return x >= 0 and y >= 0 and ancho > 0 and alto > 0 and x + ancho <= 1 and y + alto <= 1


def ancla_valida(a):
    if a is None:
        return True
    if not isinstance(a, dict):
        return False
    tipo = a.get("tipo")
    if tipo == "pdf" and "rects" in a:
        rects = a["rects"]
        return (a.keys() == {"tipo", "pagina", "rects"} and type(a["pagina"]) is int and a["pagina"] > 0
                and isinstance(rects, list) and 1 <= len(rects) <= 50 and all(map(_rectangulo, rects)))
    if tipo == "modelo":
        p, elemento = a.get("punto"), a.get("elemento")
        return (a.keys() == {"tipo", "punto", "elemento"} and isinstance(p, list)
                and len(p) == 3 and all(map(_finito, p))
                and (elemento is None or isinstance(elemento, str) and 0 < len(elemento.strip()) <= 64))
    x, y = a.get("x"), a.get("y")
    if not (_finito(x) and _finito(y)):
        return False
    if tipo == "plano":
        return a.keys() == {"tipo", "x", "y"}
    if not (0 <= x <= 1 and 0 <= y <= 1):
        return False
    if tipo == "imagen":
        return a.keys() == {"tipo", "x", "y"}
    return (tipo == "pdf" and a.keys() == {"tipo", "pagina", "x", "y"}
            and type(a["pagina"]) is int and a["pagina"] > 0)


def puede_resolver(user, archivo, hilo):
    return hilo["autor_id"] == user["id"] or puede_escribir_en_proyecto(user, archivo)


def listar(db, user, archivo):
    filas = db.execute(
        """SELECT c.id, c.padre_id, c.autor_id, u.nombre AS autor, c.texto, c.ancla, c.numero,
                  c.visible_cliente, c.creado_en, c.resuelto_en, v.numero AS version, v.id<>%s AS anterior
           FROM comentarios_archivo c
           JOIN usuarios u ON (u.empresa_id,u.id)=(c.empresa_id,c.autor_id)
           JOIN versiones_archivo v ON (v.empresa_id,v.archivo_id,v.id)=(c.empresa_id,c.archivo_id,c.version_id)
           WHERE c.empresa_id=%s AND c.archivo_id=%s AND (c.visible_cliente OR NOT %s)
           ORDER BY c.id""", (archivo["version_actual_id"], user["empresa_id"], archivo["id"], es_cliente(user)),
    )
    hilos = {}
    for fila in filas:
        if fila["padre_id"] is None:
            fila["puede_resolver"] = puede_resolver(user, archivo, fila)
            fila["respuestas"] = []
            hilos[fila["id"]] = fila
        else:
            hilos[fila["padre_id"]]["respuestas"].append(fila)
    return list(hilos.values())


def hilo_visible(db, user, archivo, comentario_id):
    hilo = db.execute(
        """SELECT id, autor_id, version_id, visible_cliente, resuelto_en FROM comentarios_archivo
           WHERE empresa_id=%s AND archivo_id=%s AND id=%s AND padre_id IS NULL
             AND (visible_cliente OR NOT %s) FOR UPDATE""",
        (user["empresa_id"], archivo["id"], comentario_id, es_cliente(user)),
    ).fetchone()
    if not hilo:
        raise HTTPException(404, "No se encontró el comentario")
    return hilo


def crear(db, user, archivo, datos, padre=None):
    texto = datos.get("texto")
    if not isinstance(texto, str) or not texto.strip() or len(texto) > 2000 or "\x00" in texto:
        raise HTTPException(422, "Escribí entre 1 y 2.000 caracteres")
    empresa, aid = user["empresa_id"], archivo["id"]
    numero = ancla = None
    if padre:
        version_id, visible = padre["version_id"], padre["visible_cliente"]
    else:
        ancla = datos.get("ancla")
        visible = datos.get("visible_cliente", False)
        if not ancla_valida(ancla) or type(visible) is not bool:
            raise HTTPException(422, "Marca o visibilidad inválida")
        visible = visible or es_cliente(user)
        version = datos.get("version")
        if type(version) is not int or not 1 <= version <= 2147483647:
            raise HTTPException(404, "Versión no encontrada")
        fila = db.execute(
            "SELECT id FROM versiones_archivo WHERE empresa_id=%s AND archivo_id=%s AND numero=%s",
            (empresa, aid, version),
        ).fetchone()
        if not fila:
            raise HTTPException(404, "Versión no encontrada")
        version_id = fila["id"]
        # El bloqueo del archivo serializa el correlativo de los hilos.
        numero = db.execute(
            "SELECT coalesce(max(numero),0)+1 AS n FROM comentarios_archivo WHERE empresa_id=%s AND archivo_id=%s",
            (empresa, aid),
        ).fetchone()["n"]
    nuevo = db.execute(
        """INSERT INTO comentarios_archivo
           (empresa_id,proyecto_id,archivo_id,version_id,numero,autor_id,ancla,texto,padre_id,visible_cliente)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
        (empresa, archivo["proyecto_id"], aid, version_id, numero, user["id"], Jsonb(ancla) if ancla else None,
         texto.strip(), padre["id"] if padre else None, visible),
    ).fetchone()
    notificaciones.comentario(db, user, archivo)
    return nuevo["id"]


def alternar(db, user, archivo, hilo):
    if not puede_resolver(user, archivo, hilo):
        raise HTTPException(403, "No podés resolver este hilo")
    resolver = hilo["resuelto_en"] is None
    db.execute(
        """UPDATE comentarios_archivo SET resuelto_en=CASE WHEN %s THEN now() END, resuelto_por=%s
           WHERE empresa_id=%s AND archivo_id=%s AND id=%s""",
        (resolver, user["id"] if resolver else None, user["empresa_id"], archivo["id"], hilo["id"]),
    )
    return "resolver" if resolver else "reabrir"
