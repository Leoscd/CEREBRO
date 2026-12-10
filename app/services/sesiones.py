"""Estado del trabajo y aprobaciones de una sola decisión, ligado al dueño del dispositivo."""
import json
import logging

from fastapi import HTTPException
from fpdf.errors import FPDFException
from psycopg.types.json import Jsonb

from app import conector_hub, conector_protocolo as protocolo
from app.db import pool
from app.permisos import obtener_proyecto, puede_lanzar_sesion
from app.services import auditoria, cierre_sesion, notificaciones

ACTIVAS = ("pendiente", "en_curso", "esperando_aprobacion")
_LIMITE_EVENTO = 16 * 1024
_LOTE_EVENTOS = 100
log = logging.getLogger(__name__)


def ruta_sesion(codigo, sesion_id):
    return f"/proyecto/{codigo}/sesiones/{sesion_id}"


def del_usuario(db, usuario, proyecto, sesion_id, *, bloquear=False):
    bloqueo = " FOR UPDATE" if bloquear else ""
    sesion = db.execute(
        """SELECT * FROM sesiones_trabajo
           WHERE (empresa_id,proyecto_id,usuario_id,id)=(%s,%s,%s,%s)""" + bloqueo,
        (usuario["empresa_id"], proyecto["id"], usuario["id"], sesion_id),
    ).fetchone()
    if sesion is None:
        raise HTTPException(404, "Sesión no encontrada.")
    return sesion


def del_dispositivo(db, dispositivo, sesion_id):
    fila = db.execute(
        """SELECT s.*, p.codigo, u.rol_empresa, u.cliente_id
             FROM sesiones_trabajo s
             JOIN dispositivos d ON (d.empresa_id,d.usuario_id,d.id)=(s.empresa_id,s.usuario_id,s.dispositivo_id)
             JOIN proyectos p ON (p.empresa_id,p.id)=(s.empresa_id,s.proyecto_id)
             JOIN usuarios u ON (u.empresa_id,u.id)=(s.empresa_id,s.usuario_id)
            WHERE (s.empresa_id,s.usuario_id,s.dispositivo_id,s.id)=(%s,%s,%s,%s)
              AND d.revocado_en IS NULL AND u.activo
            FOR UPDATE OF s FOR SHARE OF d""",
        (dispositivo["empresa_id"], dispositivo["usuario_id"], dispositivo["id"], sesion_id),
    ).fetchone()
    if fila is None:
        raise HTTPException(404, "Sesión no encontrada.")
    usuario = {
        "id": fila["usuario_id"], "empresa_id": fila["empresa_id"], "rol_empresa": fila["rol_empresa"],
        "cliente_id": fila["cliente_id"],
    }
    proyecto = obtener_proyecto(db, usuario, fila["codigo"])
    if not puede_lanzar_sesion(usuario, proyecto):
        raise HTTPException(404, "Sesión no encontrada.")
    return fila


def equipos(usuario):
    return conector_hub.conectados(usuario["empresa_id"], usuario["id"])


def conectado(sesion):
    return any(d["id"] == sesion["dispositivo_id"]
               for d in conector_hub.conectados(sesion["empresa_id"], sesion["usuario_id"]))


def archivo_del_proyecto(db, proyecto, archivo_id):
    if archivo_id is None:
        return None
    archivo = db.execute(
        """SELECT id,nombre FROM archivos WHERE (empresa_id,proyecto_id,id)=(%s,%s,%s) AND en_papelera_en IS NULL""",
        (proyecto["empresa_id"], proyecto["id"], archivo_id),
    ).fetchone()
    if archivo is None:
        raise HTTPException(404, "Archivo no encontrado.")
    return archivo


