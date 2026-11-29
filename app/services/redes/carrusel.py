"""Render de placas y publicación de sus referencias en la transacción del worker."""
from io import BytesIO
from zipfile import ZipFile

from fastapi import HTTPException
from PIL import Image, ImageDraw, ImageFont, ImageOps
from psycopg.types.json import Jsonb

from app import config
from app.services import almacen, jobs
from app.services.redes import contenidos

TAMANO = (1080, 1350)
MARGEN = 88
ANCHO = TAMANO[0] - MARGEN * 2


def _lineas(texto, fuente):
    # Medir con la misma fuente que dibuja; partir también palabras sin espacios.
    for parrafo in texto.splitlines():
        linea = ""
        for palabra in parrafo.split():
            unida = (linea + " " + palabra).strip()
            if fuente.getlength(unida) <= ANCHO:
                linea = unida
                continue
            if linea:
                yield linea
            linea = ""
            for letra in palabra:
                if linea and fuente.getlength(linea + letra) > ANCHO:
                    yield linea
                    linea = ""
                linea += letra
        yield linea


def _recortar(lineas, cantidad, fuente):
    if len(lineas) <= cantidad:
        return lineas
    ultima = lineas[cantidad - 1].rstrip()
    while ultima and fuente.getlength(ultima + "…") > ANCHO:
        ultima = ultima[:-1]
    return [*lineas[:cantidad - 1], ultima + "…"]


def generar(contenido, fotos):
    if len(fotos) > 8:
        raise ValueError("Elegí hasta ocho fotos para dejar lugar a la portada y al cierre.")
    oscuro = config.REDES_TEMA != "claro"
    fondo, tinta = ("#181819", "#FAF8F3") if oscuro else ("#FAF8F3", "#181819")
    acento = config.REDES_COLOR_ACENTO
    titulo, cuerpo, chico = (ImageFont.load_default(size=n) for n in (78, 48, 36))
    placas = []

    def texto_en(imagen, lineas, fuente, y, paso, color=tinta):
        dibujo = ImageDraw.Draw(imagen)
        for linea in lineas:
            dibujo.text((MARGEN, y), linea, font=fuente, fill=color)
            y += paso

    def nueva():
        imagen = Image.new("RGB", TAMANO, fondo)
        ImageDraw.Draw(imagen).rectangle((MARGEN, 110, MARGEN + 132, 121), fill=acento)
        return imagen

    def agregar(imagen):
        salida = BytesIO()
        imagen.save(salida, format="PNG")
        placas.append(salida.getvalue())

    portada = nueva()
    texto_en(portada, _recortar(list(_lineas(contenido["titulo"], titulo)), 9, titulo), titulo, 220, 98)
    marca = _recortar(list(_lineas(config.MARCA, chico)), 2, chico)
    texto_en(portada, marca, chico, 1170, 48)
    agregar(portada)
    for foto in fotos:
        with Image.open(almacen.ruta(foto["sha256"])) as original:
            placa = ImageOps.fit(ImageOps.exif_transpose(original).convert("RGB"), TAMANO,
                                 method=Image.Resampling.LANCZOS)
        ImageDraw.Draw(placa).rectangle((0, 1160, 1080, 1350), fill=fondo)
        texto_en(placa, _recortar(list(_lineas(foto["descripcion"], chico)), 2, chico), chico, 1192, 48)
        agregar(placa)
    lineas = list(_lineas(contenido["texto"], cuerpo))
    cupo = 9 - len(placas)
    if len(lineas) > 4 and cupo:
        lineas = _recortar(lineas, 15 * cupo, cuerpo)
        for i in range(0, len(lineas), 15):
            placa = nueva()
            texto_en(placa, lineas[i:i + 15], cuerpo, 200, 68)
            agregar(placa)
    cierre = nueva()
    texto_en(cierre, ["Fin del recorrido"], titulo, 480, 100)
    texto_en(cierre, marca, chico, 1170, 48)
    agregar(cierre)
    return placas


def fotos_para_generar(db, user, p, contenido):
    contenidos.exigir_editable(contenido)
    if contenido["tipo"] != "carrusel" or not p["permite_difusion"]:
        raise HTTPException(409, "Se requiere un carrusel con difusión autorizada.")
    fotos = contenidos.vigentes(contenido, contenidos.fotos_difundibles(db, user, p))
    if len(fotos) != len(contenido["fotos"]):
        raise HTTPException(409, "Revisá las fotos elegidas.")
    if len(fotos) > 8:
        raise HTTPException(422, "Elegí hasta ocho fotos para el carrusel.")
    return fotos


def _estado(db, p, cid, estado, slides):
    db.execute("""UPDATE contenidos_redes SET estado_carrusel=%s,slides=%s
                  WHERE empresa_id=%s AND proyecto_id=%s AND id=%s""",
               (estado, Jsonb(slides), p["empresa_id"], p["id"], cid))


def encolar(db, user, p, contenido):
    fotos_para_generar(db, user, p, contenido)
    if contenido["estado_carrusel"] != "pendiente":
        _estado(db, p, contenido["id"], "pendiente", [])
        jobs.encolar(db, p["empresa_id"], "redes.carrusel",
                     {"proyecto_id": p["id"], "contenido_id": contenido["id"]})


def procesar(db, empresa_id, payload):
    p = db.execute("""SELECT id,empresa_id,codigo,permite_difusion FROM proyectos
                      WHERE empresa_id=%s AND id=%s FOR SHARE""", (empresa_id, payload["proyecto_id"])).fetchone()
    if p is None:
        return
    c = contenidos.obtener(db, p, payload["contenido_id"], bloquear=True)
    if c["estado_carrusel"] != "pendiente":
        return
    try:
        fotos = fotos_para_generar(db, {"empresa_id": empresa_id}, p, c)
        placas = generar(c, fotos)
        slides = [{"sha256": almacen.guardar(BytesIO(png))[0], "orden": i} for i, png in enumerate(placas, 1)]
    except (HTTPException, OSError, ValueError, Image.DecompressionBombError):
        _estado(db, p, c["id"], "error", [])
        return
    _estado(db, p, c["id"], "listo", slides)


def disponible(c, proyecto, fotos_vigentes):
    return (proyecto["permite_difusion"] and c["estado_carrusel"] == "listo"
            and bool(c["slides"]) and len(fotos_vigentes) == len(c["fotos"]))


def kit(c):
    salida = BytesIO()
    with ZipFile(salida, "w") as archivo:
        for slide in sorted(c["slides"], key=lambda s: s["orden"]):
            archivo.write(almacen.ruta(slide["sha256"]), f"{slide['orden']:02}.png")
        archivo.writestr("texto.txt", c["texto"] + "\n\n" + " ".join(c["hashtags"]) + "\n")
    return salida.getvalue()
