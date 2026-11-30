import json

import pytest
from psycopg.errors import CheckViolation, UniqueViolation

from app import config
from app.agentes.modelo_falso import ModeloFalso
from tests.conftest import csrf_de
from tests.test_gerencia import _corridas

RUTA = "/gerencia/agente"


def _consultar(cliente, user, **datos):
    return cliente.post(RUTA, headers={"X-CSRF": csrf_de(user)}, json={"mensaje": "¿Qué uso de IA tenemos?", **datos})


def test_uso_ia_del_estudio_y_solo_lectura(db, mundo, como, monkeypatch):
    a, b = mundo["admin_a"], mundo["admin_b"]
    ca, cb = como(a["email"]), como(b["email"])
    assert 'data-agente="Gerencia"' in ca.get("/gerencia").text
    from app.agentes import gerencia

    _corridas(db, mundo["p1"], a, "obra", [(0, 140, 60), (5, 320, 180)])
    _corridas(db, mundo["pb"], b, "obra", [(1, 901, 401)])
    db.commit()

    def responder(salida):
        datos = json.loads(salida)
        assert datos["dias"] == 30
        return json.dumps(next(f for f in datos["agentes"] if f["agente"] == "obra"))

    monkeypatch.setattr(config, "AGENTES_PROVEEDOR", "falso")
    monkeypatch.setattr(gerencia, "crear_modelo_falso",
                        lambda: ModeloFalso("uso_ia", {"dias": 30}, responder=responder))
    herramientas = gerencia.crear_agente(gerencia.crear_modelo_falso()).tools
    assert {t.name for t in herramientas} == {"proyectos_atrasados", "presupuesto_vs_gastado",
                                             "precios_que_subieron", "uso_ia", "actividad_equipo"}
    assert all(not t.needs_approval for t in herramientas)
    assert ca.get(RUTA).json()["conversacion_id"] is None
    assert ca.post(RUTA, json={"mensaje": "Hola"}).status_code == 403
    ids = []
    for cliente, user, suma in [(ca, a, (2, 460, 240)), (cb, b, (1, 901, 401))]:
        r = _consultar(cliente, user)
        assert r.status_code == 200, r.text
        datos = r.json()
        ids.append(datos["conversacion_id"])
        salida = json.loads(datos["respuesta"])
        assert (salida["corridas"], salida["tokens_entrada"], salida["tokens_salida"]) == suma
        historial = cliente.get(RUTA).json()
        assert historial["conversacion_id"] == ids[-1]
        assert [m["rol"] for m in historial["mensajes"]] == ["user", "assistant"]
    assert _consultar(ca, a, conversacion_id=ids[-1]).status_code == 404
    assert not db.execute("SELECT 1 FROM tool_calls").fetchone()
    assert db.execute("SELECT count(*) AS n FROM conversaciones WHERE agente='gerencia' AND proyecto_id IS NULL"
                      ).fetchone()["n"] == 2
    assert db.execute("SELECT count(*) AS n FROM agent_runs r JOIN conversaciones c ON c.id=r.conversacion_id "
                      "WHERE c.agente='gerencia' AND r.estado='hecho' AND r.tokens_entrada>0").fetchone()["n"] == 2


def test_admin_modelo_y_limite(mundo, como, monkeypatch):
    for user in (mundo["ana"], mundo["cliente"]):
        c = como(user["email"])
        assert c.get(RUTA).status_code == 403 and _consultar(c, user).status_code == 403
    a = mundo["admin_a"]
    c = como(a["email"])
    monkeypatch.setattr(config, "AGENTES_PROVEEDOR", "openai")
    monkeypatch.setattr(config, "MODELO_GERENCIA", "")
    r = _consultar(c, a)
    assert r.status_code == 503 and "MODELO_GERENCIA" in r.text
    monkeypatch.setattr(config, "AGENTES_PROVEEDOR", "falso")
    monkeypatch.setattr(config, "GERENCIA_CONSULTAS_POR_HORA", 1)
    assert _consultar(c, a).status_code == 200
    assert _consultar(c, a).status_code == 429


def test_conversaciones_sin_proyecto_solo_gerencia(db, mundo):
    a, p = mundo["admin_a"], mundo["p1"]
    sql = "INSERT INTO conversaciones(empresa_id,usuario_id,proyecto_id,agente) VALUES (%s,%s,%s,%s)"
    db.execute(sql, (a["empresa_id"], a["id"], None, "gerencia"))
    for proyecto, nombre, error in [(None, "gerencia", UniqueViolation), (None, "obra", CheckViolation),
                                    (p["id"], "gerencia", CheckViolation)]:
        with pytest.raises(error), db.transaction():
            db.execute(sql, (a["empresa_id"], a["id"], proyecto, nombre))