def crear(db, usuario, proyecto, dispositivo_id, disciplina, pedido, archivo, request):
    conexion = conector_hub.para_sesion(dispositivo_id, usuario["empresa_id"], usuario["id"], disciplina)
    if conexion is None or not db.execute(
        """SELECT 1 FROM dispositivos WHERE (empresa_id,usuario_id,id)=(%s,%s,%s)
           AND revocado_en IS NULL FOR SHARE""",
        (usuario["empresa_id"], usuario["id"], dispositivo_id),
    ).fetchone():
        raise HTTPException(409, "Elegí una PC propia conectada y compatible con la disciplina.")
    fila = db.execute(
        """INSERT INTO sesiones_trabajo
             (empresa_id,proyecto_id,usuario_id,dispositivo_id,disciplina,pedido,archivo_id)
           VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
        (usuario["empresa_id"], proyecto["id"], usuario["id"], dispositivo_id, disciplina, pedido,
         archivo["id"] if archivo else None),
    ).fetchone()
    auditoria.registrar(db, usuario, "sesion.lanzada", proyecto_id=proyecto["id"], objeto="sesion",
                        objeto_id=fila["id"], detalle={"dispositivo_id": dispositivo_id}, request=request)
    return fila, conexion


def resultado_lanzamiento(db, sesion, enviado):
    db.execute(
        """UPDATE sesiones_trabajo SET estado=%s, error=%s,
                  iniciada_en=CASE WHEN %s THEN now() ELSE iniciada_en END,
                  terminada_en=CASE WHEN %s THEN terminada_en ELSE now() END
           WHERE (empresa_id,proyecto_id,id)=(%s,%s,%s) AND estado='pendiente'""",
        ("en_curso" if enviado else "fallida", None if enviado else "La PC se desconectó al iniciar.",
         enviado, enviado, sesion["empresa_id"], sesion["proyecto_id"], sesion["id"]),
    )


def detalle_panel(db, sesion):
    return {"sesion": sesion, "conectado": conectado(sesion), **cierre_sesion.detalle_panel(db, sesion)}


def estado_panel(db, sesion, desde):
    eventos = db.execute(
        """SELECT orden,tipo,datos,fecha FROM sesion_eventos WHERE sesion_id=%s AND orden>%s
           ORDER BY orden LIMIT %s""",
        (sesion["id"], desde, _LOTE_EVENTOS + 1),
    ).fetchall()
    aprobaciones = db.execute(
        """SELECT id,metodo,resumen FROM sesion_aprobaciones WHERE sesion_id=%s AND estado='pendiente'
           ORDER BY id LIMIT 20""",
        (sesion["id"],),
    ).fetchall() if sesion["estado"] in ACTIVAS else []
    return {"estado": sesion["estado"], "conectado": conectado(sesion), "error": sesion["error"],
            "eventos": eventos[:_LOTE_EVENTOS], "mas": len(eventos) > _LOTE_EVENTOS, "aprobaciones": aprobaciones}


def _cambiar_estado(db, sesion, estado, *, error=None):
    activa = estado in ACTIVAS
    db.execute(
        """UPDATE sesiones_trabajo SET estado=%s,error=%s,
                  iniciada_en=coalesce(iniciada_en,now()),
                  terminada_en=CASE WHEN %s THEN NULL ELSE now() END
           WHERE (empresa_id,proyecto_id,id)=(%s,%s,%s)""",
        (estado, error, activa, sesion["empresa_id"], sesion["proyecto_id"], sesion["id"]),
    )


def reconciliar(conexion, activas):
    dispositivo = conexion.dispositivo
    alcance = (dispositivo["empresa_id"], dispositivo["usuario_id"], dispositivo["id"])
    with pool().connection() as db:
        perdidas = db.execute(
            """SELECT s.id,s.empresa_id,s.proyecto_id
                 FROM sesiones_trabajo s
                 JOIN dispositivos d ON (d.empresa_id,d.usuario_id,d.id)=(s.empresa_id,s.usuario_id,s.dispositivo_id)
                 JOIN usuarios u ON (u.empresa_id,u.id)=(s.empresa_id,s.usuario_id)
                WHERE (s.empresa_id,s.usuario_id,s.dispositivo_id)=(%s,%s,%s)
                  AND s.estado=ANY(%s) AND s.id <> ALL(%s::bigint[])
                  AND d.revocado_en IS NULL AND u.activo
                ORDER BY s.id FOR UPDATE OF s FOR SHARE OF d""",
            (*alcance, list(ACTIVAS), activas),
        ).fetchall()
        if not conector_hub.vigente(conexion):
            return
        for sesion in perdidas:
            _cambiar_estado(db, sesion, "fallida", error="La PC se reinició o perdió la sesión durante el trabajo.")
            db.execute(
                """UPDATE sesion_aprobaciones SET estado='rechazada',decidida_en=now()
                   WHERE sesion_id=%s AND estado='pendiente'""",
                (sesion["id"],),
            )
            auditoria.registrar(db, None, "sesion.perdida", empresa_id=sesion["empresa_id"],
                                proyecto_id=sesion["proyecto_id"], objeto="sesion", objeto_id=sesion["id"])


def _agregar_evento(db, sesion, tipo, datos):
    texto = json.dumps(datos, ensure_ascii=False)
    if len(texto.encode()) > _LIMITE_EVENTO:
        datos = {"recortado": True, "texto": texto[:_LIMITE_EVENTO // 8]}
    db.execute(
        """INSERT INTO sesion_eventos(sesion_id,orden,tipo,datos)
           SELECT %s,coalesce(max(orden),0)+1,%s,%s FROM sesion_eventos WHERE sesion_id=%s""",
        (sesion["id"], tipo, Jsonb(datos), sesion["id"]),
    )


def _aceptable(mensaje):
    if mensaje.metodo == "item/fileChange/requestApproval":
        return bool(mensaje.resumen.ruta and mensaje.resumen.ruta.strip())
    if mensaje.metodo == "item/commandExecution/requestApproval":
        return bool(mensaje.resumen.comando and mensaje.resumen.comando.strip())
    if mensaje.metodo == "mcpServer/elicitation/request":
        r = mensaje.resumen
        return (mensaje.clase_mcp == "mcp_tool_call" and bool(r.herramienta and r.herramienta.strip())
                and bool(r.objetivo and r.objetivo.strip()) and r.argumentos is not None)
    return False


def _pedir_aprobacion(db, sesion, mensaje):
    aceptable = _aceptable(mensaje)
    estado = "pendiente" if aceptable else "rechazada"
    fila = db.execute(
        """INSERT INTO sesion_aprobaciones
             (sesion_id,pedido_id,metodo,resumen,estado,thread_id,turn_id,decidida_en)
           VALUES (%s,%s,%s,%s,%s,%s,%s,CASE WHEN %s THEN NULL ELSE now() END)
           ON CONFLICT (sesion_id,pedido_id) DO NOTHING RETURNING id""",
        (sesion["id"], Jsonb(mensaje.pedido_id), mensaje.metodo, Jsonb(mensaje.resumen.model_dump(exclude_none=True)),
         estado, mensaje.thread_id, mensaje.turn_id, aceptable),
    ).fetchone()
    if fila is None:
        return None
    if aceptable:
        _cambiar_estado(db, sesion, "esperando_aprobacion")
        notificaciones.notificar(
            db, sesion["empresa_id"], [sesion["usuario_id"]], "sesion_aprobacion",
            "Una sesión de trabajo espera tu aprobación.", ruta_sesion(sesion["codigo"], sesion["id"]),
        )
        return None
    auditoria.registrar(db, None, "sesion.aprobacion", empresa_id=sesion["empresa_id"],
                        proyecto_id=sesion["proyecto_id"], objeto="sesion", objeto_id=sesion["id"],
                        detalle={"aprobacion_id": fila["id"], "decision": "decline", "automatica": True})
    return protocolo.AprobacionRespuesta(sesion_id=sesion["id"], pedido_id=mensaje.pedido_id, decision="decline")


def decidir(db, usuario, sesion, aprobacion_id, decision, request):
    if sesion["estado"] not in ACTIVAS or not conectado(sesion):
        raise HTTPException(409, "La sesión ya no está activa en la PC.")
    resultado = "aprobada" if decision == "accept" else "rechazada"
    fila = db.execute(
        """UPDATE sesion_aprobaciones SET estado=%s,decidida_por=%s,decidida_en=now()
           WHERE sesion_id=%s AND id=%s AND estado='pendiente' RETURNING pedido_id""",
        (resultado, usuario["id"], sesion["id"], aprobacion_id),
    ).fetchone()
    if fila is None:
        raise HTTPException(409, "La aprobación ya se resolvió o no está pendiente.")
    if not db.execute(
        "SELECT 1 FROM sesion_aprobaciones WHERE sesion_id=%s AND estado='pendiente' LIMIT 1", (sesion["id"],),
    ).fetchone():
        _cambiar_estado(db, sesion, "en_curso")
    auditoria.registrar(db, usuario, "sesion.aprobacion", proyecto_id=sesion["proyecto_id"], objeto="sesion",
                        objeto_id=sesion["id"], detalle={"decision": decision, "aprobacion_id": aprobacion_id},
                        request=request)
    return protocolo.AprobacionRespuesta(sesion_id=sesion["id"], pedido_id=fila["pedido_id"], decision=decision)


def interrumpir(db, usuario, sesion, request):
    if sesion["estado"] not in ACTIVAS or not conectado(sesion):
        raise HTTPException(409, "La sesión ya no está activa en la PC.")
    _cambiar_estado(db, sesion, "interrumpida")
    auditoria.registrar(db, usuario, "sesion.interrumpida", proyecto_id=sesion["proyecto_id"], objeto="sesion",
                        objeto_id=sesion["id"], request=request)


def finalizar(db, sesion, mensaje):
    estado, error = mensaje.estado, mensaje.error
    if estado == "terminada":
        error = cierre_sesion.error_informe(mensaje.informe)
        if error is None:
            try:
                with db.transaction():
                    cierre_sesion.publicar(db, sesion, mensaje.informe)
            except (FPDFException, HTTPException, OSError, ValueError) as exc:
                log.warning("No se archivó el cierre de la sesión %s (%s)", sesion["id"], type(exc).__name__)
                error = "No se pudo archivar el informe de la sesión."
        if error is not None:
            estado = "fallida"
    _cambiar_estado(db, sesion, estado, error=error)
    _guardar_consumo(db, sesion, mensaje)


def _guardar_consumo(db, sesion, mensaje):
    entrada, salida = mensaje.tokens_entrada, mensaje.tokens_salida
    db.execute(
        """UPDATE sesiones_trabajo SET tokens_entrada=greatest(tokens_entrada,%s),
                                       tokens_salida=greatest(tokens_salida,%s)
           WHERE (empresa_id,proyecto_id,id)=(%s,%s,%s) AND (tokens_entrada<%s OR tokens_salida<%s)""",
        (entrada, salida, sesion["empresa_id"], sesion["proyecto_id"], sesion["id"], entrada, salida),
    )


def recibir(dispositivo, mensaje):
    with pool().connection() as db:
        try:
            sesion = del_dispositivo(db, dispositivo, mensaje.sesion_id)
        except HTTPException as error:
            if error.status_code != 404:
                raise
            log.warning("Mensaje de sesión ajena: dispositivo %s, sesión %s", dispositivo["id"], mensaje.sesion_id)
            return None
        if sesion["estado"] not in ACTIVAS:
            return None
        if mensaje.thread_id and sesion["thread_id"] and mensaje.thread_id != sesion["thread_id"]:
            log.warning("Hilo distinto en la sesión %s", sesion["id"])
            return None
        db.execute(
            """UPDATE sesiones_trabajo SET thread_id=coalesce(thread_id,%s), iniciada_en=coalesce(iniciada_en,now())
               WHERE (empresa_id,proyecto_id,id)=(%s,%s,%s)""",
            (mensaje.thread_id, sesion["empresa_id"], sesion["proyecto_id"], sesion["id"]),
        )
        if isinstance(mensaje, protocolo.Evento):
            _agregar_evento(db, sesion, mensaje.clase, mensaje.datos)
        elif isinstance(mensaje, protocolo.Consumo):
            _guardar_consumo(db, sesion, mensaje)
        elif isinstance(mensaje, protocolo.AprobacionPedida):
            return _pedir_aprobacion(db, sesion, mensaje)
        elif isinstance(mensaje, protocolo.SesionFin):
            finalizar(db, sesion, mensaje)
        return None
