"""Mensajes v1 del canal. La PC conserva los IDs JSON-RPC de Codex sin convertirlos."""
from math import isfinite
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, TypeAdapter

MAX_BYTES = 256 * 1024
Disciplina = Literal["revit", "autocad", "sketchup", "general"]
Id = Annotated[int, Field(gt=0, le=2**63 - 1)]
Tokens = Annotated[int, Field(ge=0, le=2**63 - 1)]
PedidoId = Annotated[int, Field(ge=-(2**63), le=2**63 - 1)] | Annotated[str, Field(min_length=1, max_length=256)]


class Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Entrada(Estricto):
    v: int = Field(ge=1, le=1)


class Salida(Estricto):
    v: Literal[1] = 1


class Aplicacion(Estricto):
    disponible: bool
    version: str | None = None
    documento_activo: str | None = None


class Capacidades(Estricto):
    revit: Aplicacion | None = None
    autocad: Aplicacion | None = None
    sketchup: Aplicacion | None = None
    version_kit: str | None = None
    version_codex: str | None = None
    pausado: bool | None = None


class Hola(Entrada):
    tipo: Literal["hola"]
    capacidades: Capacidades
    sesiones_activas: list[Id] | None = Field(default=None, max_length=20)


class MensajeSesion(Entrada):
    sesion_id: Id
    thread_id: str | None = Field(default=None, max_length=256)
    turn_id: str | None = Field(default=None, max_length=256)


class Evento(MensajeSesion):
    tipo: Literal["evento"]
    clase: str = Field(min_length=1, max_length=100)
    datos: dict[str, JsonValue]


class Consumo(MensajeSesion):
    tipo: Literal["consumo"]
    tokens_entrada: Tokens
    tokens_salida: Tokens


class ResumenAprobacion(Estricto):
    herramienta: str | None = None
    objetivo: str | None = None
    ruta: str | None = None
    comando: str | None = None
    argumentos: dict[str, JsonValue] | None = None


class AprobacionPedida(MensajeSesion):
    tipo: Literal["aprobacion_pedida"]
    pedido_id: PedidoId
    metodo: str = Field(min_length=1, max_length=160)
    clase_mcp: str | None = Field(default=None, max_length=100)
    resumen: ResumenAprobacion


class SesionFin(MensajeSesion):
    tipo: Literal["sesion_fin"]
    estado: Literal["terminada", "fallida", "interrumpida"] = "terminada"
    informe: JsonValue = None
    tokens_entrada: Tokens = 0
    tokens_salida: Tokens = 0
    error: str | None = Field(default=None, max_length=2000)


class Pong(Entrada):
    tipo: Literal["pong"]


class ProyectoSesion(Estricto):
    codigo: str
    nombre: str


class ArchivoSesion(Estricto):
    id: Id
    nombre: str


class SesionIniciar(Salida):
    tipo: Literal["sesion_iniciar"] = "sesion_iniciar"
    sesion_id: Id
    disciplina: Disciplina
    pedido: str
    proyecto: ProyectoSesion
    archivo: ArchivoSesion | None


class SesionExportarRvt(SesionIniciar):
    # Un conector anterior desconoce esta disciplina y rechaza la sesión antes de lanzar Codex.
    disciplina: Literal["revit_exportar"] = "revit_exportar"
    archivo: ArchivoSesion
    sha256_rvt: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class AprobacionRespuesta(Salida):
    tipo: Literal["aprobacion_respuesta"] = "aprobacion_respuesta"
    sesion_id: Id
    pedido_id: PedidoId
    decision: Literal["accept", "decline"]


class SesionInterrumpir(Salida):
    tipo: Literal["sesion_interrumpir"] = "sesion_interrumpir"
    sesion_id: Id


class Ping(Salida):
    tipo: Literal["ping"] = "ping"


_MENSAJE = TypeAdapter(
    Annotated[Hola | Evento | Consumo | AprobacionPedida | SesionFin | Pong, Field(discriminator="tipo")]
)


def validar(texto):
    mensaje = _MENSAJE.validate_json(texto)
    # PostgreSQL no almacena NUL en text/jsonb ni números JSON fuera del estándar.
    valores = [mensaje.model_dump()]
    while valores:
        valor = valores.pop()
        if isinstance(valor, dict):
            valores.extend(valor)
            valores.extend(valor.values())
        elif isinstance(valor, list):
            valores.extend(valor)
        elif (isinstance(valor, str) and "\x00" in valor) or (isinstance(valor, float) and not isfinite(valor)):
            raise ValueError("Valor incompatible con el protocolo")
    return mensaje
