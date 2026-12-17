import asyncio
import json
from hashlib import sha256

import pytest

from tests.conftest import csrf_de
from tests.test_cierre_sesion import INFORME, terminar
from tests.test_conector_canal import conectados, esperar, pc_falsa as pc_falsa
from tests.test_dispositivos import cabeceras
from tests.test_subida import archivos_del_proyecto, primera_carpeta, subir
from tests.test_subida import directorio_almacen as directorio_almacen


@pytest.mark.parametrize("archivo,rotulo", [
    ("A-2 - Planta.pdf", ("A-2", "Planta")),
    ("Sheet - S106 - Fifth Level.pdf", ("S106", "Fifth Level")),
    ("Sheet-Fifth Level.pdf", ("—", "Fifth Level")),
])
def test_rotulo_pdf_exportado_conserva_los_numeros_disponibles(archivo, rotulo):
    from app.services.sesiones import _rotulo_pdf_exportado

    assert _rotulo_pdf_exportado(archivo) == rotulo


def test_exportacion_asocia_ifc_y_laminas_a_la_version_descargada(db, mundo, como, pc_falsa, directorio_almacen):
    usuario, proyecto = mundo["ana"], mundo["p1"]
    web, pc = como(usuario["email"]), pc_falsa(usuario)
    ajena = pc_falsa(mundo["beto"])
    origen = b"RVT de prueba"
    assert subir(web, usuario, proyecto, primera_carpeta(db, proyecto), "Modelo.rvt", origen).status_code == 303
    modelo, = archivos_del_proyecto(db, proyecto)
    ruta = f"/archivos/{modelo['id']}"
    assert "Generar la vista del modelo" in web.get(ruta).text

    with pc.ws() as ws:
        pc.hola(ws)
        esperar(lambda: conectados(usuario) and conectados(usuario)[0]["capacidades"])
        r = web.post(ruta + "/exportar-vista", data={"csrf": csrf_de(usuario), "dispositivo_id": pc.dispositivo["id"]})
        assert r.status_code == 303, r.text
        sid = ws.receive_json()["sesion_id"]
        fuente = f"/conector/sesiones/{sid}/modelo.rvt"
        respuesta = pc.pc.get(fuente, headers=cabeceras(pc.token))
        assert respuesta.content == origen
        assert respuesta.headers["x-contenido-sha256"] == sha256(origen).hexdigest()
        assert ajena.pc.get(fuente, headers=cabeceras(ajena.token)).status_code == 404

        ifc = b"ISO-10303-21; HEADER;"
        salidas = []
        for nombre, contenido in (("Modelo.ifc", ifc), ("A-10 - Corte.pdf", b"%PDF-1.7\n%%EOF"),
                                  ("A-2 - Planta.pdf", b"%PDF-1.7\n%%EOF")):
            salida = f"exportacion/{nombre.rsplit('.', 1)[-1]}/{nombre}"
            salidas.append({"ruta": salida, "tipo": nombre.rsplit(".", 1)[-1], "descripcion": nombre})
            subida = pc.pc.post(f"/conector/sesiones/{sid}/archivos", data={"ruta": salida},
                               files={"archivo": (nombre, contenido)}, headers=cabeceras(pc.token))
            assert subida.status_code == 200
        terminar(ws, sid, INFORME | {"archivos_salida": salidas})
        esperar(lambda: web.get(ruta + "/vista.ifc").status_code == 200)
        assert web.get(ruta + "/vista.ifc").content == ifc
        assert "Generar la vista del modelo" not in web.get(ruta).text
        assert [l["numero"] for l in web.get(ruta + "/laminas").json()["laminas"]] == ["A-2", "A-10"]
        assert pc.pc.get(fuente, headers=cabeceras(pc.token)).status_code == 404

    assert web.post(ruta + "/versiones", data={"csrf": csrf_de(usuario)},
                    files={"archivo": ("Modelo.rvt", "Versión nueva".encode())}).status_code == 303
    assert "Generar la vista del modelo" in web.get(ruta).text
    assert web.get(ruta + "/vista.ifc").status_code == 404
    assert web.get(ruta + "/laminas").json() == {"laminas": []}


