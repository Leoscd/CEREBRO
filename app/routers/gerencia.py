"""Tablero de gerencia para administradores de la empresa."""
from fastapi import APIRouter, Depends, Request
from psycopg import Connection

from app.db import db_dependency
from app.security import require_admin
from app.services import gerencia
from app.services.tiempo import hoy_local
from app.templates import templates

router = APIRouter()


@router.get("/gerencia")
def tablero(request: Request, user=Depends(require_admin), db: Connection = Depends(db_dependency)):
    empresa = user["empresa_id"]
    return templates.TemplateResponse(request, "gerencia.html", {
        "user": user,
        "atrasos": gerencia.proyectos_atrasados(db, empresa, hoy_local()),
        "montos": gerencia.presupuesto_vs_gastado(db, empresa),
        "subas": gerencia.precios_que_subieron(db, empresa),
        "uso": gerencia.uso_ia(db, empresa),
        "actividad": gerencia.actividad_equipo(db, empresa),
    }, headers={"Cache-Control": "private, no-store"})
