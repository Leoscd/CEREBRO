from datetime import date
from io import BytesIO

import pytest
from PIL import Image

from app.services import partes
from tests.conftest import csrf_de
from tests.test_formularios_navegador import formulario
from tests.test_subida import directorio_almacen as directorio_almacen, primera_carpeta, subir


def permiso(db, p, valor):
    db.execute("UPDATE proyectos SET permite_difusion=%s WHERE empresa_id=%s AND id=%s", (valor, p["empresa_id"], p["id"]))
    db.commit()


@pytest.fixture
def redes(db, mundo, como, directorio_almacen):
    p, u = mundo["p1"], mundo["admin_a"]
    permiso(db, p, True)
    cliente = como(u["email"])
    imagen = BytesIO()
    Image.new("RGB", (32, 48), "navy").save(imagen, "PNG")
    parte, _ = partes.crear_borrador(db, u, p, date(2026, 11, 20))
    imagen.seek(0)
    partes.agregar_foto(db, u, p, parte["id"], imagen, "Replanteo", None)
    db.execute("UPDATE reportes_obra SET estado='confirmado', numero=1, confirmado_en=now() WHERE id=%s", (parte["id"],))
    otro, _ = partes.crear_borrador(db, u, p, date(2026, 11, 21))
    imagen.seek(0)
    partes.agregar_foto(db, u, p, otro["id"], imagen, "Parte pendiente", None)
    db.commit()
    assert subir(cliente, u, p, primera_carpeta(db, p), "Fachada.png", imagen.getvalue(), "image/png").status_code == 303
    base = f"/proyecto/{p['codigo']}/redes"
    archivo = db.execute("SELECT id FROM archivos WHERE nombre='Fachada.png'").fetchone()["id"]
    foto = db.execute("SELECT id FROM fotos_obra WHERE reporte_id=%s", (parte["id"],)).fetchone()["id"]
    return cliente, base, [f"foto_obra:{foto}", f"archivo:{archivo}"]


def crear_contenido(redes, tipo="carrusel"):
    cliente, base, fotos = redes
    datos = formulario(cliente, base, tipo=tipo, titulo="Casa del patio")
    r = cliente.post(base, data=datos | {"fotos": fotos, "texto": "La obra", "hashtags": "#obra #patio"})
    assert r.status_code == 303, r.text
    return r.headers["location"]


def test_ciclo_y_auditoria(db, redes, mundo):
    cliente, base, fotos = redes
    html = cliente.get(base).text
    assert "Replanteo" in html and "Fachada.png" in html and "Parte pendiente" not in html
    ruta = crear_contenido(redes)
    campos = {"csrf": csrf_de(mundo["admin_a"])}
    for accion, datos in [("editar", {"titulo": "Obra", "fotos": fotos}), ("listo", {}), ("publicado", {})]:
        assert cliente.post(ruta + "/" + accion, data=campos | datos).status_code == 303
    contenido = db.execute("SELECT * FROM contenidos_redes").fetchone()
    assert contenido["estado"] == "publicado" and contenido["publicado_en"] and contenido["titulo"] == "Obra"
    assert {f["origen"] for f in contenido["fotos"]} == {"foto_obra", "archivo"}
    assert db.execute("SELECT count(*) AS n FROM auditoria WHERE objeto='contenido_redes'").fetchone()["n"] == 4


def test_revocar_difusion(db, redes, mundo):
    from app.services.redes.contenidos import fotos_difundibles

    cliente, base, fotos = redes
    ruta = crear_contenido(redes)
    permiso(db, mundo["p1"], False)
    assert fotos_difundibles(db, mundo["admin_a"], mundo["p1"]) == []
    sha = db.execute("SELECT sha256 FROM fotos_obra LIMIT 1").fetchone()["sha256"]
    for url in (base, ruta):
        html = cliente.get(url).text
        assert "difusión" in html and "/archivos/" not in html and "/fotos/" not in html and sha not in html
    data = {"csrf": csrf_de(mundo["admin_a"])}
    assert cliente.post(ruta + "/editar", data=data | {"titulo": "x", "fotos": fotos}).status_code == 400
    assert cliente.post(ruta + "/listo", data=data).status_code == 409


def test_aislamiento(db, redes, mundo, como):
    cliente, base, fotos = redes
    ruta = crear_contenido(redes)
    # Los códigos se repiten entre empresas. B ve su propio listado y nunca el contenido de A.
    otro_admin = como(mundo["admin_b"]["email"])
    assert "Casa del patio" not in otro_admin.get(base).text
    assert otro_admin.get(ruta).status_code == 404
    db.execute("UPDATE proyectos SET codigo='PR-2026-999' WHERE empresa_id=%s AND id=%s",
               (mundo["eb"]["id"], mundo["pb"]["id"]))
    db.commit()
    for usuario in (mundo["cliente"], mundo["admin_b"]):
        ajeno = como(usuario["email"])
        for url in (base, ruta):
            assert ajeno.get(url).status_code == 404
        for url in (base, ruta + "/editar", ruta + "/listo", ruta + "/publicado"):
            assert ajeno.post(url, data={"csrf": csrf_de(usuario), "titulo": "x", "tipo": "reel"}).status_code == 404
    otro = mundo["p2"]
    permiso(db, otro, True)
    data = {"csrf": csrf_de(mundo["admin_a"]), "titulo": "x", "tipo": "reel", "fotos": fotos}
    assert cliente.post(f"/proyecto/{otro['codigo']}/redes", data=data).status_code == 400
