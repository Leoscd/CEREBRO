import asyncio
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest

from tests.conftest import csrf_de
from tests.test_subida import directorio_almacen as directorio_almacen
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


def verificar_actividad(html):
    assert 'sesion.js' in html
    assert html.count('id="sesion-eventos"') == 1
    assert '<details id="sesion-tecnico">' in html
    assert '<summary>Ver detalle técnico</summary>' in html
    assert '<ol id="sesion-detalle"></ol>' in html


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
        verificar_actividad(web.get(ruta).text)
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


def test_consumo_solo_del_dispositivo_y_nunca_retrocede(db, mundo, como, pc_falsa):
    ana, p = mundo["ana"], mundo["p1"]
    web, pc = como(ana["email"]), pc_falsa(ana)
    misma_empresa, otra_empresa = pc_falsa(ana), pc_falsa(mundo["admin_b"])

    def tokens(sid):
        fila = db.execute(
            "SELECT tokens_entrada,tokens_salida FROM sesiones_trabajo WHERE id=%s", (sid,),
        ).fetchone()
        return fila["tokens_entrada"], fila["tokens_salida"]

    with pc.ws() as ws, misma_empresa.ws() as otro, otra_empresa.ws() as ajeno:
        ruta, sid, _ = iniciar(web, ana, p, pc, ws)
        consumo = {"v": 1, "tipo": "consumo", "sesion_id": sid, "tokens_entrada": 12, "tokens_salida": 8}
        ws.send_json(consumo)
        esperar(lambda: tokens(sid) == (12, 8))
        ws.send_json(consumo | {"tokens_entrada": 11, "tokens_salida": 9})
        esperar(lambda: tokens(sid) == (12, 9))
        for equipo, socket, usuario in ((misma_empresa, otro, ana), (otra_empresa, ajeno, mundo["admin_b"])):
            socket.send_json(consumo | {"tokens_entrada": 999, "tokens_salida": 999})
            equipo.hola(socket, CAPACIDADES | {"version_kit": "barrera"})
            esperar(lambda: any(d["id"] == equipo.dispositivo["id"] and d["capacidades"].get("version_kit") == "barrera"
                                for d in conectados(usuario)))
        assert tokens(sid) == (12, 9)
        ws.send_json(consumo | {"tipo": "sesion_fin", "estado": "fallida", "tokens_entrada": 1, "tokens_salida": 1})
        esperar(lambda: estado(web, ruta)["estado"] == "fallida")
        assert tokens(sid) == (12, 9)


def test_hola_reconcilia_solo_las_sesiones_perdidas_de_esa_pc(db, mundo, como, pc_falsa):
    ana, p = mundo["ana"], mundo["p1"]
    web, pc, otro = como(ana["email"]), pc_falsa(ana), pc_falsa(ana)

    with otro.ws() as ws_otro:
        ruta_otro, _, _ = iniciar(web, ana, p, otro, ws_otro)
        with pc.ws() as ws:
            ruta, sid, _ = iniciar(web, ana, p, pc, ws)
            ws.send_json({"v": 1, "tipo": "consumo", "sesion_id": sid, "tokens_entrada": 120, "tokens_salida": 35})
            pedir(ws, sid)
            tarjeta = esperar(lambda: estado(web, ruta)["aprobaciones"])[0]
        with pc.ws() as reconexion:
            pc.hola(reconexion, CAPACIDADES | {"version_kit": "viejo"})
            esperar(lambda: any(d["id"] == pc.dispositivo["id"] and d["capacidades"].get("version_kit") == "viejo"
                                for d in conectados(ana)))
            assert estado(web, ruta)["estado"] == "esperando_aprobacion"
            reconexion.send_json({"v": 1, "tipo": "hola", "capacidades": CAPACIDADES | {"version_kit": "activa"},
                                  "sesiones_activas": [sid]})
            esperar(lambda: any(d["id"] == pc.dispositivo["id"] and d["capacidades"].get("version_kit") == "activa"
                                for d in conectados(ana)))
            assert estado(web, ruta)["estado"] == "esperando_aprobacion"
            reconexion.send_json({"v": 1, "tipo": "hola", "capacidades": CAPACIDADES, "sesiones_activas": []})
            esperar(lambda: estado(web, ruta)["estado"] == "fallida")
            assert estado(web, ruta)["error"] == "La PC se reinició o perdió la sesión durante el trabajo."
            pagina = web.get(ruta)
            assert pagina.status_code == 200
            assert "La PC se reinició o perdió la sesión durante el trabajo." in pagina.text
            assert "Tokens registrados · Entrada 120 · Salida 35" in pagina.text
            assert estado(web, ruta_otro)["estado"] == "en_curso"
        fila = db.execute("SELECT estado,decidida_en FROM sesion_aprobaciones WHERE id=%s", (tarjeta["id"],)).fetchone()
        assert fila["estado"] == "rechazada" and fila["decidida_en"]
        assert db.execute(
            "SELECT count(*) AS n FROM auditoria WHERE accion='sesion.perdida' AND empresa_id=%s",
            (ana["empresa_id"],),
        ).fetchone()["n"] == 1


