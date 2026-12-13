from decimal import Decimal
from io import BytesIO

import pytest
from fastapi import HTTPException
from openpyxl import Workbook

from app.agentes import presupuestos as agente
from app.agentes.modelo_falso import ModeloFalso
from app.services import computo_sesion, presupuestos
from tests.test_agente_presupuestos import _respuesta, _salidas, _sesion, _texto
from tests.test_cierre_sesion import INFORME, terminar
from tests.test_conector_canal import CAPACIDADES, conectados, esperar, pc_falsa as pc_falsa
from tests.test_dispositivos import cabeceras
from tests.test_presupuestos import presupuesto_muestra as presupuesto_muestra
from tests.test_sesiones import estado, lanzar
from tests.test_subida import directorio_almacen as directorio_almacen


COLUMNAS = ("Rubro", "Ítem", "Unidad", "Neto", "Desperdicio", "Con desperdicio")


def planilla(*, hoja="Resumen", columnas=COLUMNAS, avisos=("Revisar la escala.",)):
    libro = Workbook()
    resumen = libro.active
    resumen.title = hoja
    resumen.append(["Cómputo de prueba"])
    resumen.append(["Método de cómputo"])
    resumen.append([])
    resumen.append(columnas)
    resumen.append(["Excavación", "Zanjas", "m³", 4, 0.125, 4.5])
    resumen.append(["Acero", "Barras del 8", "barras", 5, 0.1, 6])
    resumen.append([])
    resumen.append(["Total excavación", "", "m³", 4])
    resumen.append([])
    if avisos:
        resumen.append(["Avisos"])
        for aviso in avisos:
            resumen.append([aviso])
    libro.create_sheet("Detalle").append(["Esta hoja no forma parte del cómputo de ítems."])
    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()


@pytest.fixture
def salida_sesion(como, pc_falsa, directorio_almacen):
    def subir(usuario, proyecto, nombre, contenido, *, disciplina="autocad", finalizada=True):
        web, pc = como(usuario["email"]), pc_falsa(usuario)
        with pc.ws() as ws:
            pc.hola(ws, CAPACIDADES | {"autocad": {"disponible": True}})
            esperar(lambda: any(d["capacidades"] for d in conectados(usuario) if d["id"] == pc.dispositivo["id"]))
            inicio = lanzar(web, usuario, proyecto, pc.dispositivo["id"], disciplina=disciplina)
            assert inicio.status_code == 303, inicio.text
            ruta = inicio.headers["location"]
            sid = ws.receive_json()["sesion_id"]
            subida = pc.pc.post(f"/conector/sesiones/{sid}/archivos", data={"ruta": f"salidas/{nombre}"},
                                files={"archivo": (nombre, contenido)}, headers=cabeceras(pc.token))
            assert subida.status_code == 200, subida.text
            if finalizada:
                terminar(ws, sid, INFORME | {
                    "archivos_salida": [{"ruta": f"salidas/{nombre}", "descripcion": "Cómputo", "tipo": nombre.split(".")[-1]}],
                    "lecciones_propuestas": [],
                })
                esperar(lambda: estado(web, ruta)["estado"] == "terminada")
            return sid, subida.json()

    return subir


def proponer(p, sesion_id, filas):
    return _respuesta("agregar_items", {
        "presupuesto_id": p["id"], "origen_sesion_id": sesion_id,
        "items": [dict(rubro=rubro, descripcion=item, unidad=unidad, cantidad=cantidad, apu_id=None,
                       precio_unitario_centavos=100) for rubro, item, unidad, cantidad in filas],
    }, "items-t062")


def aprobar(cliente, datos, headers):
    llamada, = datos["aprobaciones"]
    assert llamada["herramienta"] == "agregar_items"
    return cliente.post(f"/agentes/runs/{datos['run_id']}/tool-calls/{llamada['id']}/aprobar", headers=headers, json={})


