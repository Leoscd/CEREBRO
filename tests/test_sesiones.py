import pytest

from tests.conftest import csrf_de
from tests.test_conector_canal import CAPACIDADES, conectados, esperar, pc_falsa as pc_falsa


def sesiones(proyecto):
    return f"/proyecto/{proyecto['codigo']}/sesiones"


def lanzar(web, usuario, proyecto, dispositivo_id, **campos):
    return web.post(sesiones(proyecto), data={
        "csrf": csrf_de(usuario), "dispositivo_id": dispositivo_id, "disciplina": "revit",
        "pedido": "Prepará la lámina de plantas", **campos,
    })


def iniciar(web, usuario, proyecto, pc, ws, **campos):
    pc.hola(ws)
    esperar(lambda: any(d["capacidades"] for d in conectados(usuario) if d["id"] == pc.dispositivo["id"]))
    r = lanzar(web, usuario, proyecto, pc.dispositivo["id"], **campos)
    assert r.status_code == 303, r.text
    ruta = r.headers["location"]
    mensaje = ws.receive_json()
    sid = int(ruta.rsplit("/", 1)[1])
    assert mensaje["sesion_id"] == sid and mensaje["tipo"] == "sesion_iniciar"
    return ruta, sid, mensaje


def pedir(ws, sid, pedido_id=21, metodo="item/fileChange/requestApproval", **campos):
    ws.send_json({
        "v": 1, "tipo": "aprobacion_pedida", "sesion_id": sid, "pedido_id": pedido_id, "metodo": metodo,
        "thread_id": "hilo-1", "turn_id": "turno-1", "resumen": {"ruta": "planos/planta.pdf"}, **campos,
    })


def decidir(web, usuario, ruta, id_aprobacion, decision="accept"):
    return web.post(f"{ruta}/aprobaciones/{id_aprobacion}", json={"decision": decision},
                    headers={"X-CSRF": csrf_de(usuario)})


def estado(web, ruta):
    r = web.get(f"{ruta}/estado")
    assert r.status_code == 200
    return r.json()


def test_sesion_eventos_aprobacion_e_interrupcion(db, mundo, como, pc_falsa):
    ana, p = mundo["ana"], mundo["p1"]
    web, pc = como(ana["email"]), pc_falsa(ana)
    assert f"{sesiones(p)}/nueva" in web.get(f"/proyecto/{p['codigo']}").text
    assert web.get(f"{sesiones(p)}/nueva").status_code == 200
    with pc.ws() as ws:
        ruta, sid, mensaje = iniciar(web, ana, p, pc, ws)
        assert mensaje == {
            "v": 1, "tipo": "sesion_iniciar", "sesion_id": sid, "disciplina": "revit",
            "pedido": "Prepará la lámina de plantas",
            "proyecto": {"codigo": p["codigo"], "nombre": p["nombre"]}, "archivo": None,
        }
        ws.send_json({"v": 1, "tipo": "evento", "sesion_id": sid, "clase": "item.completed",
                      "datos": {"texto": "Planta preparada"}, "thread_id": "hilo-1"})
        pedir(ws, sid)
        tarjeta = esperar(lambda: estado(web, ruta)["aprobaciones"])[0]
        assert tarjeta["resumen"] == {"ruta": "planos/planta.pdf"}
        assert estado(web, ruta)["estado"] == "esperando_aprobacion"
        assert estado(web, ruta)["eventos"][0]["datos"]["texto"] == "Planta preparada"
        assert "sesion.js" in web.get(ruta).text
        assert web.get(f"{ruta}/estado?desde=1").json()["eventos"] == []
        assert db.execute("SELECT usuario_id,enlace FROM notificaciones").fetchone() == {
            "usuario_id": ana["id"], "enlace": ruta,
        }
        assert decidir(web, ana, ruta, tarjeta["id"]).status_code == 200
        assert ws.receive_json() == {
            "v": 1, "tipo": "aprobacion_respuesta", "sesion_id": sid, "pedido_id": 21, "decision": "accept",
        }
        assert decidir(web, ana, ruta, tarjeta["id"], "decline").status_code == 409
        resumen = {"herramienta": "create_text_note", "objetivo": "Copia de prueba", "argumentos": {"text": "Nota"}}
        pedir(ws, sid, "mcp-22", "mcpServer/elicitation/request", clase_mcp="mcp_tool_call", resumen=resumen)
        mcp = esperar(lambda: estado(web, ruta)["aprobaciones"])[0]
        assert mcp["resumen"] == resumen
        assert decidir(web, ana, ruta, mcp["id"], "decline").status_code == 200
        assert ws.receive_json() == {
            "v": 1, "tipo": "aprobacion_respuesta", "sesion_id": sid, "pedido_id": "mcp-22", "decision": "decline",
        }
        assert web.post(f"{ruta}/interrumpir", headers={"X-CSRF": csrf_de(ana)}).status_code == 200
        assert ws.receive_json() == {"v": 1, "tipo": "sesion_interrumpir", "sesion_id": sid}
        assert estado(web, ruta)["estado"] == "interrumpida"
    assert {r["accion"] for r in db.execute("SELECT accion FROM auditoria WHERE objeto='sesion'")} == {
        "sesion.lanzada", "sesion.aprobacion", "sesion.interrumpida",
    }


