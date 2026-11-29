import os
import time
from io import BytesIO
from zipfile import ZipFile

import psycopg
from PIL import Image

from app import worker
from app.services import almacen
from scripts.limpiar_almacen import _borrar
from tests.conftest import csrf_de
from tests.test_redes import crear_contenido, permiso, redes as redes
from tests.test_subida import directorio_almacen as directorio_almacen


def generar(db, mundo, redes, ruta):
    cliente = redes[0]
    assert cliente.post(ruta + "/carrusel", data={"csrf": csrf_de(mundo["admin_a"])}).status_code == 303
    trabajo = db.execute("SELECT * FROM jobs WHERE tipo='redes.carrusel'").fetchone()
    worker.MANEJADORES[trabajo["tipo"]](db, trabajo["empresa_id"], trabajo["payload"])
    db.commit()


def test_placas_kit_y_limpieza(db, db_url, mundo, redes):
    ruta = crear_contenido(redes)
    cliente = redes[0]
    texto = ("En la planta baja, el patio organiza los recorridos. " * 32 + "\n\n") * 2
    datos = {"csrf": csrf_de(mundo["admin_a"]), "titulo": "Casa del patio", "fotos": redes[2],
             "texto": texto, "hashtags": "#obra #patio"}
    assert cliente.post(ruta + "/editar", data=datos).status_code == 303
    generar(db, mundo, redes, ruta)
    c = db.execute("SELECT * FROM contenidos_redes").fetchone()
    assert c["estado_carrusel"] == "listo" and 5 <= len(c["slides"]) <= 10
    assert ruta + "/kit.zip" in cliente.get(ruta).text
    with ZipFile(BytesIO(cliente.get(ruta + "/kit.zip").content)) as kit:
        nombres = [f"{i:02}.png" for i in range(1, len(c["slides"]) + 1)]
        assert kit.namelist() == nombres + ["texto.txt"]
        assert kit.read("texto.txt").decode() == texto.strip() + "\n\n#obra #patio\n"
        for i, (ref, nombre) in enumerate(zip(c["slides"], nombres), 1):
            assert ref["orden"] == i
            r = cliente.get(f"{ruta}/slides/{i}.png")
            assert r.content == kit.read(nombre) and r.headers["content-type"] == "image/png"
            with Image.open(BytesIO(r.content)) as im:
                assert (im.size, im.mode) == ((1080, 1350), "RGB")
        assert kit.read(nombres[0]) != kit.read(nombres[-1])
    sha = c["slides"][0]["sha256"]
    blob = almacen.ruta(sha)
    os.utime(blob, (1, 1))
    with psycopg.connect(db_url) as conexion:
        assert _borrar(conexion, blob, sha, time.time() - 3600) is None and blob.is_file()
    # Revocar una sola foto invalida también los derivados ya publicados.
    db.execute("UPDATE archivos SET en_papelera_en=now() WHERE id=%s", (int(redes[2][1].split(":")[1]),))
    db.commit()
    for sufijo in ("/slides/1.png", "/kit.zip"):
        assert cliente.get(ruta + sufijo).status_code == 404


def test_revocacion_y_aislamiento(db, mundo, redes, como):
    ruta = crear_contenido(redes)
    generar(db, mundo, redes, ruta)
    cliente = redes[0]
    permiso(db, mundo["p1"], False)
    for sufijo in ("/slides/1.png", "/kit.zip"):
        assert cliente.get(ruta + sufijo).status_code == 404
    permiso(db, mundo["p1"], True)
    for u in (mundo["admin_b"], mundo["cliente"]):
        ajeno = como(u["email"])
        assert ajeno.post(ruta + "/carrusel", data={"csrf": csrf_de(u)}).status_code == 404
        for sufijo in ("/slides/1.png", "/kit.zip"):
            assert ajeno.get(ruta + sufijo).status_code == 404
    assert cliente.post(ruta + "/carrusel", data={"csrf": csrf_de(mundo["admin_a"])}).status_code == 303
    permiso(db, mundo["p1"], False)
    trabajo = db.execute("SELECT * FROM jobs WHERE tipo='redes.carrusel' ORDER BY id DESC LIMIT 1").fetchone()
    worker.MANEJADORES[trabajo["tipo"]](db, trabajo["empresa_id"], trabajo["payload"])
    db.commit()
    c = db.execute("SELECT * FROM contenidos_redes").fetchone()
    assert c["slides"] == [] and c["estado_carrusel"] == "error"
    for sufijo in ("/slides/1.png", "/kit.zip"):
        assert cliente.get(ruta + sufijo).status_code == 404
    assert cliente.post(ruta + "/carrusel", data={"csrf": csrf_de(mundo["admin_a"])}).status_code == 409
