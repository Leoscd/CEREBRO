"""Lectura de planos DXF y dibujo vectorial del espacio modelo."""
from functools import cache
from math import isfinite, log10
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from ezdxf import DXFError, bbox, recover
from ezdxf.addons import acadctb
from ezdxf.addons.drawing import Frontend, RenderContext, layout
from ezdxf.addons.drawing.config import Configuration, ImagePolicy
from ezdxf.addons.drawing.svg import SVGBackend
from ezdxf.fonts import fonts
from PIL import ImageFont

from app import config


def leer(ruta: Path):
    if ruta.stat().st_size > config.DXF_MAX_MB * 1024**2:
        raise ValueError("El plano supera DXF_MAX_MB.")
    doc, _ = recover.readfile(ruta)
    return doc


_INSUNITS = (None, "in", "ft", "mi", "mm", "cm", "m", "km", "µin", "mil", "yd",
             "Å", "nm", "µm", "dm", "dam", "hm", "Gm", "ua", "al", "pc", "ft US", "in US", "yd US", "mi US")
_POR_METRO = {"m": 1, "cm": 100, "mm": 1000}
_NOMBRES = {"m": "metros", "cm": "centímetros", "mm": "milímetros"}


def _medidas(modelo):
    for cota in modelo.query("DIMENSION"):
        try:
            # Las cotas angulares y de coordenadas no representan longitudes.
            if cota.dimtype not in (0, 1, 3, 4):
                continue
            valor = abs(cota.get_measurement())
            if isfinite(valor) and valor > 0:
                yield valor
        except (DXFError, AttributeError, ArithmeticError, TypeError, ValueError):
            continue


def unidades(doc):
    codigo = doc.header.get("$INSUNITS", 0)
    declarada = _INSUNITS[codigo] if 0 < codigo < len(_INSUNITS) else None
    datos = {"declarada": declarada, "dibujo": declarada or "m", "aviso": None}
    if declarada and declarada not in _POR_METRO:
        return datos

    modelo = doc.modelspace()
    cotas = list(_medidas(modelo))
    sin_confirmar = "No se pudo confirmar la unidad del dibujo. Revisá la unidad antes de medir."
    if not cotas:
        return {**datos, "aviso": sin_confirmar}
    try:
        tamano = bbox.extents(modelo, fast=True).size
    except (DXFError, AttributeError, ArithmeticError, TypeError, ValueError):
        return {**datos, "aviso": sin_confirmar}
    largo = max(tamano.x, tamano.y)
    tipica = median(cotas)
    candidatas = [u for u, escala in _POR_METRO.items()
                  if 1.5 <= largo / escala <= 1000 and 0.05 <= tipica / escala <= 60]
    if declarada in candidatas:
        return datos
    if not candidatas:
        return {**datos, "aviso": sin_confirmar}
    # Como en el motor de AutoCAD, preferimos la escala más próxima a un plano de 20 m.
    dibujo = min(candidatas, key=lambda u: abs(log10(largo / _POR_METRO[u] / 20)))
    if len(candidatas) > 1:
        aviso = f"No se pudo confirmar la unidad del dibujo. Estimamos {_NOMBRES[dibujo]}. Medimos en metros."
        if declarada:
            aviso = f"El plano declara {_NOMBRES[declarada]}. " + aviso
    elif declarada:
        aviso = f"El plano declara {_NOMBRES[declarada]}, pero está dibujado en {_NOMBRES[dibujo]}. Medimos en metros."
    else:
        aviso = f"El plano no declara unidades. Estimamos {_NOMBRES[dibujo]} para el dibujo. Medimos en metros."
    return {"declarada": declarada, "dibujo": dibujo, "aviso": aviso}


def capas(doc):
    return [{"nombre": capa.dxf.name, "color": capa.color, "encendida": capa.is_on(),
             "congelada": capa.is_frozen()} for capa in doc.layers]


def textos(doc):
    for entidad in doc.modelspace():
        tipo = entidad.dxftype()
        if tipo == "INSERT":
            for atributo in entidad.attribs:
                if valor := atributo.plain_text().strip():
                    yield atributo.dxf.layer, valor
        elif tipo in ("TEXT", "MTEXT"):
            if valor := entidad.plain_text().strip():
                yield entidad.dxf.layer, valor


@cache
def _fuente_del_worker():
    # python:slim puede carecer de tipografías. Pillow incluye una fuente vectorial.
    nombre = fonts.font_manager.fallback_font_name()
    if fonts.font_manager.has_font(nombre):
        return None
    temporal = TemporaryDirectory(prefix="fuente-dxf-")
    (Path(temporal.name) / nombre).write_bytes(ImageFont.load_default().font_bytes)
    fonts.font_manager.build([temporal.name], support_dirs=False)
    return temporal  # mantiene la fuente disponible mientras viva el worker


def svg(doc) -> bytes:
    _fuente_del_worker()
    # Los estilos y los rásteres externos al archivo no forman parte del plano subido.
    contexto = RenderContext(doc, ctb=acadctb.new_ctb())
    backend = SVGBackend()
    Frontend(contexto, backend, config=Configuration(image_policy=ImagePolicy.IGNORE)).draw_layout(doc.modelspace())
    return backend.get_string(layout.Page(0, 0)).encode("utf-8")
