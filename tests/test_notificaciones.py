import pytest
from psycopg.types.json import Jsonb

from app.services import partes
from app.services.tiempo import hoy_local
from tests.conftest import csrf_de
from tests.test_agente_obra import _guion
from tests.test_redes import crear_contenido, redes as redes
from tests.test_subida import directorio_almacen as directorio_almacen

RUTA = "/notificaciones"


def _contar(cliente):
    r = cliente.get(RUTA + "/sin-leer")
    assert r.status_code == 200
    return r.json()["cantidad"]


def _csrf(user):
    return {"csrf": csrf_de(user)}


def test_parte_confirmado_y_lecturas(db, mundo, como, app_client):
    admin, ana, actor, proyecto = (mundo[k] for k in ("admin_a", "ana", "beto", "p1"))
    db.execute("INSERT INTO proyecto_miembros(proyecto_id,usuario_id,rol) VALUES (%s,%s,'dt')",
               (proyecto["id"], actor["id"]))
    parte, _ = partes.crear_borrador(db, actor, proyecto, hoy_local())
    datos = partes.datos_iniciales() | {"condiciones": {"confirmado": True}, "jornada": {"tipo": "no_laborable"},
                                      "hys": {"epp_ok": True}}
    db.execute("UPDATE reportes_obra SET datos=%s WHERE id=%s", (Jsonb(datos), parte["id"]))
    db.commit()

    with pytest.raises(RuntimeError, match="revertir"), db.transaction():
        partes.confirmar(db, actor, proyecto, parte["id"])
        raise RuntimeError("revertir")
    assert not db.execute("SELECT 1 FROM notificaciones").fetchone()
    assert partes.obtener(db, proyecto, parte["id"])["estado"] == "borrador"
    quien_confirma = como(actor["email"])
    ruta_obra = f"/proyecto/{proyecto['codigo']}/obra"
    confirmar = f"{ruta_obra}/partes/{parte['id']}/confirmar"
    assert quien_confirma.post(confirmar, data=_csrf(actor)).status_code == 303
    assert quien_confirma.post(confirmar, data=_csrf(actor)).status_code == 409
    lector, administracion = como(ana["email"]), como(admin["email"])
    assert _contar(quien_confirma) == 0
    for cliente in (lector, administracion):
        assert _contar(cliente) == 1
        html = cliente.get(RUTA).text
        assert 'id="notificaciones-sin-leer">1</span>' in html
        assert f'href="{ruta_obra}/bitacora"' in html
        assert 'href="/notificaciones"' in cliente.get("/").text
        assert cliente.get(ruta_obra + "/bitacora").status_code == 200
    assert _contar(como(mundo["admin_b"]["email"])) == 0
    assert "Parte de obra confirmado" not in como(mundo["admin_b"]["email"]).get(RUTA).text
    assert _contar(como(mundo["cliente"]["email"])) == 0
    assert app_client().get(RUTA).headers["location"] == "/login"

    id_admin = db.execute("SELECT id FROM notificaciones WHERE usuario_id=%s", (admin["id"],)).fetchone()["id"]
    assert lector.post(f"{RUTA}/{id_admin}/leer", data=_csrf(ana)).status_code == 404
    assert _contar(administracion) == 1
    assert lector.post(RUTA + "/leer-todas").status_code == 403
    assert lector.post(RUTA + "/leer-todas", data=_csrf(ana)).status_code == 303
    assert _contar(lector) == 0 and _contar(administracion) == 1
    assert 'id="notificaciones-sin-leer">0</span>' in lector.get(RUTA).text
    assert administracion.post(f"{RUTA}/{id_admin}/leer", data=_csrf(admin)).status_code == 303
    assert _contar(administracion) == 0


def test_consulta_de_obra_avisa_al_solicitante(db, mundo, como, monkeypatch):
    p, u = mundo["p1"], mundo["admin_a"]
    cliente = como(u["email"])
    ruta = f"/proyecto/{p['codigo']}/obra"
    _guion(monkeypatch, "registrar_nota", {"fecha": hoy_local().isoformat(), "texto": "Revisar la viga."})
    r = cliente.post(ruta + "/agente", headers={"X-CSRF": csrf_de(u)}, json={"mensaje": "Anotá esto."})
    assert r.status_code == 200 and r.json()["estado"] == "esperando_aprobacion"
    assert _contar(cliente) == 1
    html = cliente.get(RUTA).text
    assert f'href="{ruta}#panel-agente"' in html
    assert _contar(como(mundo["ana"]["email"])) == 0
    assert db.execute("SELECT count(*) AS n FROM notificaciones").fetchone()["n"] == 1


def test_redes_lista_avisa_a_quien_puede_escribir(db, mundo, como, redes):
    actor, ana, lector, p = (mundo[k] for k in ("admin_a", "ana", "beto", "p1"))
    db.execute("INSERT INTO proyecto_miembros(proyecto_id,usuario_id,rol) VALUES (%s,%s,'lector')", (p["id"], lector["id"]))
    db.commit()
    ruta = crear_contenido(redes)
    assert redes[0].post(ruta + "/listo", data=_csrf(actor)).status_code == 303
    assert redes[0].post(ruta + "/publicado", data=_csrf(actor)).status_code == 303
    avisos = db.execute("SELECT usuario_id,tipo,enlace FROM notificaciones").fetchall()
    assert avisos == [{"usuario_id": ana["id"], "tipo": "redes_listo", "enlace": ruta}]
    assert _contar(como(lector["email"])) == 0


def test_enlace_paginacion_y_tope(db, mundo, como):
    from app.services import notificaciones

    a, b = mundo["admin_a"], mundo["admin_b"]
    eid = a["empresa_id"]
    for enlace in ("https://externo.test/", "//externo.test/", "/\\externo.test", "/\t/externo.test"):
        with pytest.raises(ValueError):
            notificaciones.notificar(db, eid, [a["id"]], "ensayo", "Aviso", enlace)
    for i in range(101):
        notificaciones.notificar(db, eid, [a["id"], a["id"], b["id"]], "ensayo", f"Aviso {i}", "/")
    db.commit()
    cliente = como(a["email"])
    assert _contar(cliente) == "99+"
    p1 = cliente.get(RUTA)
    assert len(p1.context["filas"]) == 20 and p1.context["filas"][0]["texto"] == "Aviso 100"
    assert 'id="notificaciones-sin-leer">99+</span>' in p1.text
    assert cliente.get(RUTA + "?pagina=2").context["filas"][0]["texto"] == "Aviso 80"
    assert _contar(como(b["email"])) == 0
