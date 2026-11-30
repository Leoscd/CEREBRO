"""Bandeja personal de notificaciones."""
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from fastapi.responses import JSONResponse, RedirectResponse
from psycopg import Connection

from app.db import db_dependency
from app.security import check_csrf, require_user
from app.services import notificaciones
from app.templates import templates

router = APIRouter(prefix="/notificaciones")
_PRIVADO = {"Cache-Control": "private, no-store"}


@router.get("")
def bandeja(request: Request, pagina: int = Query(1, ge=1, le=1_000_000),
           user=Depends(require_user), db: Connection = Depends(db_dependency)):
    filas, hay_siguiente = notificaciones.listar(db, user, pagina)
    return templates.TemplateResponse(request, "notificaciones.html", {
        "user": user, "filas": filas, "pagina": pagina, "hay_siguiente": hay_siguiente,
        "notificaciones_sin_leer": notificaciones.sin_leer(db, user),
    }, headers=_PRIVADO)


@router.get("/sin-leer")
def contador(user=Depends(require_user), db: Connection = Depends(db_dependency)):
    return JSONResponse({"cantidad": notificaciones.sin_leer(db, user)}, headers=_PRIVADO)


@router.post("/leer-todas")
def leer_todas(user=Depends(check_csrf), db: Connection = Depends(db_dependency)):
    notificaciones.marcar_todas(db, user)
    db.commit()
    return RedirectResponse("/notificaciones", 303)


@router.post("/{nid}/leer")
def leer(nid: int = Path(ge=1, le=2**63 - 1), user=Depends(check_csrf), db: Connection = Depends(db_dependency)):
    if not notificaciones.marcar(db, user, nid):
        raise HTTPException(404, "Notificación no encontrada.")
    db.commit()
    return RedirectResponse("/notificaciones", 303)
