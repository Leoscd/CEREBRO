"""Importación repetible de árboles, sin archivos del estudio."""
from app import config
from tests.conftest import csrf_de
from tests.test_subida import archivos_del_proyecto, primera_carpeta
from tests.test_subida import directorio_almacen as directorio_almacen


def importar(web, usuario, proyecto, carpeta, ruta, datos=b"prueba"):
    return web.post(f"/proyectos/{proyecto['codigo']}/importar",
                    headers={"X-CSRF": csrf_de(usuario)} if usuario else {},
                    data={"carpeta_id": carpeta, "ruta": ruta},
                    files={"archivo": (ruta.split("/")[-1], datos, "text/plain")})


def test_arbol_y_versiones(db, mundo, como, directorio_almacen):
    p, ana = mundo["p1"], mundo["ana"]
    web = como("ana@a.test")
    carpeta = primera_carpeta(db, p)
    rutas = ["Estructura/Cálculo/base.txt", "Estructura/Cálculo/losa.bak", "Estructura/notas.txt"]
    for estado in ("importado", "igual"):
        for ruta in rutas:
            assert importar(web, ana, p, carpeta, ruta).json()["estado"] == estado
    assert importar(web, ana, p, carpeta, rutas[0], b"nuevo").json()["estado"] == "version"
    assert len(archivos_del_proyecto(db, p)) == 3
    assert db.execute("SELECT count(*) AS n FROM versiones_archivo WHERE origen='subida'").fetchone()["n"] == 4
    acciones = db.execute("SELECT accion FROM auditoria WHERE detalle->>'importado'='true' ORDER BY id").fetchall()
    assert [a["accion"] for a in acciones] == ["archivo.subir"] * 3 + ["archivo.version"]
    ficha = f"/proyecto/{p['codigo']}"
    html = web.get(ficha).text
    assert html.index("Estructura</h4>") < html.index("Cálculo</h4>") < html.index("base.txt")
    assert "losa.bak" in html and "notas.txt" in html and "webkitdirectory" in html
    assert "Cálculo" not in como("cliente@a.test").get(ficha).text


def test_rutas_y_omisiones(db, mundo, como, directorio_almacen, monkeypatch):
    p = mundo["p1"]
    args = como("ana@a.test"), mundo["ana"], p, primera_carpeta(db, p)
    for ruta in ("../a", "a/../b", "/a", "C:/a", "a\\b", "a//b", "a/./b", "a/" * 9 + "b", "x" * 121):
        assert importar(*args, ruta).status_code == 400
    for nombre in ("Thumbs.db", "DESKTOP.INI", ".DS_Store", "~$plano", "a.DWL", "a.dwl2", "a.tmp"):
        assert importar(*args, "A/" + nombre).json()["estado"] == "omitido"
    monkeypatch.setattr(config, "ARCHIVO_MAX_MB", 0)
    assert importar(*args, "A/b").status_code == 413
    assert not archivos_del_proyecto(db, p)
    assert not db.execute("SELECT id FROM carpetas WHERE padre_id IS NOT NULL").fetchall()


def test_permisos_importar(db, mundo, como, directorio_almacen):
    p = mundo["p1"]
    destino = p, primera_carpeta(db, p), "A/b.txt"
    db.execute("INSERT INTO proyecto_miembros (proyecto_id, usuario_id, rol) VALUES (%s,%s,'lector')",
               (p["id"], mundo["beto"]["id"]))
    db.commit()
    for nombre in ("cliente", "beto"):
        assert importar(como(nombre + "@a.test"), mundo[nombre], *destino).status_code == 403
    assert importar(como("admin@b.test"), mundo["admin_b"], *destino).status_code == 404
    assert importar(como("ana@a.test"), None, *destino).status_code == 403
    assert not archivos_del_proyecto(db, p)
