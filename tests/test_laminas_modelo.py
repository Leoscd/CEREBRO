"""Permisos y orden de las láminas asociadas a la versión de un modelo."""
from tests.conftest import csrf_de
from tests.test_subida import archivos_del_proyecto, primera_carpeta, subir
from tests.test_subida import directorio_almacen as directorio_almacen


def _crear(db, cliente, usuario, proyecto, nombre, contenido):
    respuesta = subir(cliente, usuario, proyecto, primera_carpeta(db, proyecto), nombre, contenido)
    assert respuesta.status_code == 303
    archivo = archivos_del_proyecto(db, proyecto)[-1]
    assert archivo["nombre"] == nombre
    return archivo["id"]


def _asociar(cliente, usuario, ruta, pdf_id, numero, nombre):
    return cliente.post(ruta, data={"csrf": csrf_de(usuario), "pdf_id": pdf_id,
                                    "numero": numero, "nombre": nombre}, follow_redirects=False)


def test_laminas_ordenadas_auditadas_y_del_mismo_proyecto(db, mundo, como, directorio_almacen):
    usuario = mundo["admin_a"]
    web = como("admin@a.test")
    proyecto = mundo["p1"]
    modelo = _crear(db, web, usuario, proyecto, "Modelo.ifc", b"ISO-10303-21;")
    corte = _crear(db, web, usuario, proyecto, "Corte.pdf", b"%PDF-1.7\ncorte\n%%EOF")
    planta = _crear(db, web, usuario, proyecto, "Planta.pdf", b"%PDF-1.7\nplanta\n%%EOF")
    externo = _crear(db, web, usuario, mundo["p2"], "Otra.pdf", b"%PDF-1.7\n%%EOF")
    ruta = f"/archivos/{modelo}/laminas"

    assert _asociar(web, usuario, ruta, externo, "A-01", "Otra").status_code == 400
    assert web.post(ruta, data={"pdf_id": corte, "numero": "A-10", "nombre": "Corte"}).status_code == 403
    assert _asociar(web, usuario, ruta, corte, "A-10", "Corte").status_code == 303
    assert _asociar(web, usuario, ruta, planta, "A-2", "Planta baja").status_code == 303
    assert _asociar(web, usuario, ruta, planta, "A-2", "Planta baja").status_code == 303

    listado = web.get(ruta).json()["laminas"]
    assert [(fila["numero"], fila["nombre"], fila["pdf_id"]) for fila in listado] == [
        ("A-2", "Planta baja", planta), ("A-10", "Corte", corte),
    ]
    ficha = web.get(f"/archivos/{modelo}").text
    assert 'value="laminas"' in ficha and 'value="plano"' in ficha
    assert ficha.index("A-2 · Planta baja") < ficha.index("A-10 · Corte")
    eventos = db.execute("SELECT count(*) AS cantidad FROM auditoria WHERE accion = 'archivo.asociar_lamina'").fetchone()
    assert eventos["cantidad"] == 2

    assert web.post(f"/archivos/{modelo}/versiones", data={"csrf": csrf_de(usuario)},
                    files={"archivo": ("Modelo.ifc", b"ISO-10303-21; HEADER;", "application/octet-stream")},
                    follow_redirects=False).status_code == 303
    assert web.get(ruta).json() == {"laminas": []}


def test_laminas_aislan_modelo_y_pdf(db, mundo, como, directorio_almacen):
    admin = mundo["admin_a"]
    web = como("admin@a.test")
    modelo = _crear(db, web, admin, mundo["p1"], "Modelo.rvt", b"RVT de prueba")
    pdf = _crear(db, web, admin, mundo["p1"], "Plano.pdf", b"%PDF-1.7\n%%EOF")
    ruta = f"/archivos/{modelo}/laminas"
    assert _asociar(web, admin, ruta, pdf, "01", "Privada").status_code == 303
    for correo, usuario in (("admin@b.test", mundo["admin_b"]), ("cliente@a.test", mundo["cliente"])):
        ajeno = como(correo)
        assert ajeno.get(ruta).status_code == 404
        assert _asociar(ajeno, usuario, ruta, pdf, "01", "Ajena").status_code == 404

    db.execute("UPDATE archivos SET visible_cliente = true WHERE id = %s", (modelo,))
    db.commit()
    cliente = como("cliente@a.test")
    assert cliente.get(ruta).json() == {"laminas": []}
    assert f"/archivos/{pdf}/contenido" not in cliente.get(f"/archivos/{modelo}").text
    assert _asociar(cliente, mundo["cliente"], ruta, pdf, "01", "Privada").status_code == 403
    db.execute("UPDATE archivos SET visible_cliente = true WHERE id = %s", (pdf,))
    db.commit()
    assert cliente.get(ruta).json()["laminas"][0]["pdf_id"] == pdf
