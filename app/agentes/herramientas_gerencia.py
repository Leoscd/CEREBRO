"""Acceso de solo lectura a los cinco cuadros de Gerencia."""
import json
from typing import Annotated

from agents import RunContextWrapper, function_tool
from fastapi import HTTPException
from pydantic import Field

from app.db import pool
from app.security import require_admin
from app.services import gerencia
from app.services.tiempo import hoy_local

Dias = Annotated[int, Field(ge=1, le=365)]
Umbral = Annotated[int, Field(ge=0)]
Contexto = RunContextWrapper[dict]


def exigir_admin_vigente(db, usuario, *, bloquear=False):
    bloqueo = " FOR UPDATE" if bloquear else ""
    actual = db.execute(
        """SELECT id,empresa_id,rol_empresa FROM usuarios
            WHERE empresa_id=%s AND id=%s AND sesion_version=%s AND activo""" + bloqueo,
        (usuario["empresa_id"], usuario["id"], usuario["sesion_version"]),
    ).fetchone()
    if actual is None:
        raise HTTPException(403, "La sesión ya no tiene acceso a Gerencia.")
    return require_admin(actual)


def _leer(ctx, consulta, *args):
    with pool().connection() as db:
        user = exigir_admin_vigente(db, ctx.context)
        return consulta(db, user["empresa_id"], *args)


def _json(datos):
    return json.dumps(datos, ensure_ascii=False)


@function_tool
def proyectos_atrasados(ctx: Contexto) -> str:
    """Lista obras con tareas atrasadas y sus brechas de avance en puntos básicos."""
    dia = hoy_local()
    return _json({"al_dia": dia.isoformat(), "obras": _leer(ctx, gerencia.proyectos_atrasados, dia)})


@function_tool
def presupuesto_vs_gastado(ctx: Contexto) -> str:
    """Lista presupuestos emitidos con gasto y certificación acumulados en centavos."""
    return _json({"obras": _leer(ctx, gerencia.presupuesto_vs_gastado)})


@function_tool
def precios_que_subieron(ctx: Contexto, dias: Dias = 30, umbral_pb: Umbral = 500) -> str:
    """Lista materiales con subas por encima del umbral en puntos básicos durante el período."""
    return _json({"dias": dias, "umbral_pb": umbral_pb,
                  "materiales": _leer(ctx, gerencia.precios_que_subieron, dias, umbral_pb)})


@function_tool
def uso_ia(ctx: Contexto, dias: Dias = 30) -> str:
    """Cuenta corridas y tokens entrantes y salientes por agente y por persona."""
    return _json({"dias": dias, **_leer(ctx, gerencia.uso_ia, dias)})


@function_tool
def actividad_equipo(ctx: Contexto, dias: Dias = 7) -> str:
    """Cuenta acciones de auditoría por persona y muestra las cinco acciones más frecuentes."""
    return _json({"dias": dias, **_leer(ctx, gerencia.actividad_equipo, dias)})


LECTURAS = (proyectos_atrasados, presupuesto_vs_gastado, precios_que_subieron, uso_ia, actividad_equipo)
