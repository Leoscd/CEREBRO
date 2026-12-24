"""Avisos internos, acotados a la empresa y a la persona destinataria."""
from app.permisos import puede_escribir_en_proyecto


def notificar(db, empresa_id, usuario_ids, tipo, texto, enlace):
    if (not enlace.startswith("/") or enlace.startswith("//") or "\\" in enlace
            or any(ord(c) < 32 or ord(c) == 127 for c in enlace)):
        raise ValueError("La notificación requiere una ruta interna.")
    if usuario_ids:
        db.execute(
            """INSERT INTO notificaciones(empresa_id,usuario_id,tipo,texto,enlace)
               SELECT u.empresa_id,u.id,%s,%s,%s FROM usuarios u
                WHERE u.empresa_id=%s AND u.id=ANY(%s::bigint[]) AND u.activo""",
            (tipo, texto, enlace, empresa_id, usuario_ids),
        )


def _equipo(db, usuario, proyecto):
    return db.execute(
        """SELECT u.id,u.rol_empresa,m.rol AS mi_rol
             FROM usuarios u LEFT JOIN proyecto_miembros m ON m.usuario_id=u.id AND m.proyecto_id=%s
            WHERE u.empresa_id=%s AND u.activo AND u.id<>%s
              AND (u.rol_empresa='admin' OR (u.rol_empresa='miembro' AND m.usuario_id IS NOT NULL))""",
        (proyecto["id"], usuario["empresa_id"], usuario["id"]),
    ).fetchall()


def parte_confirmado(db, usuario, proyecto, parte):
    ids = [u["id"] for u in _equipo(db, usuario, proyecto)]
    notificar(db, usuario["empresa_id"], ids, "parte_confirmado",
              f"Parte de obra confirmado · N.º {parte['numero']}",
              f"/proyecto/{proyecto['codigo']}/obra/bitacora")


def comentario(db, usuario, archivo):
    ids = [u["id"] for u in _equipo(db, usuario, {"id": archivo["proyecto_id"]})
           if puede_escribir_en_proyecto(u, u)]
    notificar(db, usuario["empresa_id"], ids, "comentario", "Hay un nuevo comentario en el archivo.",
              f"/archivos/{archivo['id']}#comentarios")


def redes_listo(db, usuario, proyecto, contenido_id):
    ids = [u["id"] for u in _equipo(db, usuario, proyecto)
           if u["mi_rol"] and puede_escribir_en_proyecto(u, u)]
    notificar(db, usuario["empresa_id"], ids, "redes_listo", "Hay un contenido de redes listo para publicar.",
              f"/proyecto/{proyecto['codigo']}/redes/{contenido_id}")


def aprobacion_pendiente(db, usuario, proyecto, slug):
    base = f"/proyecto/{proyecto['codigo']}"
    if slug == "obra":
        enlace = base + "/obra#panel-agente"
    elif slug.startswith("redes:"):
        enlace = base + f"/redes/{slug.partition(':')[2]}#panel-agente"
    elif slug == "presupuestos":
        # El agente comparte la conversación entre las fichas de presupuesto del proyecto.
        fila = db.execute(
            "SELECT id FROM presupuestos WHERE empresa_id=%s AND proyecto_id=%s ORDER BY id DESC LIMIT 1",
            (usuario["empresa_id"], proyecto["id"]),
        ).fetchone()
        enlace = f"/presupuestos/{fila['id']}#panel-agente" if fila else base + "/presupuestos"
    else:
        enlace = base
    # La propuesta del agente requiere una decisión de quien la solicitó.
    notificar(db, usuario["empresa_id"], [usuario["id"]], "aprobacion_pendiente",
              "Tenés una propuesta del agente pendiente de aprobación.", enlace)


def sin_leer(db, usuario):
    cantidad = db.execute(
        """SELECT count(*) AS cantidad FROM (
               SELECT 1 FROM notificaciones WHERE empresa_id=%s AND usuario_id=%s AND leida_en IS NULL LIMIT 100
           ) pendientes""",
        (usuario["empresa_id"], usuario["id"]),
    ).fetchone()["cantidad"]
    return cantidad if cantidad < 100 else "99+"


def listar(db, usuario, pagina):
    filas = db.execute(
        """SELECT id,texto,enlace,creada_en,leida_en FROM notificaciones
            WHERE empresa_id=%s AND usuario_id=%s ORDER BY id DESC LIMIT 21 OFFSET %s""",
        (usuario["empresa_id"], usuario["id"], (pagina - 1) * 20),
    ).fetchall()
    return filas[:20], len(filas) > 20


def marcar(db, usuario, notificacion_id):
    return db.execute(
        """UPDATE notificaciones SET leida_en=coalesce(leida_en,now())
            WHERE empresa_id=%s AND usuario_id=%s AND id=%s""",
        (usuario["empresa_id"], usuario["id"], notificacion_id),
    ).rowcount == 1


def marcar_todas(db, usuario):
    db.execute(
        """UPDATE notificaciones SET leida_en=now()
            WHERE empresa_id=%s AND usuario_id=%s AND leida_en IS NULL""",
        (usuario["empresa_id"], usuario["id"]),
    )