def test_autocad_del_archivo_al_presupuesto_con_aprobacion(db, mundo, como, presupuesto_muestra, monkeypatch, salida_sesion):
    p = presupuesto_muestra
    sid, archivo = salida_sesion(mundo["admin_a"], mundo["p1"], "prueba_computo.xlsx", planilla())

    class Guion(ModeloFalso):
        async def get_response(self, system_instructions, input, *args, **kwargs):
            salidas = _salidas(input)
            if not salidas:
                return _respuesta("computo_de_sesion", {"sesion_id": sid}, "leer-t062")
            if len(salidas) == 1:
                assert salidas[0]["archivo"] == archivo | {"nombre": "prueba_computo.xlsx"}
                filas = salidas[0]["filas"]
                assert [fila["origen"] for fila in filas] == ["autocad", "autocad"]
                assert [fila["cantidad"] for fila in filas] == ["4.5", "6"]
                return proponer(p, sid, ((f["rubro"], f["item"], f["unidad"], f["cantidad"]) for f in filas))
            assert len(salidas[-1]["items_agregados"]) == 2
            return _texto("Ítems incorporados.")

    monkeypatch.setattr(agente, "crear_modelo_falso", Guion)
    web, ruta, headers = _sesion(como, mundo, p, monkeypatch)
    respuesta = web.post(ruta, headers=headers, json={"mensaje": "Importá el cómputo de AutoCAD."})
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["estado"] == "esperando_aprobacion"
    llamada, = respuesta.json()["aprobaciones"]
    assert "avisos" not in llamada["argumentos"]
    assert llamada["detalle"] == {"avisos": ["Revisar la escala."]}
    assert web.get(ruta).json()["aprobaciones"][0]["detalle"] == llamada["detalle"]
    consulta = """SELECT descripcion, cantidad, origen_cantidad, origen_sesion_id
                    FROM items_presupuesto WHERE presupuesto_id=%s AND descripcion IN ('Zanjas','Barras del 8')
                    ORDER BY id"""
    assert db.execute(consulta, (p["id"],)).fetchall() == []
    resultado = aprobar(web, respuesta.json(), headers)
    assert resultado.status_code == 200, resultado.text
    assert db.execute(consulta, (p["id"],)).fetchall() == [
        {"descripcion": "Zanjas", "cantidad": Decimal("4.5"), "origen_cantidad": "autocad", "origen_sesion_id": sid},
        {"descripcion": "Barras del 8", "cantidad": Decimal("6"), "origen_cantidad": "autocad", "origen_sesion_id": sid},
    ]


@pytest.mark.parametrize(("caso", "codigo", "mensaje"), [
    ("cantidad", 422, "no coincide"), ("duplicado", 422, "no coincide"),
    ("proyecto", 404, "no encontrada"), ("empresa", 404, "no encontrada"), ("pendiente", 409, "terminada"),
])
def test_rechaza_antes_de_la_aprobacion(db, mundo, como, presupuesto_muestra, monkeypatch, salida_sesion, caso, codigo, mensaje):
    p = presupuesto_muestra
    proyecto = mundo[{"proyecto": "p2", "empresa": "pb"}.get(caso, "p1")]
    usuario = mundo["admin_b" if caso == "empresa" else "admin_a"]
    sid, _ = salida_sesion(usuario, proyecto, "prueba_computo.xlsx", planilla(),
                          finalizada=caso != "pendiente")

    class Guion(ModeloFalso):
        async def get_response(self, *_args, **_kwargs):
            fila = ("Excavación", "Zanjas", "m³", "4" if caso == "cantidad" else "4.5")
            return proponer(p, sid, [fila] * (2 if caso == "duplicado" else 1))

    monkeypatch.setattr(agente, "crear_modelo_falso", Guion)
    web, ruta, headers = _sesion(como, mundo, p, monkeypatch)
    respuesta = web.post(ruta, headers=headers, json={"mensaje": "Importá el cómputo."})
    assert respuesta.status_code == codigo, respuesta.text
    assert mensaje in respuesta.json()["detail"]
    assert "Revisar la escala." not in respuesta.text
    assert not db.execute("SELECT 1 FROM tool_calls").fetchone()


@pytest.mark.parametrize("avisos", [(), ("x" * 310, "", *(f"Aviso {n}" for n in range(24)))])
def test_lee_avisos_despues_de_los_totales(db, mundo, salida_sesion, avisos):
    usuario, proyecto = mundo["admin_a"], mundo["p1"]
    sid, _ = salida_sesion(usuario, proyecto, "prueba_computo.xlsx", planilla(avisos=avisos))

    resultado = computo_sesion.leer(db, usuario, proyecto, sid)

    assert [fila["cantidad"] for fila in resultado["filas"]] == [Decimal("4.5"), Decimal("6")]
    assert resultado["avisos"] == [aviso[:300] for aviso in avisos if aviso][:20]


def test_propuesta_manual_sin_detalle(mundo, como, presupuesto_muestra, monkeypatch):
    p = presupuesto_muestra

    class Guion(ModeloFalso):
        async def get_response(self, *_args, **_kwargs):
            return proponer(p, None, [("Excavación", "Zanjas", "m³", "4.5")])

    monkeypatch.setattr(agente, "crear_modelo_falso", Guion)
    web, ruta, headers = _sesion(como, mundo, p, monkeypatch)
    respuesta = web.post(ruta, headers=headers, json={"mensaje": "Agregá un ítem manual."})

    assert respuesta.status_code == 200, respuesta.text
    assert "detalle" not in respuesta.json()["aprobaciones"][0]


