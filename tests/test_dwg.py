from pathlib import Path

import pytest

from app import config
from app.services import almacen, dwg
from tests.test_busqueda import buscar, procesar_pendientes
from tests.test_dxf import _plano
from tests.test_subida import archivos_del_proyecto, primera_carpeta, subir
from tests.test_subida import directorio_almacen as directorio_almacen


def _subir(db, mundo, como, contenido):
    proyecto = mundo["p2"]
    web = como("admin@a.test")
    assert subir(web, mundo["admin_a"], proyecto, primera_carpeta(db, proyecto),
                 "Planta.dwg", contenido).status_code == 303
    archivo, = archivos_del_proyecto(db, proyecto)
    ruta = f"/archivos/{archivo['id']}"
    assert "Preparando la vista previa" in web.get(ruta).text
    procesar_pendientes(db)
    derivados = db.execute("SELECT derivados FROM versiones_archivo").fetchone()["derivados"]
    return ruta, derivados


def test_derivados_y_busqueda_dwg(db, mundo, como, directorio_almacen, monkeypatch):
    def convertir(comando, *, segundos, memoria_mb):
        assert segundos == config.TRABAJO_PESADO_SEGUNDOS
        assert memoria_mb == config.TRABAJO_PESADO_MEMORIA_MB
        assert Path(comando[-1]).read_bytes() == b"DWG de prueba"
        Path(comando[-2]).write_bytes(_plano())

    monkeypatch.setattr(dwg.shutil, "which", lambda nombre: "/usr/bin/dwg2dxf")
    monkeypatch.setattr(dwg.proceso_aislado, "ejecutar_comando", convertir)
    ruta, datos = _subir(db, mundo, como, b"DWG de prueba")
    assert datos["vista"] == "lista"
    assert almacen.ruta(datos["dxf"]["sha256"]).is_file()
    assert datos["meta"]["dxf"]["cantidad_textos"] == 3
    web = como("admin@a.test")
    assert web.get(ruta + "/vista.svg").status_code == 200
    assert como("admin@b.test").get(ruta + "/vista.svg").status_code == 404
    for palabra in ("turquesina", "AUXILIAR"):
        assert ruta + "#page=1" in buscar(web, mundo["p2"], palabra).text


@pytest.mark.parametrize("limite,conversor,estado", [(50, None, "sin_conversor"), (0, None, "error"),
                                                      (50, "inexistente", "error")])
def test_fallos_dwg(db, mundo, como, directorio_almacen, monkeypatch, limite, conversor, estado):
    monkeypatch.setattr(config, "DWG_MAX_MB", limite)
    monkeypatch.setattr(dwg.shutil, "which", lambda nombre: conversor)
    _, datos = _subir(db, mundo, como, b"roto")
    assert datos["vista"] == estado and "dxf" not in datos and "svg" not in datos
    assert db.execute("SELECT estado FROM jobs WHERE tipo='archivo.dwg'").fetchone()["estado"] == "hecho"
