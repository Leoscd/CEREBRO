import re
from hashlib import sha256

from app.services import limitador
from tests.conftest import csrf_de

CUENTA = "/cuenta/dispositivos"
VINCULAR = "/conector/vincular"
YO = "/conector/yo"
JSON = {"Accept": "application/json"}


def generar(cliente, usuario):
    r = cliente.post(f"{CUENTA}/codigo", data={"csrf": csrf_de(usuario)})
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-store"
    codigo = re.search(r'<code id="codigo-vinculacion">([A-HJ-NP-Z2-9]{8})</code>', r.text).group(1)
    assert codigo not in cliente.get(CUENTA).text
    return codigo


def vincular(conector, codigo, nombre="PC de prueba"):
    return conector.post(VINCULAR, json={"codigo": codigo, "nombre_equipo": nombre}, headers=JSON)


def cabeceras(token):
    return JSON | {"Authorization": f"Bearer {token}"}


def test_vinculacion_y_hash(db, mundo, como, app_client):
    usuario = mundo["ana"]
    web, pc = como(usuario["email"]), app_client()
    assert CUENTA in web.get("/mi-cuenta").text
    assert web.post(f"{CUENTA}/codigo").status_code == 403
    codigo = generar(web, usuario)
    r = vincular(pc, codigo)
    assert r.status_code == 200
    token = r.json()["token"]
    assert len(token) == 43
    yo = pc.get(YO, headers=cabeceras(token)).json()
    assert yo["usuario_id"] == usuario["id"] and yo["empresa_id"] == usuario["empresa_id"]
    assert yo["nombre"] == "PC de prueba" and "token_hash" not in yo
    d = db.execute("SELECT * FROM dispositivos WHERE id=%s", (yo["id"],)).fetchone()
    assert d["token_hash"] == sha256(token.encode()).hexdigest()
    assert d["ultimo_contacto_en"] is not None
    c = db.execute("SELECT * FROM codigos_vinculacion").fetchone()
    assert c["codigo_hash"] != codigo and c["usado_en"] is not None
    assert db.execute("SELECT accion FROM auditoria WHERE objeto='dispositivo'").fetchone() == {
        "accion": "dispositivo.vinculado"
    }


def test_codigo_invalido_usado_vencido_y_limite(db, mundo, como, app_client, monkeypatch):
    from collections import defaultdict, deque

    monkeypatch.setattr(limitador, "_fallos", defaultdict(deque))
    usuario = mundo["ana"]
    web, pc = como(usuario["email"]), app_client()
    usado = generar(web, usuario)
    assert vincular(pc, usado).status_code == 200
    vencido = generar(web, usuario)
    db.execute("UPDATE codigos_vinculacion SET vence_en=now()-interval '1 second' WHERE usado_en IS NULL")
    db.commit()
    mensajes = []
    for codigo in (usado, vencido, "00000000"):
        r = vincular(pc, codigo)
        assert r.status_code == 400
        mensajes.append(r.json()["detail"])
    assert len(set(mensajes)) == 1
    for _ in range(limitador.TOPE_POR_IP - 3):
        assert vincular(pc, "00000000").status_code == 400
    assert vincular(pc, "00000000").status_code == 429


def test_revocacion_y_aislamiento(db, mundo, como, app_client):
    usuario = mundo["ana"]
    web, pc = como(usuario["email"]), app_client()
    nombre = "Estación personal de Ana"
    token = vincular(pc, generar(web, usuario), nombre).json()["token"]
    dispositivo = pc.get(YO, headers=cabeceras(token)).json()["id"]
    ruta = f"{CUENTA}/{dispositivo}/revocar"
    assert nombre in web.get(CUENTA).text
    for otro in (mundo["beto"], mundo["admin_a"], mundo["admin_b"]):
        ajeno = como(otro["email"])
        assert nombre not in ajeno.get(CUENTA).text
        assert ajeno.post(ruta, data={"csrf": csrf_de(otro)}).status_code == 404
    assert web.post(ruta).status_code == 403
    assert web.post(ruta, data={"csrf": csrf_de(usuario)}).status_code == 303
    assert pc.get(YO, headers=cabeceras(token)).status_code == 401
    assert db.execute(
        "SELECT 1 FROM auditoria WHERE accion='dispositivo.revocado' AND usuario_id=%s", (usuario["id"],)
    ).fetchone()
