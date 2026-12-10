import logging
from collections import deque
from time import monotonic

from fastapi import (
    APIRouter, Depends, File, Form, Header, HTTPException, Request, UploadFile, WebSocket, WebSocketDisconnect,
)
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import RedirectResponse, Response
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from app import conector_hub, conector_protocolo as protocolo
from app.db import db_dependency, pool
from app.formularios import id_opcional
from app.security import check_csrf, require_user
from app.services import auditoria, cierre_sesion, dispositivos, kit, limitador, sesiones
from app.templates import templates

router = APIRouter()
CUENTA = "/cuenta/dispositivos"
log = logging.getLogger(__name__)


class Vinculacion(BaseModel):
    codigo: str
    nombre_equipo: str = Field(min_length=1, max_length=120)


def _panel(request, user, db, codigo=None):
    estados = {
        dispositivo["id"]: "Pausado" if dispositivo["capacidades"].get("pausado") else "Conectado"
        for dispositivo in conector_hub.conectados(user["empresa_id"], user["id"])
    }
    return templates.TemplateResponse(
        request, "dispositivos.html",
        {"user": user, "dispositivos": dispositivos.listar(db, user), "codigo": codigo, "estados": estados},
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
async def revocar_dispositivo(dispositivo_id: int, request: Request, user=Depends(check_csrf),
                              db=Depends(db_dependency)):
    if dispositivos.revocar(db, user, dispositivo_id) is None:
        raise HTTPException(404, "Dispositivo no encontrado")
    auditoria.registrar(db, user, "dispositivo.revocado", objeto="dispositivo", objeto_id=dispositivo_id, request=request)
    db.commit()
    await conector_hub.revocar(dispositivo_id)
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


@router.get("/conector/kit")
def descargar_kit(version: str | None = None, dispositivo=Depends(dispositivo_actual)):
    actual = kit.version_actual()
    headers = {"X-Kit-Version": actual, "Cache-Control": "private, no-store"}
    if version == actual:
        return Response(status_code=304, headers=headers)
    datos, sha256 = kit.paquete(actual)
    return Response(datos, media_type="application/zip", headers=headers | {"X-Kit-SHA256": sha256})


@router.post("/conector/sesiones/{sesion_id}/archivos")
def subir_archivo_sesion(sesion_id: protocolo.Id, request: Request, archivo: UploadFile = File(),
                        archivo_id: str = Form(""),
                        ruta: str = Form("", max_length=1024),
                        dispositivo=Depends(dispositivo_actual), db=Depends(db_dependency)):
    sesion = sesiones.del_dispositivo(db, dispositivo, sesion_id)
    if sesion["estado"] not in sesiones.ACTIVAS:
        raise HTTPException(409, "La sesión ya está cerrada.")
    destino = id_opcional(archivo_id, "el archivo")
    resultado = cierre_sesion.subir(db, sesion, archivo, destino, ruta or None, request)
    db.commit()
    return resultado


def _autenticar_canal(authorization):
    with pool().connection() as db:
        return dispositivos.autenticar(db, authorization)


def _contacto(dispositivo, capacidades=None):
    alcance = (dispositivo["empresa_id"], dispositivo["usuario_id"], dispositivo["id"])
    with pool().connection() as db:
        return db.execute(
            """UPDATE dispositivos d SET capacidades=coalesce(%s, capacidades), ultimo_contacto_en=now()
               WHERE (empresa_id,usuario_id,id)=(%s,%s,%s) AND revocado_en IS NULL
                 AND EXISTS (SELECT 1 FROM usuarios u WHERE (u.empresa_id,u.id)=(d.empresa_id,d.usuario_id)
                             AND u.activo) RETURNING id""",
            (Jsonb(capacidades) if capacidades is not None else None, *alcance),
        ).fetchone() is not None


async def _recibir_sesion(conexion, mensaje):
    respuesta = await run_in_threadpool(sesiones.recibir, conexion.dispositivo, mensaje)
    if respuesta is not None:
        await conexion.enviar(respuesta)


manejadores = dict.fromkeys(("evento", "consumo", "aprobacion_pedida", "sesion_fin"), _recibir_sesion)


@router.websocket("/conector/ws")
async def canal(websocket: WebSocket):
    """La PC envía Authorization: Bearer en el handshake, incluidos los reintentos."""
    dispositivo = await run_in_threadpool(_autenticar_canal, websocket.headers.get("authorization", ""))
    await websocket.accept()
    if dispositivo is None:
        await websocket.close(code=4401)
        return
    conexion = await conector_hub.registrar(websocket, dispositivo)
    invalidos = deque()
    try:
        # Cubre una revocación en paralelo con la aceptación del handshake.
        if not await run_in_threadpool(_contacto, dispositivo):
            await conexion.cerrar(4401)
            return
        while conector_hub.vigente(conexion):
            trama = await websocket.receive()
            if trama["type"] == "websocket.disconnect":
                break
            texto = trama.get("text")
            tamano = len(texto.encode("utf-8")) if texto is not None else len(trama.get("bytes") or b"")
            if tamano > protocolo.MAX_BYTES:
                await conexion.cerrar(1009)
                break
            try:
                mensaje = protocolo.validar(texto) if texto is not None else None
                if mensaje is None:
                    raise ValueError("Se esperaba un mensaje de texto")
            except ValueError:
                ahora = monotonic()
                while invalidos and invalidos[0] <= ahora - 60:
                    invalidos.popleft()
                invalidos.append(ahora)
                log.warning("Mensaje inválido del conector %s", dispositivo["id"])
                if len(invalidos) > 20:
                    await conexion.cerrar(4400)
                    break
                continue
            if not conector_hub.vigente(conexion):
                break
            if isinstance(mensaje, protocolo.Hola):
                capacidades = mensaje.capacidades.model_dump(exclude_none=True)
                if not await run_in_threadpool(_contacto, dispositivo, capacidades):
                    await conexion.cerrar(4401)
                    break
                if not conector_hub.vigente(conexion):
                    break
                if mensaje.sesiones_activas is not None:
                    await run_in_threadpool(sesiones.reconciliar, dispositivo, mensaje.sesiones_activas)
                conector_hub.actualizar_capacidades(conexion, capacidades)
            elif manejador := manejadores.get(mensaje.tipo):
                await manejador(conexion, mensaje)
    except WebSocketDisconnect:
        pass
    finally:
        conector_hub.quitar(conexion)
