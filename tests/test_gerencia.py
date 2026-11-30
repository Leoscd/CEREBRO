from datetime import datetime, timedelta

from app.services import auditoria, certificados, cronograma, gastos, precios, presupuestos
from app.services.tiempo import TZ, hoy_local
from tests.test_apus import material


def _tarea(db, proyecto, actor, nombre, real_pb):
    ayer = hoy_local() - timedelta(days=1)
    tid = cronograma.crear_tarea(db, proyecto, {"codigo": nombre, "nombre": nombre, "rubro": "",
                                               "inicio": ayer, "fin": ayer, "critica": False,
                                               "item_presupuesto_id": None})
    cronograma.registrar_avance(db, actor, proyecto, tid, ayer, real_pb)


def _presupuesto(db, proyecto, actor, unitario):
    empresa = actor["empresa_id"]
    p = db.execute("""INSERT INTO presupuestos(empresa_id,proyecto_id,nombre,fecha_precios,creado_por)
                      VALUES (%s,%s,'Presupuesto de obra',%s,%s) RETURNING *""",
                   (empresa, proyecto["id"], hoy_local(), actor["id"])).fetchone()
    rid = presupuestos.agregar_rubro(db, actor, p, "Estructura")
    iid = presupuestos.guardar_item(db, actor, p, {"rubro_id": rid, "descripcion": "Losa", "unidad": "m2",
                                                 "cantidad": 1, "apu_id": None, "precio_unitario_centavos": unitario,
                                                 "origen_cantidad": "manual"})
    presupuestos.emitir(db, actor, p, presupuestos.calcular(db, empresa, p["id"]))
    p["estado"] = "emitido"
    return p, iid


def _cotizar(db, actor, nombre, valores):
    mid = material(db, actor["empresa_id"], nombre)
    ahora = datetime.now(TZ)
    for dias, centavos in valores:
        assert precios.cargar(db, actor, mid, centavos, ahora - timedelta(days=dias))


def _corridas(db, proyecto, actor, agente, recientes):
    empresa = actor["empresa_id"]
    cid = db.execute("""INSERT INTO conversaciones(empresa_id,proyecto_id,usuario_id,agente)
                        VALUES (%s,%s,%s,%s) RETURNING id""",
                     (empresa, proyecto["id"], actor["id"], agente)).fetchone()["id"]
    for dias, entrada, salida in recientes:
        db.execute("""INSERT INTO agent_runs(empresa_id,conversacion_id,modelo,estado,tokens_entrada,tokens_salida,creado_en)
                      VALUES (%s,%s,'falso','hecho',%s,%s,now()-make_interval(days=>%s))""",
                   (empresa, cid, entrada, salida, dias))


def test_totales_y_aislamiento(db, mundo, como):
    a, b = mundo["admin_a"], mundo["admin_b"]
    ana, p, otro, pb = mundo["ana"], mundo["p1"], mundo["p2"], mundo["pb"]
    hoy = hoy_local()
    _tarea(db, p, a, "Hormigonar", 2000)
    _tarea(db, p, a, "Terminado", 10000)
    _tarea(db, otro, a, "Colocar aberturas", 4000)
    _tarea(db, pb, b, "Atraso privado", 0)
    presupuesto, item = _presupuesto(db, p, a, 10_000_000)
    for importe in (1_000_000, 1_500_000):
        gastos.registrar(db, a, p, hoy, "Compra de insumos", importe)
    # Dos certificados emitidos, 15 % y 40 % acumulado. Se certificó el 40 % total.
    for avance in (1500, 4000):
        cid = certificados.crear(db, a, presupuesto, hoy.replace(day=1), {item: avance})
        certificados.emitir(db, a, presupuesto, cid)
    certificados.crear(db, a, presupuesto, hoy.replace(day=1), {item: 6000})
    presupuestos.nueva_version(db, a, presupuesto)
    _presupuesto(db, pb, b, 90_000_000)
    gastos.registrar(db, b, pb, hoy, "Compra privada", 33_000_000)
    _cotizar(db, a, "Cemento A", [(45, 1000), (10, 1040), (1, 1100), (-3, 2500)])
    _cotizar(db, a, "Umbral justo", [(45, 1000), (1, 1050)])
    _cotizar(db, b, "Material privado", [(45, 1000), (1, 5000)])
    _corridas(db, p, a, "documentador", [(0, 100, 40), (2, 50, 15), (31, 9000, 8000)])
    _corridas(db, p, ana, "obra", [(1, 30, 12)])
    _corridas(db, pb, b, "documentador", [(1, 9999, 8888)])
    for _ in range(10):
        auditoria.registrar(db, ana, "prueba.visible")
        auditoria.registrar(db, b, "prueba.privada")
    db.commit()

    r = como(a["email"]).get("/gerencia")
    assert r.status_code == 200
    cuadros = r.context
    atrasos = cuadros["atrasos"]
    assert [(f["id"], f["cantidad"], f["tarea"], f["atraso_pb"]) for f in atrasos] == [
        (p["id"], 1, "Hormigonar", 8000), (otro["id"], 1, "Colocar aberturas", 6000),
    ]
    montos = cuadros["montos"]
    assert [(f["id"], f["presupuestado_centavos"], f["gastado_centavos"], f["certificado_centavos"], f["gastado_pb"])
            for f in montos] == [(p["id"], 10_000_000, 2_500_000, 4_000_000, 2500)]
    assert [(f["nombre"], f["anterior_centavos"], f["actual_centavos"], f["variacion_pb"])
            for f in cuadros["subas"]] == [("Cemento A", 1000, 1100, 1000)]
    assert [(f["agente"], f["corridas"], f["tokens_entrada"], f["tokens_salida"])
            for f in cuadros["uso"]["agentes"]] == [("documentador", 2, 150, 55), ("obra", 1, 30, 12)]
    assert [(f["nombre"], f["corridas"], f["tokens_entrada"], f["tokens_salida"]) for f in cuadros["uso"]["usuarios"]
            ] == [("Admin A", 2, 150, 55), ("ana", 1, 30, 12)]
    actividad = cuadros["actividad"]
    assert {f["nombre"] for f in actividad["usuarios"]} == {"Admin A", "ana"}
    assert next(f["cantidad"] for f in actividad["usuarios"] if f["nombre"] == "ana") == 10
    assert actividad["frecuentes"][0] == {"accion": "prueba.visible", "cantidad": 10}
    assert len(actividad["frecuentes"]) == 5
    assert all(s in r.text for s in ("$ 100.000,00", "$ 25.000,00", "$ 40.000,00", "25,00 %", "+10,00 %"))
    assert all(s not in r.text for s in ("Proyecto de B", "Material privado", "Admin B", "prueba.privada"))


def test_acceso_y_cuadros_vacios(mundo, como, app_client):
    sin_sesion = app_client().get("/gerencia")
    assert sin_sesion.status_code == 303 and sin_sesion.headers["location"] == "/login"
    for u in (mundo["ana"], mundo["cliente"]):
        cliente = como(u["email"])
        assert cliente.get("/gerencia").status_code == 403
        assert 'href="/gerencia"' not in cliente.get("/").text
    r = como(mundo["admin_a"]["email"]).get("/gerencia")
    assert r.status_code == 200 and 'href="/gerencia"' in r.text
    for mensaje in ("No hay obras con tareas atrasadas", "No hay presupuestos emitidos", "No hubo aumentos",
                    "No hay corridas de IA"):
        assert mensaje in r.text
