from io import BytesIO

import pytest
from fpdf import FPDF
from PIL import Image
from pypdf import PdfReader

from tests.test_conector_canal import esperar, pc_falsa as pc_falsa
from tests.test_dispositivos import cabeceras
from tests.test_sesiones import estado, iniciar
from tests.test_subida import directorio_almacen as directorio_almacen, primera_carpeta, subir

INFORME = {
    "resumen": "Compatibilización de la estructura bioclimática.",
    "pasos": ["Se revisó el eje central."],
    "archivos_salida": [
        {"ruta": "planos/planta.pdf", "tipo": "pdf", "descripcion": "Planta"},
        {"ruta": "láminas/vista.png", "tipo": "png", "descripcion": "Vista"},
        {"ruta": "planos/corte.dwg", "tipo": "dwg", "descripcion": "Corte"},
    ],
    "verificaciones": ["Cotas verificadas"],
    "pendientes": [],
    "lecciones_propuestas": ["Comprobar los niveles antes de exportar."],
}


def _pdf():
    documento = FPDF()
    documento.add_page()
    documento.set_font("Helvetica", size=10)
    documento.cell(80, 10, "Salida de prueba")
    return bytes(documento.output())


def _png():
    stream = BytesIO()
    Image.new("RGB", (24, 24), "navy").save(stream, "PNG")
    return stream.getvalue()


def cargar(pc, sid, ruta="planos/planta.pdf", archivo_id=None, *, png=False):
    archivo = ("vista.png", _png(), "image/png") if png else ("planta.pdf", _pdf(), "application/pdf")
    campos = {"ruta": ruta}
    if archivo_id is not None:
        campos["archivo_id"] = archivo_id
    return pc.pc.post(f"/conector/sesiones/{sid}/archivos", data=campos,
                      files={"archivo": archivo}, headers=cabeceras(pc.token))


def terminar(ws, sid, informe=INFORME):
    ws.send_json({"v": 1, "tipo": "sesion_fin", "sesion_id": sid, "informe": informe,
                  "tokens_entrada": 23, "tokens_salida": 17})


@pytest.mark.parametrize("difusion", [True, False])
def test_cierre_y_busqueda(db, mundo, como, pc_falsa, directorio_almacen, difusion):
    ana, p = mundo["ana"], mundo["p1"]
    web, pc = como(ana["email"]), pc_falsa(ana)
    from app.worker import indexar_archivo

    db.execute("UPDATE proyectos SET permite_difusion=%s WHERE empresa_id=%s AND id=%s",
               (difusion, p["empresa_id"], p["id"]))
    db.commit()
    assert subir(web, ana, p, primera_carpeta(db, p), "planta.pdf", _pdf()).status_code == 303
    original = db.execute("SELECT id FROM archivos WHERE proyecto_id=%s", (p["id"],)).fetchone()["id"]
    with pc.ws() as ws:
        ruta, sid, comienzo = iniciar(web, ana, p, pc, ws, archivo_id=original)
        assert comienzo["archivo"] == {"id": original, "nombre": "planta.pdf"}
        assert f"/sesiones/nueva?archivo_id={original}" in web.get(f"/archivos/{original}").text
        pdf = cargar(pc, sid, archivo_id=original)
        assert pdf.status_code == 200 and pdf.json()["archivo_id"] == original
        png = cargar(pc, sid, "láminas/vista.png", png=True)
        assert png.status_code == 200
        assert cargar(pc, sid, "láminas/vista.png", png=True).json() == png.json()
        terminar(ws, sid)
        esperar(lambda: estado(web, ruta)["estado"] == "terminada")
        terminar(ws, sid)
    fila = db.execute("SELECT * FROM sesiones_trabajo WHERE id=%s", (sid,)).fetchone()
    assert (fila["tokens_entrada"], fila["tokens_salida"]) == (23, 17)
    versiones = db.execute(
        """SELECT v.id,v.origen,c.nombre AS carpeta,v.numero FROM versiones_archivo v
             JOIN archivos a ON (a.empresa_id,a.id)=(v.empresa_id,v.archivo_id)
             JOIN carpetas c ON (c.empresa_id,c.proyecto_id,c.id)=(a.empresa_id,a.proyecto_id,a.carpeta_id)
            WHERE a.proyecto_id=%s AND v.origen='sesion'""", (p["id"],),
    ).fetchall()
    assert len(versiones) == 3
    assert {pdf.json()["version_id"], png.json()["version_id"]} <= {v["id"] for v in versiones}
    assert next(v for v in versiones if v["id"] == pdf.json()["version_id"])["numero"] == 2
    informe = next(v for v in versiones if v["carpeta"] == "Bitácora")
    archivo_informe = fila["informe_archivo_id"]
    pdf_informe = web.get(f"/archivos/{archivo_informe}/descargar")
    assert pdf_informe.status_code == 200
    texto = "\n".join(pagina.extract_text() for pagina in PdfReader(BytesIO(pdf_informe.content)).pages)
    assert INFORME["resumen"] in texto and "corte.dwg" in texto and "no subido" in texto
    assert len(db.execute("SELECT 1 FROM auditoria WHERE accion='sesion.cerrada'").fetchall()) == 1
    assert db.execute("SELECT estado,tipo FROM biblioteca_documentos WHERE sesion_origen_id=%s", (sid,)).fetchall() == [
        {"estado": "borrador", "tipo": "leccion"},
    ]
    redes = db.execute("SELECT estado,fotos FROM contenidos_redes WHERE proyecto_id=%s", (p["id"],)).fetchall()
    if difusion:
        assert len(redes) == 1 and redes[0]["estado"] == "borrador"
        assert redes[0]["fotos"][0]["id"] == png.json()["archivo_id"]
    else:
        assert redes == []
    panel = web.get(ruta).text
    assert INFORME["resumen"] in panel and "corte.dwg" in panel and "no subido" in panel
    assert INFORME["lecciones_propuestas"][0] in panel
    indexar_archivo(db, p["empresa_id"], {"version_id": informe["id"]})
    db.commit()
    buscar = f"/proyectos/{p['codigo']}/buscar"
    query = {"q": "estructura bioclimática"}
    resultado = web.get(buscar, params=query).text
    enlace = f'/archivos/{archivo_informe}#page=1'
    assert enlace in resultado
    assert "<mark>estructura</mark>" in resultado and "<mark>bioclimática</mark>" in resultado
    resultado_cliente = como(mundo["cliente"]["email"]).get(buscar, params=query).text
    assert enlace not in resultado_cliente and "<mark>bioclimática</mark>" not in resultado_cliente
    assert como(mundo["beto"]["email"]).get(buscar, params=query).status_code == 404
    otra_empresa = como(mundo["admin_b"]["email"])
    resultado_ajeno = otra_empresa.get(f"/proyectos/{mundo['pb']['codigo']}/buscar", params=query)
    assert resultado_ajeno.status_code == 200
    assert enlace not in resultado_ajeno.text and "<mark>bioclimática</mark>" not in resultado_ajeno.text
    assert otra_empresa.get(f"/archivos/{archivo_informe}/descargar").status_code == 404


