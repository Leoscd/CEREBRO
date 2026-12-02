from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from app.db import db_dependency
from app.security import check_csrf, require_user
from app.services import auditoria, dispositivos, limitador
from app.templates import templates

router = APIRouter()
CUENTA = "/cuenta/dispositivos"


class Vinculacion(BaseModel):
    codigo: str
    nombre_equipo: str = Field(min_length=1, max_length=120)


def _panel(request, user, db, codigo=None):
    return templates.TemplateResponse(
        request, "dispositivos.html", {"user": user, "dispositivos": dispositivos.listar(db, user), "codigo": codigo},
        headers={"Cache-Control": "no-store"},
    )


@router.get(CUENTA)
def cuenta_dispositivos(request: Request, user=Depends(require_user), db=Depends(db_dependency)):
    return _panel(request, user, db)


@router.post(CUENTA + "/codigo")
def codigo_dispositivo(request: Request, user=Depends(check_csrf), db=Depends(db_dependency)):
    codigo = dispositivos.generar_codigo(db, user)
    db.commit()
    return _panel(request, user, db, codigo)


@router.post(CUENTA + "/{dispositivo_id}/revocar")
def revocar_dispositivo(dispositivo_id: int, request: Request, user=Depends(check_csrf), db=Depends(db_dependency)):
    if dispositivos.revocar(db, user, dispositivo_id) is None:
        raise HTTPException(404, "Dispositivo no encontrado")
    auditoria.registrar(db, user, "dispositivo.revocado", objeto="dispositivo", objeto_id=dispositivo_id, request=request)
    db.commit()
    return RedirectResponse(CUENTA, status_code=303)


@router.post("/conector/vincular")
def vincular(datos: Vinculacion, request: Request, db=Depends(db_dependency)):
    if limitador.bloqueado(request):
        raise HTTPException(429, limitador.MENSAJE)
    nombre = datos.nombre_equipo.strip()
    if not nombre or any(ord(c) < 32 for c in nombre):
        raise HTTPException(400, "Ingresá el nombre del equipo.")
    resultado = dispositivos.canjear(db, datos.codigo, nombre)
    if resultado is None:
        limitador.registrar_fallo(request)
        raise HTTPException(400, "Código de vinculación inválido o vencido.")
    token, dispositivo = resultado
    usuario = {"id": dispositivo["usuario_id"], "empresa_id": dispositivo["empresa_id"]}
    auditoria.registrar(
        db, usuario, "dispositivo.vinculado", objeto="dispositivo", objeto_id=dispositivo["id"], request=request
    )
    db.commit()
    return {"token": token}


def dispositivo_actual(authorization: str = Header(""), db=Depends(db_dependency)):
    dispositivo = dispositivos.autenticar(db, authorization)
    if dispositivo is None:
        raise HTTPException(401, "Dispositivo inválido o revocado.", headers={"WWW-Authenticate": "Bearer"})
    db.commit()
    return dispositivo


@router.get("/conector/yo")
def yo(dispositivo=Depends(dispositivo_actual)):
    return dispositivo
