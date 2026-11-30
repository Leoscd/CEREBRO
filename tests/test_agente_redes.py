import json

from app import config, worker
from app.agentes.modelo_falso import ModeloFalso
from tests.conftest import csrf_de
from tests.test_redes import crear_contenido, permiso, redes as redes
from tests.test_subida import directorio_almacen as directorio_almacen


def modelo(monkeypatch, herramienta, argumentos):
    from app.agentes import redes as agente

    monkeypatch.setattr(config, "AGENTES_PROVEEDOR", "falso")
    monkeypatch.setattr(agente, "crear_modelo_falso",
                        lambda: ModeloFalso(herramienta, argumentos, responder=lambda salida: salida))


def consultar(cliente, ruta, u, **datos):
    return cliente.post(ruta + "/agente", headers={"X-CSRF": csrf_de(u)}, json={"mensaje": "Revisá la ficha.", **datos})


def decidir(cliente, datos, u, accion):
    llamada, = datos["aprobaciones"]
    return cliente.post(f"/agentes/runs/{datos['run_id']}/tool-calls/{llamada['id']}/{accion}",
                        headers={"X-CSRF": csrf_de(u)})


def test_copy_y_conversacion_por_contenido(db, mundo, redes, monkeypatch):
    cliente, u = redes[0], mundo["admin_a"]
    uno, dos = crear_contenido(redes), crear_contenido(redes)
    assert 'data-agente="Redes"' in cliente.get(uno).text
    assert cliente.post(uno + "/agente", json={"mensaje": "Hola"}).status_code == 403
    for accion, texto in [("aprobar", "Nuevo copy"), ("rechazar", "Descartado")]:
        modelo(monkeypatch, "actualizar_texto", {"texto": texto, "hashtags": ["#estudio"]})
        r = consultar(cliente, uno, u)
        assert r.status_code == 200, r.text
        datos = r.json()
        assert datos["estado"] == "esperando_aprobacion"
        assert cliente.get(uno + "/agente").json()["aprobaciones"] == datos["aprobaciones"]
        assert cliente.get(dos + "/agente").json()["conversacion_id"] is None
        assert consultar(cliente, dos, u, conversacion_id=datos["conversacion_id"]).status_code == 404
        assert db.execute("SELECT texto FROM contenidos_redes ORDER BY id LIMIT 1").fetchone()["texto"] != texto
        assert decidir(cliente, datos, u, accion).status_code == 200
    c1, c2 = db.execute("SELECT texto,hashtags FROM contenidos_redes ORDER BY id").fetchall()
    assert c1 == {"texto": "Nuevo copy", "hashtags": ["#estudio"]} and c2["texto"] == "La obra"


def test_guion(db, mundo, redes, monkeypatch):
    cliente, u = redes[0], mundo["admin_a"]
    ruta = crear_contenido(redes, "reel")
    escena = {"duracion_segundos": 50, "texto_pantalla": "Patio", "locucion": "Recorré el patio."}
    modelo(monkeypatch, "guardar_guion_reel", {"escenas": [escena, escena]})
    assert consultar(cliente, ruta, u).status_code == 422
    assert not db.execute("SELECT 1 FROM tool_calls WHERE estado='pendiente'").fetchone()
    modelo(monkeypatch, "guardar_guion_reel", {"escenas": [escena]})
    assert decidir(cliente, consultar(cliente, ruta, u).json(), u, "aprobar").status_code == 200
    assert db.execute("SELECT guion FROM contenidos_redes").fetchone()["guion"] == [escena]


def test_fotos_y_carrusel_revalidan_difusion(db, mundo, redes, monkeypatch):
    cliente, u = redes[0], mundo["admin_a"]
    ruta = crear_contenido(redes)
    modelo(monkeypatch, "fotos_difundibles", {})
    vistas = json.loads(consultar(cliente, ruta, u).json()["respuesta"])
    assert {f["id"] for f in vistas} == set(redes[2]) and all(set(f) == {"id", "descripcion"} for f in vistas)
    modelo(monkeypatch, "elegir_fotos", {"ids": redes[2][:1]})
    assert decidir(cliente, consultar(cliente, ruta, u).json(), u, "aprobar").status_code == 200
    assert len(db.execute("SELECT fotos FROM contenidos_redes").fetchone()["fotos"]) == 1
    modelo(monkeypatch, "generar_carrusel", {})
    pendiente = consultar(cliente, ruta, u).json()
    permiso(db, mundo["p1"], False)
    assert decidir(cliente, pendiente, u, "aprobar").status_code == 409
    modelo(monkeypatch, "fotos_difundibles", {})
    assert json.loads(consultar(cliente, ruta, u).json()["respuesta"]) == []
    for nombre, args in [("elegir_fotos", {"ids": redes[2]}), ("generar_carrusel", {})]:
        modelo(monkeypatch, nombre, args)
        assert consultar(cliente, ruta, u).status_code == 409
    assert not db.execute("SELECT 1 FROM jobs WHERE tipo='redes.carrusel'").fetchone()
    permiso(db, mundo["p1"], True)
    modelo(monkeypatch, "generar_carrusel", {})
    assert decidir(cliente, consultar(cliente, ruta, u).json(), u, "aprobar").status_code == 200
    trabajos = db.execute("SELECT empresa_id,payload FROM jobs WHERE tipo='redes.carrusel'").fetchall()
    trabajo, = trabajos
    worker.MANEJADORES["redes.carrusel"](db, trabajo["empresa_id"], trabajo["payload"])
    db.commit()
    modelo(monkeypatch, "kit_publicacion", {})
    assert consultar(cliente, ruta, u).json()["respuesta"] == ruta + "/kit.zip"


def test_aislamiento_y_configuracion(mundo, como, redes, monkeypatch):
    cliente, u = redes[0], mundo["admin_a"]
    ruta = crear_contenido(redes)
    for otro in (mundo["admin_b"], mundo["cliente"]):
        ajeno = como(otro["email"])
        assert ajeno.get(ruta + "/agente").status_code == 404
        assert consultar(ajeno, ruta, otro).status_code == 404
    otra = ruta.replace(mundo["p1"]["codigo"], mundo["p2"]["codigo"])
    assert consultar(cliente, otra, u).status_code == 404
    monkeypatch.setattr(config, "AGENTES_PROVEEDOR", "openai")
    monkeypatch.setattr(config, "MODELO_REDES", "")
    r = consultar(cliente, ruta, u)
    assert r.status_code == 503 and "MODELO_REDES" in r.text
    modelo(monkeypatch, "kit_publicacion", {})
    monkeypatch.setattr(config, "REDES_CONSULTAS_POR_HORA", 1)
    assert "no hay placas" in consultar(cliente, ruta, u).json()["respuesta"]
    assert consultar(cliente, crear_contenido(redes), u).status_code == 429