def test_bitacora_enlaza_el_informe(db, mundo, como, pc_falsa, directorio_almacen):
    ana, p = mundo["ana"], mundo["p1"]
    web, pc = como(ana["email"]), pc_falsa(ana)
    with pc.ws() as ws:
        ruta, sid, _ = iniciar(web, ana, p, pc, ws)
        terminar(ws, sid, INFORME | {"archivos_salida": [], "lecciones_propuestas": []})
        esperar(lambda: estado(web, ruta)["estado"] == "terminada")
    archivo = db.execute("SELECT informe_archivo_id FROM sesiones_trabajo WHERE id=%s", (sid,)).fetchone()
    ruta_bitacora = f"/proyecto/{p['codigo']}/obra/bitacora"
    enlace = f"/archivos/{archivo['informe_archivo_id']}/versiones/1/descargar"
    admin = como(mundo["admin_a"]["email"])
    r = admin.get(ruta_bitacora)
    assert r.status_code == 200 and f'href="{enlace}"' in r.text
    assert f"Sesión de trabajo N.º {sid}" in r.text
    pdf = admin.get(enlace)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    ajeno = como(mundo["admin_b"]["email"])
    assert enlace not in ajeno.get(ruta_bitacora).text
    assert ajeno.get(enlace).status_code == 404


def test_informe_invalido_no_publica(db, mundo, como, pc_falsa, directorio_almacen):
    ana, p = mundo["ana"], mundo["p1"]
    web, pc = como(ana["email"]), pc_falsa(ana)
    with pc.ws() as ws:
        ruta, sid, _ = iniciar(web, ana, p, pc, ws)
        terminar(ws, sid, INFORME | {"verificaciones": [True]})
        esperar(lambda: estado(web, ruta)["estado"] == "fallida")
    assert "verificaciones" in estado(web, ruta)["error"]
    assert db.execute("SELECT count(*) AS n FROM versiones_archivo").fetchone()["n"] == 0
    assert db.execute("SELECT count(*) AS n FROM biblioteca_documentos").fetchone()["n"] == 0


def test_subida_aislada_y_bloqueada_al_cerrar(db, mundo, como, pc_falsa, directorio_almacen, monkeypatch):
    from app import config

    ana, p, p2 = (mundo[k] for k in ("ana", "p1", "p2"))
    web, pc, otro = como(ana["email"]), pc_falsa(ana), pc_falsa(ana, "Otra PC de Ana")
    beto = mundo["beto"]
    assert subir(como(beto["email"]), beto, p2, primera_carpeta(db, p2), "ajeno.pdf", _pdf()).status_code == 303
    ajeno = db.execute("SELECT id FROM archivos WHERE proyecto_id=%s", (p2["id"],)).fetchone()["id"]
    with pc.ws() as ws:
        ruta, sid, _ = iniciar(web, ana, p, pc, ws)
        assert cargar(otro, sid).status_code == 404
        assert cargar(pc, sid, archivo_id=ajeno).status_code == 404
        with monkeypatch.context() as limites:
            limites.setattr(config, "ARCHIVO_MAX_MB", 0)
            assert cargar(pc, sid).status_code == 413
        terminar(ws, sid, INFORME | {"archivos_salida": [], "lecciones_propuestas": []})
        esperar(lambda: estado(web, ruta)["estado"] == "terminada")
        assert cargar(pc, sid).status_code == 409
    assert db.execute("SELECT count(*) AS n FROM sesion_archivos").fetchone()["n"] == 0
    assert db.execute("SELECT count(*) AS n FROM versiones_archivo WHERE archivo_id=%s", (ajeno,)).fetchone()["n"] == 1
