"""Descargas de proyecto con versiones, índice y límites de visibilidad."""
import csv
from io import BytesIO, StringIO
from tempfile import TemporaryFile
from unittest.mock import patch
from zipfile import ZipFile

from app import config
from tests.test_importar import importar
from tests.test_subida import archivos_del_proyecto, primera_carpeta, subir
from tests.test_subida import directorio_almacen as directorio_almacen


def _zip(respuesta):
    assert respuesta.status_code == 200
    assert respuesta.headers["content-disposition"].startswith("attachment")
    return ZipFile(BytesIO(respuesta.content))


def test_zip_temporal_en_almacen(mundo, como, directorio_almacen):
    # Incluso antes de la primera subida, el ZIP debe ir al volumen de datos.
    url = f"/proyectos/{mundo['p1']['codigo']}/exportar.zip"
    with patch("app.routers.archivos.TemporaryFile", wraps=TemporaryFile) as crear:
        with _zip(como("ana@a.test").get(url)) as z:
            assert z.testzip() is None
    crear.assert_called_once_with(dir=directorio_almacen)
    assert not list(directorio_almacen.iterdir())


def test_exportar_versiones(db, mundo, como, directorio_almacen, monkeypatch):
    p, ana = mundo["p1"], mundo["ana"]
    web = como("ana@a.test")
    carpeta = primera_carpeta(db, p)
    nombre = db.execute("SELECT nombre FROM carpetas WHERE id=%s", (carpeta,)).fetchone()["nombre"]
    for ruta, datos in (("Obra/Cálculo/área.txt", b"1"), ("Obra/Cálculo/área.txt", b"22"),
                        ("Obra/muro.txt", b"3"), ("Obra/sol.txt", b"4")):
        assert importar(web, ana, p, carpeta, ruta, datos).status_code == 200
    url = f"/proyectos/{p['codigo']}/exportar.zip"
    assert url in web.get(f"/proyecto/{p['codigo']}").text
    raiz = f"{p['codigo']} {p['nombre']}/"
    base = f"{nombre}/Obra/Cálculo/"
    with _zip(web.get(url)) as z:
        assert z.read(raiz + base + "área.txt") == b"22"
        assert not any("_versiones/" in n for n in z.namelist())
        indice = z.read(raiz + "indice.csv")
        assert indice.startswith(b"\xef\xbb\xbf")
        filas = list(csv.reader(StringIO(indice.decode("utf-8-sig")), delimiter=";"))
        assert len(filas) == 4 and len(filas[0]) == 7
        assert any(f[:2] == [base + "área.txt", "2"] and f[3:6] == ["ana", "subida", "2"] for f in filas)
    assert db.execute("SELECT detalle FROM auditoria WHERE accion='proyecto.exportar'").fetchone()["detalle"] == {
        "archivos": 3, "bytes": 4}
    with _zip(web.get(url + "?versiones=todas")) as z:
        assert z.read(raiz + "_versiones/" + base + "área_v1.txt") == b"1"
        assert z.read(raiz + base + "área.txt") == b"22"
    monkeypatch.setattr(config, "ARCHIVO_MAX_MB", 0)
    assert web.get(url).status_code == 413


def test_exportar_aislamiento_y_nombres(db, mundo, como, directorio_almacen):
    p, ana = mundo["p1"], mundo["ana"]
    web = como("ana@a.test")
    carpeta = primera_carpeta(db, p)
    for i, nombre in enumerate(("plano?.txt", "plano?.txt", "papel.txt", "CON.txt")):
        assert subir(web, ana, p, carpeta, nombre, str(i).encode()).status_code == 303
    assert importar(web, ana, p, carpeta, "Privado/nota.txt").status_code == 200
    archivos = archivos_del_proyecto(db, p)
    db.execute("UPDATE archivos SET visible_cliente=true WHERE id=%s", (archivos[0]["id"],))
    db.execute("UPDATE archivos SET en_papelera_en=now() WHERE id=%s", (archivos[2]["id"],))
    db.commit()
    url = f"/proyectos/{p['codigo']}/exportar.zip"
    with _zip(web.get(url)) as z:
        nombres = {n.split("/")[-1] for n in z.namelist()}
        assert {"plano_.txt", "plano_ (2).txt", "_CON.txt"} <= nombres
        assert "papel.txt" not in nombres
    with _zip(como("cliente@a.test").get(url + "?versiones=todas")) as z:
        assert not any("Privado" in n for n in z.namelist())
        assert sorted(n.split("/")[-1] for n in z.namelist() if not n.endswith("/")) == ["indice.csv", "plano_.txt"]
    assert como("admin@b.test").get(f"/proyectos/{mundo['p2']['codigo']}/exportar.zip").status_code == 404