def test_revit_con_decimal_exacta_y_origen(db, mundo, como, presupuesto_muestra, monkeypatch, salida_sesion):
    p = presupuesto_muestra
    pieza = ("Muros", "Tabique", "m²", "12.3456")
    contenido = '{"elementos":[{"rubro":"Muros","item":"Tabique","unidad":"m²","cantidad":12.3456}]}'.encode()
    sid, _ = salida_sesion(mundo["admin_a"], mundo["p1"], "computo.json", contenido, disciplina="revit")

    class Guion(ModeloFalso):
        async def get_response(self, system_instructions, input, *args, **kwargs):
            return _texto("Ítem incorporado.") if _salidas(input) else proponer(p, sid, [pieza])

    monkeypatch.setattr(agente, "crear_modelo_falso", Guion)
    web, ruta, headers = _sesion(como, mundo, p, monkeypatch)
    respuesta = web.post(ruta, headers=headers, json={"mensaje": "Importá el cómputo de Revit."})
    assert respuesta.status_code == 200, respuesta.text
    resultado = aprobar(web, respuesta.json(), headers)
    assert resultado.status_code == 200, resultado.text
    item = db.execute("SELECT * FROM items_presupuesto WHERE presupuesto_id=%s AND descripcion='Tabique'",
                      (p["id"],)).fetchone()
    assert (item["cantidad"], item["origen_cantidad"], item["origen_sesion_id"]) == (Decimal("12.3456"), "revit", sid)
    nuevo = presupuestos.nueva_version(db, mundo["admin_a"], p)
    copia = db.execute("SELECT * FROM items_presupuesto WHERE presupuesto_id=%s AND descripcion='Tabique'",
                       (nuevo,)).fetchone()
    assert copia["origen_sesion_id"] == sid
    presupuestos.guardar_item(db, mundo["admin_a"], p, item | {"precio_unitario_centavos": 120}, item_id=item["id"])
    assert db.execute("SELECT origen_sesion_id FROM items_presupuesto WHERE id=%s", (item["id"],)).fetchone() == {
        "origen_sesion_id": sid,
    }
    presupuestos.guardar_item(db, mundo["admin_a"], p, item | {"cantidad": Decimal("12.5")}, item_id=item["id"])
    assert db.execute("SELECT origen_sesion_id FROM items_presupuesto WHERE id=%s", (item["id"],)).fetchone() == {
        "origen_sesion_id": None,
    }


@pytest.mark.parametrize(("nombre", "contenido", "mensaje"), [
    ("computo.json", b'{"elementos":[{"rubro":"a","item":"b","unidad":"m","cantidad":"3"}]}', "JSON"),
    ("computo.json", b'{"elementos":[{"rubro":"a","item":"b","unidad":"m","cantidad":NaN}]}', "JSON"),
    ("prueba_computo.xlsx", planilla(hoja="Otro"), "Resumen"),
    ("prueba_computo.xlsx", planilla(columnas=COLUMNAS[:-1]), "columnas"),
    ("otro.xlsx", planilla(), "cómputo"),
], ids=["json-cantidad-texto", "json-no-finito", "hoja", "columnas", "sin-salida"])
def test_archivo_ausente_o_invalido(db, mundo, salida_sesion, nombre, contenido, mensaje):
    from app.services import computo_sesion

    u, p = mundo["admin_a"], mundo["p1"]
    sid, _ = salida_sesion(u, p, nombre, contenido)
    with pytest.raises(HTTPException, match=mensaje):
        computo_sesion.leer(db, u, p, sid)


def test_aislamiento(db, mundo, salida_sesion):
    from app.services import computo_sesion

    p = mundo["p1"]
    ajena, _ = salida_sesion(mundo["admin_b"], mundo["pb"], "prueba_computo.xlsx", planilla())
    restringida, _ = salida_sesion(mundo["beto"], mundo["p2"], "prueba_computo.xlsx", planilla())
    del_equipo, _ = salida_sesion(mundo["ana"], p, "prueba_computo.xlsx", planilla())
    for usuario, proyecto, sid in (
        (mundo["admin_a"], p, ajena),
        (mundo["ana"], mundo["p2"], restringida),
        (mundo["admin_a"], p, del_equipo),
    ):
        with pytest.raises(HTTPException, match="Sesión no encontrada") as error:
            computo_sesion.leer(db, usuario, proyecto, sid)
        assert error.value.status_code == 404
