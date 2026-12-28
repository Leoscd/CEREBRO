"""Diagnóstico local y mensajes públicos de las sesiones."""
import re
from dataclasses import dataclass
from time import monotonic

_MOTIVOS = {
    "contextWindowExceeded": "Codex superó el límite de contexto.",
    "usageLimitExceeded": "Codex alcanzó el límite de uso.",
    "rateLimitExceeded": "Codex recibió demasiadas solicitudes.",
    "serverOverloaded": "El servidor de Codex está sobrecargado.",
    "unauthorized": "Codex no pudo validar la autorización.",
    "internalServerError": "El servidor de Codex tuvo un error interno.",
    "badRequest": "Codex rechazó la solicitud.",
    "sandboxError": "Falló el entorno aislado de Codex.",
    "httpConnectionFailed": "Codex no pudo establecer la conexión HTTP.",
    "responseStreamConnectionFailed": "Codex no pudo conectarse para recibir la respuesta.",
    "responseStreamDisconnected": "Se cortó la conexión de Codex durante la respuesta.",
    "responseTooManyFailedAttempts": "Codex agotó los intentos de recibir la respuesta.",
}
_GENERICO = "Codex cerró el turno sin informar el motivo."
_SENSIBLE = re.compile(
    r"\b(?:token|api[_-]?key|password|authorization)\s*[:=]\s*(?:(?:bearer|basic)\s+)?\S+"
    r"|\bbearer\s+\S+|sk-\S+|(?<![\w-])[\w-]+\.[\w-]+\.[\w-]+|\?\S*|https?://[^/\s]+@",
    re.IGNORECASE,
)


def limpiar(texto):
    if not isinstance(texto, str):
        return ""
    return _SENSIBLE.sub("[oculto]", " ".join(texto.split()))[:500]


@dataclass
class Fallo:
    tipo: str
    motivo: str
    codigo: str | int = "-"
    detalle: str = ""

    def registrar(self, log, sesion, etapa, inicio):
        minutos, segundos = divmod(int(monotonic() - inicio), 60)
        duracion = f"{minutos} min {segundos} s"
        etapa = limpiar(etapa).rstrip(".") or "sin avances"
        log.info("sesion=%s tipo=%s etapa=%s duracion=%s codigo=%s %s",
                 sesion, self.tipo, etapa, duracion, self.codigo, self.detalle[:500])
        sufijo = f" Última etapa: {etapa}. Duró {duracion}"
        return self.motivo[:2000 - len(sufijo)] + sufijo


def codex(error, reintento=None):
    error = error if isinstance(error, dict) else {}
    info = error.get("codexErrorInfo")
    http = None
    if isinstance(info, dict) and len(info) == 1:
        info, datos = next(iter(info.items()))
        if isinstance(datos, dict):
            http = datos.get("httpStatusCode")
    detalle = limpiar(error.get("message"))
    if reintento is not None:
        detalle = f"willRetry={reintento} {detalle}"
    if not isinstance(info, str) or info not in _MOTIVOS:
        return Fallo("codex", _GENERICO, detalle=detalle)
    motivo, codigo = _MOTIVOS[info], info
    if type(http) is int and 100 <= http <= 599:
        motivo = f"{motivo[:-1]} (HTTP {http})."
        codigo = f"{info}/{http}"
    return Fallo("codex", motivo, codigo, detalle)
