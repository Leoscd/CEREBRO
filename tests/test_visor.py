"""Visor local, tipo de contenido y aislamiento de archivos."""
import pytest

from tests.test_subida import archivos_del_proyecto, primera_carpeta, subir
from tests.test_subida import directorio_almacen as directorio_almacen


@pytest.fixture()
def crear_archivo(db, mundo, como, directorio_almacen):
    proyecto = mundo["p1"]
    carpeta = primera_carpeta(db, proyecto)
    cliente = como("ana@a.test")

    def crear(nombre, contenido, mime):
        assert subir(cliente, mundo["ana"], proyecto, carpeta, nombre, contenido, mime).status_code == 303
        ruta = "/archivos/{}".format(archivos_del_proyecto(db, proyecto)[-1]["id"])
        return cliente, ruta

    return crear


def test_pdf_referencia_visor_local_y_enlace_en_ficha(crear_archivo, mundo):
    cliente, ruta = crear_archivo("Plano.pdf", b"%PDF-1.7", "application/pdf")
    ficha = cliente.get(f"/proyecto/{mundo['p1']['codigo']}")
    assert f'href="{ruta}"' in ficha.text
    pagina = cliente.get(ruta)
    assert pagina.status_code == 200
    assert 'id="visor-pdf"' in pagina.text
    assert 'id="panel-agente"' in pagina.text
    assert '/static/vendor/pdfjs/pdf.mjs' in pagina.text
    assert 'src="https://' not in pagina.text
    assert cliente.get("/static/vendor/pdfjs/pdf.mjs").status_code == 200


@pytest.mark.parametrize("extension", ["dxf", "dwg"])
def test_plano_cad_privado(crear_archivo, db, como, extension):
    from io import BytesIO

    from psycopg.types.json import Jsonb

    from app.services import almacen
    from tests.test_busqueda import procesar_pendientes
    from tests.test_dxf import _plano

    contenido = _plano()
    web, ruta = crear_archivo("Planta." + extension, contenido if extension == "dxf" else b"DWG", "application/octet-stream")
    if extension == "dwg":
        assert web.get(ruta + "/vista.dxf").status_code == 404
        sha, tamano = almacen.guardar(BytesIO(contenido))
        derivados = {"dxf": {"sha256": sha, "tamano": tamano}, "svg": {"sha256": sha},
                     "meta": {"dxf": {"capas": [{"nombre": "COTAS", "encendida": True}]}}}
        db.execute("UPDATE versiones_archivo SET derivados=%s WHERE archivo_id=%s",
                   (Jsonb(derivados), int(ruta.split("/")[-1])))
        db.commit()
    else:
        procesar_pendientes(db)
    html = web.get(ruta).text
    assert "/static/bundles/cad/cad.js" in html and 'data-capa="COTAS"' in html
    assert 'id="unidad-cad"' in html and "Unidad del dibujo" in html
    assert 'data-marcas="plano"' in html
    assert 'id="aviso-unidad"' in html
    if extension == "dxf":
        assert 'data-unidad="m"' in html
    else:
        assert "No se pudo confirmar" in html
    assert ruta + "/vista.svg" in html
    respuesta = web.get(ruta + "/vista.dxf")
    assert respuesta.content == contenido
    assert respuesta.headers["content-type"] == "image/vnd.dxf"
    assert respuesta.headers["x-content-type-options"] == "nosniff"
    assert respuesta.headers["cache-control"] == "private, no-store"
    assert como("admin@b.test").get(ruta + "/vista.dxf").status_code == 404


def test_pdf_inline_y_archivos_activos_como_descarga(crear_archivo):
    for nombre, datos, mime, disposicion in [
        ("Plano.pdf", b"%PDF-1.7", "application/pdf", "inline"),
        ("imagen.svg", b"<svg/>", "image/svg+xml", "attachment"),
        ("pagina.html", b"<h1>Vista</h1>", "text/html", "attachment"),
        ("pagina.html", b"<h1>Vista</h1>", "application/pdf", "attachment"),
    ]:
        cliente, ruta = crear_archivo(nombre, datos, mime)
        respuesta = cliente.get(f"{ruta}/contenido")
        assert respuesta.status_code == 200
        assert respuesta.content == datos
        assert respuesta.headers["content-disposition"].startswith(disposicion)
        assert respuesta.headers["x-content-type-options"] == "nosniff"


def test_visor_y_contenido_de_archivo_ajeno_devuelven_404(crear_archivo, como):
    ana, ruta = crear_archivo("Plano.pdf", b"%PDF-1.7", "application/pdf")
    for email in ("admin@b.test", "cliente@a.test"):
        cliente = como(email)
        assert cliente.get(ruta).status_code == 404
        assert cliente.get(f"{ruta}/contenido").status_code == 404
    assert ana.get(ruta).status_code == 200


@pytest.mark.parametrize(("extension", "contenido", "esperado"), [
    ("glb", b"glTF\x02\0\0\0", "modelo3d"),
    ("glb", b"texto", None),
    ("ifc", b"ISO-10303-21;", "modelo3d"),
    ("ifc", b"texto", None),
    ("stl", b"solid Cubo\n", "modelo3d"),
    ("stl", bytes(80) + b"\x01\0\0\0" + bytes(50), "modelo3d"),
    ("stl", bytes(80) + b"\x01\0\0\0", None),
])
def test_cabecera_modelo3d(tmp_path, extension, contenido, esperado):
    from app.routers.archivos import _tipo_de_vista

    blob = tmp_path / "modelo"
    blob.write_bytes(contenido)
    assert _tipo_de_vista(blob, "application/octet-stream", extension) == esperado


