from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse, Response
from psycopg import Connection
from psycopg.types.json import Jsonb

from app.db import db_dependency
from app.security import check_csrf, require_user
from app.services import almacen, auditoria, notificaciones
from app.services.redes import carrusel, contenidos
from app.templates import templates

router = APIRouter(prefix="/proyecto/{codigo}/redes")
_PRIVADO = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}


def _ruta(p):
    return f"/proyecto/{p['codigo']}/redes"


def _guardar(db, user, p, cid, accion, request):
    auditoria.registrar(db, user, "redes." + accion, proyecto_id=p["id"], objeto="contenido_redes",
                        objeto_id=cid, request=request)
    db.commit()
    return RedirectResponse(f"{_ruta(p)}/{cid}", 303)


def _campos(db, user, p, titulo, texto, hashtags, fotos):
    if not titulo.strip():
        raise HTTPException(400, "Ingresá un título.")
    elegidas = contenidos.seleccion(fotos, contenidos.fotos_difundibles(db, user, p))
    return titulo.strip(), texto.strip(), hashtags.split(), Jsonb(elegidas)


@router.get("")
def listado(codigo: str, request: Request, user=Depends(require_user), db: Connection = Depends(db_dependency)):
    p = contenidos.proyecto_redes(db, user, codigo)
    items = db.execute("""SELECT id,titulo,tipo,estado FROM contenidos_redes
                          WHERE empresa_id=%s AND proyecto_id=%s ORDER BY id DESC""", (user["empresa_id"], p["id"])).fetchall()
    return templates.TemplateResponse(request, "redes/lista.html", {
        "user": user, "p": p, "items": items, "ruta": _ruta(p), "fotos": contenidos.fotos_difundibles(db, user, p),
        "elegidas": [], "c": {},
    })


@router.post("")
def crear(codigo: str, request: Request, tipo: str = Form(), titulo: str = Form(max_length=200),
          texto: str = Form("", max_length=20000), hashtags: str = Form("", max_length=2000),
          fotos: list[str] = Form(default=[]), user=Depends(check_csrf), db: Connection = Depends(db_dependency)):
    p = contenidos.proyecto_redes(db, user, codigo, bloquear=True)
    if tipo not in {"carrusel", "reel"}:
        raise HTTPException(400, "Elegí carrusel o reel.")
    campos = _campos(db, user, p, titulo, texto, hashtags, fotos)
    cid = db.execute("""INSERT INTO contenidos_redes(empresa_id,proyecto_id,creado_por,tipo,titulo,texto,hashtags,fotos)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                     (user["empresa_id"], p["id"], user["id"], tipo, *campos)).fetchone()["id"]
    return _guardar(db, user, p, cid, "crear", request)


@router.get("/{cid}")
def detalle(codigo: str, cid: int, request: Request, user=Depends(require_user), db: Connection = Depends(db_dependency)):
    p = contenidos.proyecto_redes(db, user, codigo)
    c = contenidos.obtener(db, p, cid)
    fotos = contenidos.fotos_difundibles(db, user, p)
    actuales = contenidos.vigentes(c, fotos)
    return templates.TemplateResponse(request, "redes/detalle.html", {
        "user": user, "p": p, "c": c, "ruta": f"{_ruta(p)}/{cid}", "fotos": fotos,
        "actuales": actuales, "elegidas": [f["clave"] for f in actuales],
        "hay_placas": carrusel.disponible(c, p, actuales),
    })


@router.post("/{cid}/editar")
def editar(codigo: str, cid: int, request: Request, titulo: str = Form(max_length=200),
           texto: str = Form("", max_length=20000), hashtags: str = Form("", max_length=2000),
           fotos: list[str] = Form(default=[]), user=Depends(check_csrf), db: Connection = Depends(db_dependency)):
    p = contenidos.proyecto_redes(db, user, codigo, bloquear=True)
    contenidos.exigir_editable(contenidos.obtener(db, p, cid, bloquear=True))
    campos = _campos(db, user, p, titulo, texto, hashtags, fotos)
    db.execute("""UPDATE contenidos_redes SET titulo=%s,texto=%s,hashtags=%s,fotos=%s,slides='[]',
                  estado='borrador',estado_carrusel='sin_generar',actualizado_en=now()
                  WHERE empresa_id=%s AND proyecto_id=%s AND id=%s""",
               (*campos, user["empresa_id"], p["id"], cid))
    return _guardar(db, user, p, cid, "editar", request)


def _estado(db, user, codigo, cid, destino, request):
    p = contenidos.proyecto_redes(db, user, codigo, bloquear=True)
    c = contenidos.obtener(db, p, cid, bloquear=True)
    anterior = {"listo": "borrador", "publicado": "listo"}[destino]
    if not p["permite_difusion"] or c["estado"] != anterior:
        raise HTTPException(409, "Revisá la autorización de difusión y el estado del contenido.")
    if len(contenidos.vigentes(c, contenidos.fotos_difundibles(db, user, p))) != len(c["fotos"]):
        raise HTTPException(409, "Revisá las fotos elegidas antes de continuar.")
    db.execute("""UPDATE contenidos_redes SET estado=%s, actualizado_en=now(),
                  publicado_en=CASE WHEN %s='publicado' THEN now() END
                  WHERE empresa_id=%s AND proyecto_id=%s AND id=%s""",
               (destino, destino, user["empresa_id"], p["id"], cid))
    if destino == "listo":
        notificaciones.redes_listo(db, user, p, cid)
    return _guardar(db, user, p, cid, destino, request)


@router.post("/{cid}/listo")
def listo(codigo: str, cid: int, request: Request, user=Depends(check_csrf), db: Connection = Depends(db_dependency)):
    return _estado(db, user, codigo, cid, "listo", request)


@router.post("/{cid}/publicado")
def publicado(codigo: str, cid: int, request: Request, user=Depends(check_csrf), db: Connection = Depends(db_dependency)):
    return _estado(db, user, codigo, cid, "publicado", request)


@router.post("/{cid}/carrusel")
def generar(codigo: str, cid: int, request: Request, user=Depends(check_csrf), db: Connection = Depends(db_dependency)):
    p = contenidos.proyecto_redes(db, user, codigo, bloquear=True)
    c = contenidos.obtener(db, p, cid, bloquear=True)
    carrusel.encolar(db, user, p, c)
    return _guardar(db, user, p, cid, "generar_carrusel", request)


def _derivados(db, user, codigo, cid):
    p = contenidos.proyecto_redes(db, user, codigo)
    c = contenidos.obtener(db, p, cid)
    fotos = contenidos.vigentes(c, contenidos.fotos_difundibles(db, user, p))
    if not carrusel.disponible(c, p, fotos):
        raise HTTPException(404, "Carrusel no disponible.")
    return c


@router.get("/{cid}/slides/{orden}.png")
def placa(codigo: str, cid: int, orden: int, user=Depends(require_user), db: Connection = Depends(db_dependency)):
    c = _derivados(db, user, codigo, cid)
    for slide in c["slides"]:
        if slide["orden"] == orden:
            return FileResponse(almacen.ruta(slide["sha256"]), media_type="image/png", headers=_PRIVADO)
    raise HTTPException(404, "Placa no encontrada.")


@router.get("/{cid}/kit.zip")
def descargar_kit(codigo: str, cid: int, user=Depends(require_user), db: Connection = Depends(db_dependency)):
    c = _derivados(db, user, codigo, cid)
    return Response(carrusel.kit(c), media_type="application/zip",
                    headers=_PRIVADO | {"Content-Disposition": f'attachment; filename="carrusel-{cid}.zip"'})