def test_dispositivo_ajeno_incompatible_o_desconectado(db, mundo, como, pc_falsa):
    ana, p = mundo["ana"], mundo["p1"]
    web, pc_ana, pc_beto = como(ana["email"]), pc_falsa(ana), pc_falsa(mundo["beto"])
    assert lanzar(web, ana, p, pc_ana.dispositivo["id"]).status_code == 409
    with pc_beto.ws() as ws_beto, pc_ana.ws() as ws_ana:
        pc_beto.hola(ws_beto)
        pc_ana.hola(ws_ana, {"revit": {"disponible": False}})
        esperar(lambda: conectados(ana) and conectados(ana)[0]["capacidades"])
        assert lanzar(web, ana, p, pc_beto.dispositivo["id"]).status_code in (404, 409)
        assert lanzar(web, ana, p, pc_ana.dispositivo["id"]).status_code == 409
    assert db.execute("SELECT count(*) AS n FROM sesiones_trabajo").fetchone()["n"] == 0


def test_evento_ajeno_y_aprobacion_desconocida(db, mundo, como, pc_falsa, caplog):
    ana, beto, p = (mundo[k] for k in ("ana", "beto", "p1"))
    web, pc, intruso = como(ana["email"]), pc_falsa(ana), pc_falsa(beto)
    with pc.ws() as ws, intruso.ws() as otro:
        ruta, sid, _ = iniciar(web, ana, p, pc, ws)
        otro.send_json({"v": 1, "tipo": "evento", "sesion_id": sid, "clase": "item", "datos": {"falso": 1}})
        intruso.hola(otro, CAPACIDADES | {"version_kit": "barrera"})
        esperar(lambda: conectados(beto) and conectados(beto)[0]["capacidades"].get("version_kit") == "barrera")
        assert "sesión ajena" in caplog.text
        assert estado(web, ruta)["eventos"] == []
        pedir(ws, sid, "solicitud-7", "metodoNoAprobable")
        assert ws.receive_json() == {
            "v": 1, "tipo": "aprobacion_respuesta", "sesion_id": sid, "pedido_id": "solicitud-7", "decision": "decline",
        }
        assert not estado(web, ruta)["aprobaciones"]
        assert db.execute(
            "SELECT estado,pedido_id FROM sesion_aprobaciones WHERE sesion_id=%s", (sid,)
        ).fetchone() == {"estado": "rechazada", "pedido_id": "solicitud-7"}


@pytest.mark.parametrize("otro", ["cliente", "admin_b", "admin_a"])
def test_panel_y_acciones_aislados(mundo, como, pc_falsa, otro):
    ana, p, ajeno = (mundo[k] for k in ("ana", "p1", otro))
    pc, dueño = pc_falsa(ana), como(ana["email"])
    with pc.ws() as ws:
        ruta, sid, _ = iniciar(dueño, ana, p, pc, ws)
        pedir(ws, sid)
        aprobacion = esperar(lambda: estado(dueño, ruta)["aprobaciones"])[0]["id"]
        web = como(ajeno["email"])
        assert web.get(ruta).status_code == 404
        assert web.get(f"{ruta}/estado").status_code == 404
        assert decidir(web, ajeno, ruta, aprobacion).status_code == 404
        assert web.post(f"{ruta}/interrumpir", headers={"X-CSRF": csrf_de(ajeno)}).status_code == 404
        assert dueño.post(f"{ruta}/interrumpir").status_code == 403
    assert not estado(dueño, ruta)["conectado"]
