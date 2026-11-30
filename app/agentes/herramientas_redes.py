"""Herramientas vinculadas por el servidor al contenido de la conversación."""
import json
from contextlib import contextmanager
from typing import Annotated

from agents import RunContextWrapper, function_tool
from fastapi import HTTPException
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError, model_validator

from app.agentes import aprobaciones
from app.agentes.herramientas_presupuestos import PropuestaInvalida
from app.db import pool
from app.permisos import es_cliente, puede_escribir_en_proyecto
from app.services import auditoria
from app.services.redes import carrusel, contenidos

Contexto = RunContextWrapper[aprobaciones.Contexto]
Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, pattern=r"^[^\x00]+$")]


class Argumentos(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Copy(Argumentos):
    texto: Texto = Field(max_length=20000)
    hashtags: list[Annotated[Texto, Field(max_length=80)]] = Field(max_length=25)


class Escena(Argumentos):
    duracion_segundos: int = Field(ge=1, le=90)
    texto_pantalla: Texto = Field(max_length=400)
    locucion: Texto = Field(max_length=1200)


class Guion(Argumentos):
    escenas: list[Escena] = Field(min_length=1, max_length=90)

    @model_validator(mode="after")
    def duracion_total(self):
        if sum(e.duracion_segundos for e in self.escenas) > 90:
            raise ValueError("El guion supera los 90 segundos.")
        return self


class Fotos(Argumentos):
    ids: list[Annotated[str, Field(pattern=r"^(foto_obra|archivo):[0-9]{1,19}$")]] = Field(max_length=100)


def _permiso(db, user, p):
    return not es_cliente(user) and puede_escribir_en_proyecto(user, p)


@contextmanager
def _lectura(ctx, cid):
    with pool().connection() as db:
        user, p = aprobaciones._autorizado(db, ctx.context)
        if not _permiso(db, user, p):
            raise HTTPException(404, "Contenido no encontrado.")
        yield db, user, p, contenidos.obtener(db, p, cid)


def lecturas(cid):
    @function_tool
    def ver_contenido(ctx: Contexto) -> str:
        """Consulta el texto, los hashtags, el tipo, el estado y el guion de la ficha abierta."""
        with _lectura(ctx, cid) as (_, _, _, c):
            campos = ("tipo", "estado", "titulo", "texto", "hashtags", "guion")
            return json.dumps({k: c[k] for k in campos}, ensure_ascii=False)

    @function_tool
    def fotos_difundibles(ctx: Contexto) -> str:
        """Lista identificadores y descripciones de las fotos autorizadas."""
        with _lectura(ctx, cid) as (db, user, p, _):
            fotos = contenidos.fotos_difundibles(db, user, p)
            return json.dumps([{"id": f["clave"], "descripcion": f["descripcion"]} for f in fotos], ensure_ascii=False)

    @function_tool
    def kit_publicacion(ctx: Contexto) -> str:
        """Devuelve la ruta protegida del kit de publicación cuando hay placas disponibles."""
        with _lectura(ctx, cid) as (db, user, p, c):
            vigentes = contenidos.vigentes(c, contenidos.fotos_difundibles(db, user, p))
            if carrusel.disponible(c, p, vigentes):
                return f"/proyecto/{p['codigo']}/redes/{cid}/kit.zip"
            return "Todavía no hay placas."

    return [ver_contenido, fotos_difundibles, kit_publicacion]


def _campos(db, user, p, c, datos):
    contenidos.exigir_editable(c)
    if isinstance(datos, Copy):
        return "texto=%s,hashtags=%s", (datos.texto, datos.hashtags)
    if isinstance(datos, Guion):
        if c["tipo"] != "reel":
            raise HTTPException(409, "Abrí un reel para guardar su guion.")
        return "guion=%s", (Jsonb(datos.model_dump()["escenas"]),)
    if not p["permite_difusion"]:
        raise HTTPException(409, "El proyecto no tiene difusión autorizada.")
    elegidas = contenidos.seleccion(datos.ids, contenidos.fotos_difundibles(db, user, p))
    return "fotos=%s", (Jsonb(elegidas),)


def validar_propuesta(regla, cid):
    async def necesita_aprobacion(ctx, argumentos, _id):
        try:
            datos = regla.argumentos.model_validate(argumentos)
            with _lectura(ctx, cid) as (db, user, p, c):
                if regla.nombre == "generar_carrusel":
                    carrusel.fotos_para_generar(db, user, p, c)
                else:
                    _campos(db, user, p, c, datos)
        except HTTPException as error:
            raise PropuestaInvalida(error.status_code, error.detail) from error
        except ValidationError as error:
            detalle = ("Revisá las escenas. El guion admite hasta 90 segundos."
                       if regla.argumentos is Guion else "Revisá los datos propuestos.")
            raise PropuestaInvalida(422, detalle) from error
        return True

    return necesita_aprobacion


def escrituras(cid):
    def aplicar(nombre):
        def ejecutar(db, user, proyecto, datos):
            p = contenidos.proyecto_redes(db, user, proyecto["codigo"], bloquear=True)
            c = contenidos.obtener(db, p, cid, bloquear=True)
            if nombre == "generar_carrusel":
                carrusel.encolar(db, user, p, c)
                resultado = "Carrusel encolado."
            else:
                asignacion, valores = _campos(db, user, p, c, datos)
                db.execute("UPDATE contenidos_redes SET " + asignacion + """, estado='borrador',slides='[]',
                           estado_carrusel='sin_generar',actualizado_en=now()
                           WHERE empresa_id=%s AND proyecto_id=%s AND id=%s""",
                           (*valores, user["empresa_id"], p["id"], cid))
                resultado = "Cambios guardados."
            auditoria.registrar(db, user, "redes." + nombre, proyecto_id=p["id"], objeto="contenido_redes", objeto_id=cid)
            return resultado
        return ejecutar

    definiciones = (
        ("actualizar_texto", "Guardar el texto de publicación y sus hashtags", Copy),
        ("guardar_guion_reel", "Guardar escenas, textos y locución de un reel de hasta 90 segundos", Guion),
        ("elegir_fotos", "Guardar la selección de fotos autorizadas", Fotos),
        ("generar_carrusel", "Generar las placas del carrusel en el servidor", Argumentos),
    )
    return tuple(aprobaciones.Escritura(nombre, descripcion, argumentos, _permiso, aplicar(nombre))
                 for nombre, descripcion, argumentos in definiciones)
