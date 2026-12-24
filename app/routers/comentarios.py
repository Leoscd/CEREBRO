from fastapi import APIRouter, Depends, Request, Response

from app.db import db_dependency
from app.permisos import obtener_archivo
from app.security import check_csrf, require_user
from app.services import auditoria, comentarios

router = APIRouter(prefix="/archivos/{archivo_id}/comentarios")


@router.get("")
def listar(archivo_id: int, response: Response, user=Depends(require_user), db=Depends(db_dependency)):
    archivo = obtener_archivo(db, user, archivo_id)
    response.headers["Cache-Control"] = "private, no-store"
    return comentarios.listar(db, user, archivo)


def _confirmar(db, request, user, archivo, accion, comentario_id):
    auditoria.registrar(db, user, "comentario." + accion, proyecto_id=archivo["proyecto_id"],
                        objeto="comentario", objeto_id=comentario_id, request=request)
    db.commit()
    return {"id": comentario_id}


@router.post("")
def crear(archivo_id: int, datos: dict, request: Request, user=Depends(check_csrf), db=Depends(db_dependency)):
    archivo = obtener_archivo(db, user, archivo_id, bloquear=True)
    nuevo = comentarios.crear(db, user, archivo, datos)
    return _confirmar(db, request, user, archivo, "crear", nuevo)


@router.post("/{comentario_id}/responder")
def responder(archivo_id: int, comentario_id: int, datos: dict, request: Request,
              user=Depends(check_csrf), db=Depends(db_dependency)):
    archivo = obtener_archivo(db, user, archivo_id)
    padre = comentarios.hilo_visible(db, user, archivo, comentario_id)
    nuevo = comentarios.crear(db, user, archivo, datos, padre)
    return _confirmar(db, request, user, archivo, "responder", nuevo)


@router.post("/{comentario_id}/resolver")
def resolver(archivo_id: int, comentario_id: int, request: Request,
             user=Depends(check_csrf), db=Depends(db_dependency)):
    archivo = obtener_archivo(db, user, archivo_id)
    hilo = comentarios.hilo_visible(db, user, archivo, comentario_id)
    accion = comentarios.alternar(db, user, archivo, hilo)
    return _confirmar(db, request, user, archivo, accion, comentario_id)
