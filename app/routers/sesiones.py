from typing import Literal

from anyio import from_thread
from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from app import conector_hub, conector_protocolo as protocolo
from app.db import db_dependency
from app.formularios import id_opcional
from app.permisos import obtener_proyecto, puede_lanzar_sesion
from app.security import check_csrf, require_user
from app.services import sesiones
from app.templates import templates

router = APIRouter(prefix="/proyecto/{codigo}/sesiones")


class Decision(BaseModel):
    decision: Literal["accept", "decline"]


def _proyecto(db, usuario, codigo):
    p = obtener_proyecto(db, usuario, codigo)
    if not puede_lanzar_sesion(usuario, p):
        raise HTTPException(404, "Proyecto no encontrado.")
    return p


@router.get("/nueva")
def nueva(codigo: str, request: Request, archivo_id: int | None = Query(None, gt=0, le=2**63 - 1),
          user=Depends(require_user), db=Depends(db_dependency)):
    proyecto = _proyecto(db, user, codigo)
    return templates.TemplateResponse(request, "sesiones/nueva.html", {
        "user": user, "proyecto": proyecto, "equipos": sesiones.equipos(user),
        "archivo": sesiones.archivo_del_proyecto(db, proyecto, archivo_id),
    }, headers={"Cache-Control": "no-store"})


@router.post("")
def lanzar(codigo: str, request: Request, dispositivo_id: int = Form(gt=0, le=2**63 - 1),
           disciplina: protocolo.Disciplina = Form(), pedido: str = Form(min_length=1, max_length=8000),
           archivo_id: str = Form(""), user=Depends(check_csrf), db=Depends(db_dependency)):
    proyecto = _proyecto(db, user, codigo)
    pedido = pedido.strip()
    if not pedido or "\x00" in pedido:
        raise HTTPException(400, "Escribí el pedido de la sesión.")
    archivo = sesiones.archivo_del_proyecto(db, proyecto, id_opcional(archivo_id, "el archivo"))
    fila, conexion = sesiones.crear(db, user, proyecto, dispositivo_id, disciplina, pedido, archivo, request)
    db.commit()
    mensaje = protocolo.SesionIniciar(
        sesion_id=fila["id"], disciplina=disciplina, pedido=pedido,
        proyecto=protocolo.ProyectoSesion(codigo=proyecto["codigo"], nombre=proyecto["nombre"]),
        archivo=protocolo.ArchivoSesion(**archivo) if archivo else None,
    )
    enviado = from_thread.run(conector_hub.enviar, dispositivo_id, mensaje, conexion)
    sesiones.resultado_lanzamiento(db, fila, enviado)
    db.commit()
    if not enviado:
        raise HTTPException(409, "La PC se desconectó al iniciar la sesión.")
    ruta = sesiones.ruta_sesion(codigo, fila["id"])
    if request.headers.get("accept") == "application/json":
        return {"ruta": ruta}
    return RedirectResponse(ruta, status_code=303)


@router.get("/{sesion_id}")
def panel(codigo: str, sesion_id: protocolo.Id, request: Request, user=Depends(require_user),
          db=Depends(db_dependency)):
    proyecto = _proyecto(db, user, codigo)
    fila = sesiones.del_usuario(db, user, proyecto, sesion_id)
    return templates.TemplateResponse(request, "sesiones/panel.html", {
        "user": user, "proyecto": proyecto, "ruta": sesiones.ruta_sesion(codigo, sesion_id),
        "activa": fila["estado"] in sesiones.ACTIVAS, **sesiones.detalle_panel(db, fila),
    }, headers={"Cache-Control": "no-store"})


@router.get("/{sesion_id}/estado")
def estado(codigo: str, sesion_id: protocolo.Id, desde: int = Query(0, ge=0, le=2**63 - 1),
           user=Depends(require_user), db=Depends(db_dependency)):
    proyecto = _proyecto(db, user, codigo)
    fila = sesiones.del_usuario(db, user, proyecto, sesion_id)
    datos = sesiones.estado_panel(db, fila, desde)
    if fila["archivo_id"]:
        actual = db.execute(
            """SELECT v.numero FROM archivos a JOIN versiones_archivo v
               ON (v.empresa_id,v.archivo_id,v.id)=(a.empresa_id,a.id,a.version_actual_id)
               WHERE (a.empresa_id,a.proyecto_id,a.id)=(%s,%s,%s) AND a.en_papelera_en IS NULL""",
            (user["empresa_id"], proyecto["id"], fila["archivo_id"]),
        ).fetchone()
        datos["version_archivo"] = actual["numero"] if actual else None
    return datos


@router.post("/{sesion_id}/aprobaciones/{aprobacion_id}")
def decidir(codigo: str, sesion_id: protocolo.Id, aprobacion_id: protocolo.Id, datos: Decision, request: Request,
            user=Depends(check_csrf), db=Depends(db_dependency)):
    proyecto = _proyecto(db, user, codigo)
    fila = sesiones.del_usuario(db, user, proyecto, sesion_id, bloquear=True)
    respuesta = sesiones.decidir(db, user, fila, aprobacion_id, datos.decision, request)
    db.commit()
    if not from_thread.run(conector_hub.enviar, fila["dispositivo_id"], respuesta):
        raise HTTPException(409, "La decisión se registró. La PC se desconectó antes de recibirla.")
    return {"ok": True}


@router.post("/{sesion_id}/interrumpir")
def interrumpir(codigo: str, sesion_id: protocolo.Id, request: Request, user=Depends(check_csrf),
                db=Depends(db_dependency)):
    proyecto = _proyecto(db, user, codigo)
    fila = sesiones.del_usuario(db, user, proyecto, sesion_id, bloquear=True)
    sesiones.interrumpir(db, user, fila, request)
    mensaje = protocolo.SesionInterrumpir(sesion_id=sesion_id)
    if not from_thread.run(conector_hub.enviar, fila["dispositivo_id"], mensaje):
        raise HTTPException(409, "La PC se desconectó antes de recibir la interrupción.")
    db.commit()
    return {"ok": True}