def test_lanzamiento_no_se_reenvia_a_la_conexion_de_reemplazo(db, mundo, como, pc_falsa, monkeypatch):
    from app import conector_hub

    ana, p = mundo["ana"], mundo["p1"]
    web, pc = como(ana["email"]), pc_falsa(ana)
    por_enviar, continuar = Event(), Event()
    enviar = conector_hub.enviar

    async def demorar(*args):
        por_enviar.set()
        if not await asyncio.to_thread(continuar.wait, 12):
            raise RuntimeError("La prueba no liberó el lanzamiento.")
        return await enviar(*args)

    monkeypatch.setattr(conector_hub, "enviar", demorar)
    with pc.ws() as anterior, ThreadPoolExecutor(max_workers=1) as ejecutor:
        pc.hola(anterior)
        esperar(lambda: any(d["capacidades"] for d in conectados(ana)))
        lanzamiento = ejecutor.submit(lanzar, web, ana, p, pc.dispositivo["id"])
        try:
            assert por_enviar.wait(timeout=5)
            with pc.ws() as nueva:
                nueva.send_json({"v": 1, "tipo": "hola", "capacidades": CAPACIDADES, "sesiones_activas": []})
                esperar(lambda: (fila := db.execute("SELECT estado FROM sesiones_trabajo").fetchone())
                        and fila["estado"] == "fallida")
                db.commit()
                continuar.set()
                respuesta = lanzamiento.result(timeout=10)
                assert respuesta.status_code == 409, respuesta.text
                esperar(lambda: any(d["capacidades"] for d in conectados(ana)))
                monkeypatch.setattr(conector_hub, "enviar", enviar)
                _, sid, _ = iniciar(web, ana, p, pc, nueva)
                assert db.execute("SELECT estado FROM sesiones_trabajo WHERE id<%s", (sid,)).fetchone() == {
                    "estado": "fallida",
                }
        finally:
            continuar.set()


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


@pytest.mark.usefixtures("directorio_almacen")
def test_sesion_embebida_y_version_al_finalizar(db, mundo, como, pc_falsa):
    from tests.test_cierre_sesion import cargar, terminar
    from tests.test_subida import archivos_del_proyecto, primera_carpeta, subir

    ana, p = mundo["ana"], mundo["p1"]
    web, pc = como(ana["email"]), pc_falsa(ana)
    assert subir(web, ana, p, primera_carpeta(db, p), "planta.pdf").status_code == 303
    aid = archivos_del_proyecto(db, p)[0]["id"]
    ficha = f"/archivos/{aid}"
    with pc.ws() as ws:
        ruta, sid, mensaje = iniciar(web, ana, p, pc, ws, archivo_id=str(aid))
        assert mensaje["archivo"]["id"] == aid
        html = web.get(ficha).text
        assert f'data-ruta="{ruta}"' in html
        verificar_actividad(html)
        assert ruta not in como("admin@a.test").get(ficha).text
        assert estado(web, ruta)["version_archivo"] == 1
        assert cargar(pc, sid, archivo_id=aid).status_code == 200
        terminar(ws, sid)
        esperar(lambda: estado(web, ruta)["estado"] == "terminada")
        assert estado(web, ruta)["version_archivo"] == 2
        html = web.get(ficha).text
        assert "v2 · actual" in html and ruta not in html
