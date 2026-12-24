"""La vista histórica aplica la misma autorización que el archivo."""
from tests.conftest import csrf_de
from tests.test_subida import directorio_almacen as directorio_almacen
from tests.test_visor import crear_archivo as crear_archivo


def comprobar_acceso(como, web, ruta, vista):
    assert web.get(f"{ruta}/versiones/99/{vista}").status_code == 404
    for email in ("admin@b.test", "beto@a.test", "cliente@a.test"):
        assert como(email).get(f"{ruta}/versiones/1/{vista}").status_code == 404


def test_pdf_por_version(crear_archivo, como, mundo):
    web, ruta = crear_archivo("plano.pdf", b"%PDF-1.7", "application/pdf")
    assert web.post(ruta + "/versiones", data={"csrf": csrf_de(mundo["ana"])},
                    files={"archivo": ("plano.pdf", b"%PDF-2", "application/pdf")}).status_code == 303
    for n, contenido in enumerate((b"%PDF-1.7", b"%PDF-2"), 1):
        r = web.get(f"{ruta}/versiones/{n}/vista.pdf")
        assert r.status_code == 200 and r.content == contenido
        assert r.headers["content-type"] == "application/pdf"
        assert r.headers["cache-control"] == "private, no-store"
        assert r.headers["x-content-type-options"] == "nosniff"
    comprobar_acceso(como, web, ruta, "vista.pdf")
    assert 'id="comparar-versiones"' in web.get(ruta).text
    _, otra = crear_archivo("falso.pdf", b"otro", "application/pdf")
    assert web.get(otra + "/versiones/1/vista.pdf").status_code == 404


def test_plano_por_version(crear_archivo, db, como, mundo):
    from tests.test_busqueda import procesar_pendientes
    from tests.test_dxf import _plano

    datos = _plano()
    web, ruta = crear_archivo("Planta.dxf", datos, "application/octet-stream")
    procesar_pendientes(db)
    vistas = ("vista.dxf", "vista.svg", "contenido")
    actuales = {v: web.get(f"{ruta}/{v}") for v in vistas}
    assert web.post(ruta + "/versiones", data={"csrf": csrf_de(mundo["ana"])},
                    files={"archivo": ("Planta.dxf", datos + b"\n", "application/octet-stream")}).status_code == 303
    procesar_pendientes(db)
    for vista, actual in actuales.items():
        r = web.get(f"{ruta}/versiones/1/{vista}")
        assert r.status_code == actual.status_code == 200 and r.content == actual.content
        for clave in ("content-type", "cache-control", "x-content-type-options",
                      "content-disposition", "content-security-policy"):
            assert r.headers.get(clave) == actual.headers.get(clave)
        comprobar_acceso(como, web, ruta, vista)
    assert 'data-tipo="plano"' in web.get(ruta).text


def test_derivado_invalido_no_bloquea_historial(crear_archivo, db):
    web, ruta = crear_archivo("Informe.docx", b"doc", "application/octet-stream")
    db.execute("""UPDATE versiones_archivo SET derivados='{"pdf":{"sha256":"abc"}}'""")
    db.commit()
    assert web.get(ruta).status_code == 200
    assert web.get(ruta + "/versiones/1/vista.pdf").status_code == 404