@pytest.mark.parametrize("extension,datos", [
    ("glb", b"glTF\x02\0\0\0"), ("obj", b"v 0 0 0\n"), ("stl", b"solid Cubo\n"),
])
def test_modelo3d_visor_local_descarga_y_aislamiento(crear_archivo, como, extension, datos):
    cliente, ruta = crear_archivo(f"Mi modelo.{extension}", datos, "application/octet-stream")
    pagina = cliente.get(ruta)
    assert pagina.status_code == 200
    assert 'id="visor-modelo3d"' in pagina.text and 'id="panel-agente"' in pagina.text
    assert f'data-nombre="Mi modelo.{extension}"' in pagina.text
    assert '/static/vendor/o3dv/o3dv.min.js?v=' in pagina.text
    assert 'web-ifc-api-iife.js' not in pagina.text
    script = cliente.get("/static/archivo.js").text
    assert all(host not in pagina.text + script for host in ("cdn", "unpkg", "jsdelivr"))
    contenido = cliente.get(ruta + "/contenido")
    assert contenido.content == datos
    assert contenido.headers["content-disposition"].startswith("attachment")
    assert como("admin@b.test").get(ruta + "/contenido").status_code == 404


def test_ifc_bundle_local_y_controles(crear_archivo):
    cliente, ruta = crear_archivo("Modelo.ifc", b"ISO-10303-21;", "application/octet-stream")
    pagina = cliente.get(ruta)
    assert pagina.status_code == 200
    assert '/static/bundles/modelo/modelo.js' in pagina.text
    assert 'src="https://' not in pagina.text and 'o3dv.min.js' not in pagina.text
    assert 'data-marcas="modelo"' in pagina.text
    for control in ("Corte", "Piso", "Medir", "Propiedades"):
        assert control in pagina.text
    assert cliente.get("/static/bundles/modelo/modelo.js").status_code == 200


def test_ifc_fragmento_vigente_solo_del_proyecto(crear_archivo, db, como, monkeypatch):
    from app import worker
    from tests.test_ifc import _modelo

    cliente, ruta = crear_archivo("Modelo.ifc", _modelo(), "application/octet-stream")
    monkeypatch.setattr(worker, "_UMBRAL_FRAG", 0)
    monkeypatch.setattr(worker, "_convertir_ifc_a_frag", lambda _ifc, salida: salida.write_bytes(b"fragmento"))
    version = db.execute("SELECT id, empresa_id FROM versiones_archivo").fetchone()
    worker.procesar_ifc(db, version["empresa_id"], {"version_id": version["id"]})
    db.commit()
    assert f'{ruta}/vista.frag' in cliente.get(ruta).text
    respuesta = cliente.get(f'{ruta}/vista.frag')
    assert respuesta.content == b"fragmento" and respuesta.headers["cache-control"] == "private, no-store"
    for correo in ("admin@b.test", "cliente@a.test"):
        assert como(correo).get(f'{ruta}/vista.frag').status_code == 404


@pytest.mark.parametrize("nombre,datos,visor", [
    ("Plano.pdf", b"%PDF-1.7", "pdf"),
    ("Plano.dxf", b"0\nEOF\n", "imagen"),
    ("Casa.ifc", b"ISO-10303-21;", "modelo3d"),
    ("Casa.glb", b"glTF\x02\0\0\0", "modelo3d"),
])
def test_pantalla_unica(crear_archivo, db, nombre, datos, visor):
    web, ruta = crear_archivo(nombre, datos, "application/pdf" if visor == "pdf" else "application/octet-stream")
    if visor == "imagen":
        db.execute("""UPDATE versiones_archivo SET derivados='{"svg":"plano","meta":{"dxf":{"capas":[]}}}'
                      WHERE archivo_id=%s""", (int(ruta.split("/")[-1]),))
        db.commit()
    html = web.get(ruta).text
    assert f'id="visor-{visor}"' in html
    assert html.count('role="tab"') == 4
    assert "/static/agente.js" in html and "/static/sesion.js" in html
    for tab in ("ia", "sesion", "comentarios", "versiones"):
        assert f'aria-controls="zona-{tab}"' in html
    assert "Pedir un cambio" in html and "Conectá tu PC" in html
    assert "ana" in html and "Subida" in html and "Comparar" in html


def test_cliente_autorizado_solo_visor_y_panel_publico(crear_archivo, db, como):
    _, ruta = crear_archivo("A.pdf", b"%PDF-1.7", "application/pdf")
    db.execute("UPDATE archivos SET visible_cliente=true WHERE id=%s", (int(ruta.split("/")[-1]),))
    db.commit()
    html = como("cliente@a.test").get(ruta).text
    assert 'id="visor-pdf"' in html and 'id="zona-versiones"' in html
    assert "/static/agente.js" not in html and "/static/sesion.js" not in html
    assert "zona-ia" not in html and "zona-sesion" not in html and "panel-agente" not in html
    assert como("admin@b.test").get(ruta).status_code == 404