def test_exportacion_solo_ifc_pdf_y_destino_de_sesion(tmp_path):
    from conector.conector_gsp.seguridad import Politica

    salida = tmp_path / "exportacion"
    (salida / "ifc").mkdir(parents=True)
    (salida / "pdf").mkdir()
    politica = Politica(tmp_path, "revit", exportacion=salida)
    for formato in ("IFC", "PDF"):
        args = {"format": formato, "exportPath": str(salida / formato.lower())}
        assert politica.mcp("revit-mcp", "batch_export", args)
        assert politica.mcp("revit-mcp", "batch_export", args | {"exportPath": str(tmp_path)}) is None
        assert politica.mcp("revit-mcp", "batch_export", args | {"format": "DWG"}) is None
    assert politica.mcp("revit-mcp", "get_project_info", {})
    for herramienta in ("create_sheet", "purge_unused", "send_code_to_revit"):
        assert politica.mcp("revit-mcp", herramienta, {}) is None
    assert Politica(tmp_path, "revit").mcp("revit-mcp", "batch_export", {}) is None


def test_documento_activo_se_coteja_por_ruta_completa(tmp_path):
    from conector.conector_gsp.sesion import _copia_revit_activa

    copia = tmp_path / "modelo-origen.rvt"
    copia.touch()
    otra = tmp_path / "otra-carpeta" / copia.name
    otra.parent.mkdir()
    otra.touch()

    async def verificar(activa):
        async def pedir(metodo, datos):
            assert metodo == "mcpServer/tool/call" and datos["tool"] == "get_project_info"
            resultado = {"Success": True, "Response": {"filePath": str(activa)}}
            return {"content": [{"type": "text", "text": json.dumps(resultado)}]}

        return await _copia_revit_activa(pedir, "hilo", copia)

    assert asyncio.run(verificar(copia))
    assert not asyncio.run(verificar(otra))


def test_exportacion_reune_las_salidas_y_detecta_una_copia_modificada(tmp_path):
    from conector.conector_gsp.codex_app_server import ErrorRPC
    from conector.conector_gsp.sesion import _salidas_rvt

    copia = tmp_path / "modelo-origen.rvt"
    copia.write_bytes(b"copia")
    esperado = sha256(b"copia").hexdigest()
    salida = tmp_path / "exportacion"
    (salida / "ifc").mkdir(parents=True)
    (salida / "pdf").mkdir()
    (salida / "ifc/Modelo.ifc").write_bytes(b"IFC")
    (salida / "pdf/Plano.pdf").write_bytes(b"PDF")
    (salida / "pdf/otro.rvt").touch()
    assert [archivo["ruta"] for archivo in _salidas_rvt(tmp_path, salida, copia, esperado)] == [
        "exportacion/ifc/Modelo.ifc", "exportacion/pdf/Plano.pdf",
    ]
    copia.write_bytes(b"copia editada")
    with pytest.raises(ErrorRPC, match="copia RVT cambió"):
        _salidas_rvt(tmp_path, salida, copia, esperado)


def test_exportacion_espera_pdf_tardios_y_archivos_a_medio_escribir(tmp_path, monkeypatch):
    from conector.conector_gsp.sesion import _esperar_laminas

    (tmp_path / "Primera.pdf").write_bytes(b"%PDF-1.7\n%%EOF\n")
    segunda = tmp_path / "Segunda.pdf"
    instante = 0

    async def avanzar(segundos):
        nonlocal instante
        instante += segundos
        if instante == 38:
            segunda.write_bytes(b"%PDF-1.7\n")
        if instante == 66:
            segunda.write_bytes(b"%PDF-1.7\n%%EOF\n")

    monkeypatch.setattr(asyncio, "sleep", avanzar)
    asyncio.run(_esperar_laminas(tmp_path, asyncio.Event(), lambda: instante))
    assert instante == 126
