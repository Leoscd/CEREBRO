import hashlib
import json
import re
from io import BytesIO
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zipfile import ZipFile

import pytest

from conector.conector_gsp.config import ConfigLocal
from conector.conector_gsp.seguridad import AUTOCAD_LECTURA, REVIT_EDICION, REVIT_EXPORTACION, REVIT_LECTURA
from tests.test_conector_canal import pc_falsa as pc_falsa
from tests.test_dispositivos import cabeceras

RUTA = "/conector/kit"
KIT = Path(__file__).resolve().parents[1] / "kit-agentes"
SKILLS = {
    "estructura-fundaciones", "instalacion-electrica", "presentar", "revit-acotar-vista", "revit-colocar-tags",
    "revit-exportar-vista", "revit-laminas-vistas", "revit-planilla-carpinterias", "revit-tipo-piso",
}
CRITERIOS = {"proceso", "estructura_fundaciones", "computo", "electrica", "presentacion"}
PASOS = {
    "estructura-fundaciones": ("Antes de empezar", "Analizar", "Unidades espaciales", "Propuesta",
                               "Correcciones de Leo", "Aprobar y dibujar", "Verificar y cerrar",
                               "Cómputo, perspectivas y detalles"),
    "instalacion-electrica": ("Antes de empezar", "Leer la planta", "Borrador", "Correcciones de Leo",
                             "Aprobación", "Dibujo en AutoCAD", "Cómputo", "Cierre"),
    "presentar": ("Antes de empezar", "Parámetros", "Ensayo sobre una copia", "Correcciones",
                 "Lámina real", "Verificar y cerrar"),
    "revit-acotar-vista": ("Diagnóstico", "Mostrar el plan", "Prueba en lote chico", "Ejecutar", "Verificar"),
    "revit-colocar-tags": ("Diagnóstico", "Mostrar la clasificación", "Ejecutar", "Verificar"),
    "revit-exportar-vista": ("Verificar la copia", "Exportar", "Entregar"),
    "revit-laminas-vistas": ("Leer el inventario", "Planificar", "Confirmar", "Ejecutar", "Verificar"),
    "revit-planilla-carpinterias": ("Verificar qué existe", "Preguntar", "Probar con un tipo", "Crear el resto",
                                    "Cotas", "Datos de carpintería"),
    "revit-tipo-piso": ("Material", "Patrón de superficie", "Tipo de piso", "Textura de imagen", "Verificar en 3D"),
}
REFERENCIAS = {
    "estructura-fundaciones": {"proceso", "estructura_fundaciones", "computo"},
    "instalacion-electrica": {"electrica"},
    "presentar": {"proceso", "presentacion"},
}
# Operaciones originales que requieren un relevo fuera de la sesión.
RELEVOS = {
    "estructura-fundaciones": {
        "motor/estandar_estructura.json", "motor.estructura", "motor.estructura --grilla",
        "motor.estructura --revisar", "motor.estructura --aprobar", "motor.estructura --dibujar --lamina --pdf",
        "motor.estructura --reemplazar", "motor.metadatos --estructura", "motor.perspectiva",
        "motor.detalles --esquema", "motor.detalles --lamina --pdf", "SendUserFile", "AskUserQuestion",
    },
    "instalacion-electrica": {
        "electrica_proceso.py leer", "electrica_proceso.py borrador", "electrica_proceso.py aprobar",
        "electrica_proceso.py autocad", "electrica_proceso.py computo", "electrica_proceso.py estado",
    },
    "presentar": {"motor/presentar.py --ensayo", "motor/presentar.py --pdf", "motor.verificar prueba",
                 "motor/estandar_oficina.json", "SendUserFile", "AskUserQuestion"},
    "revit-acotar-vista": {"send_code_to_revit", "AskUserQuestion"},
    "revit-colocar-tags": {"send_code_to_revit", "tag_all_walls", "tag_all_rooms", "get_available_family_types",
                          "AskUserQuestion", "Add-Type -AssemblyName System.Drawing"},
    "revit-laminas-vistas": {"AskUserQuestion"},
    "revit-exportar-vista": set(),
    "revit-planilla-carpinterias": {"send_code_to_revit", "AskUserQuestion"},
    "revit-tipo-piso": {"send_code_to_revit"},
}


def _sha(datos):
    return hashlib.sha256(datos).hexdigest()


def test_kit_auth_zip_manifiesto_y_version(mundo, pc_falsa, app_client, tmp_path):
    from conector.conector_gsp.kit_sync import sincronizar
    from conector.conector_gsp.sesion import _preparar

    assert app_client().get(RUTA, headers={"Accept": "application/json"}).status_code == 401
    pc = pc_falsa(mundo["ana"])
    respuesta = pc.pc.get(RUTA, headers=cabeceras(pc.token))
    assert respuesta.status_code == 200
    version = respuesta.headers["X-Kit-Version"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", version)
    assert tuple(map(int, version.split("."))) >= (1, 1, 0)
    assert respuesta.headers["X-Kit-SHA256"] == _sha(respuesta.content)
    with ZipFile(BytesIO(respuesta.content)) as archivo:
        nombres = set(archivo.namelist())
        esperados = {"AGENTS.md", "VERSION", "README.md"}
        esperados |= {f"disciplinas/{tipo}/AGENTS.md" for tipo in ("revit", "autocad", "sketchup")}
        esperados |= {f"skills/{skill}/SKILL.md" for skill in SKILLS}
        criterios = {f"criterios/{criterio}.md" for criterio in CRITERIOS}
        copia_para_sesion = {f"skills/{ruta}" for ruta in criterios}
        esperados |= criterios | copia_para_sesion
        assert nombres == esperados | {"MANIFIESTO.json"}
        manifiesto = json.loads(archivo.read("MANIFIESTO.json"))
        assert manifiesto == {"version": version, "archivos": {f: _sha(archivo.read(f)) for f in esperados}}
    sin_cambios = pc.pc.get(RUTA, headers=cabeceras(pc.token), params={"version": version})
    assert sin_cambios.status_code == 304 and not sin_cambios.content

    local = ConfigLocal(tmp_path)
    servidor = "https://gestor.example"
    sincronizar(local, servidor, pc.token, descargar=lambda *_: _paquete("1.0.0"))

    def descargar(url, token):
        pedido = urlsplit(url)
        assert pedido.path == RUTA
        assert parse_qs(pedido.query) == {"version": ["1.0.0"]}
        entrega = pc.pc.get(RUTA, headers=cabeceras(token), params=pedido.query)
        return entrega.status_code, entrega.headers, entrega.content

    assert sincronizar(local, servidor, pc.token, descargar=descargar) == version
    for ruta in esperados - copia_para_sesion:
        assert (tmp_path / "kit" / ruta).read_bytes() == (KIT / ruta).read_bytes()
    for ruta in criterios:
        assert (tmp_path / "kit" / "skills" / ruta).read_bytes() == (KIT / ruta).read_bytes()

    proyecto = tmp_path / "proyecto"
    proyecto.mkdir()
    (proyecto / "copia.dwg").touch()
    carpeta, _ = _preparar(local, proyecto, 1, "autocad", "copia.dwg")
    for skill, referencias in REFERENCIAS.items():
        directorio_skill = carpeta / ".agents" / "skills" / skill
        for referencia in referencias:
            ruta = f"criterios/{referencia}.md"
            assert (directorio_skill.parent / ruta).read_bytes() == (KIT / ruta).read_bytes()


def _paquete(version, nombre="AGENTS.md", texto=b"Criterios de prueba"):
    archivos = {"VERSION": (version + "\n").encode(), nombre: texto}
    manifiesto = {"version": version, "archivos": {k: _sha(v) for k, v in archivos.items()}}
    datos = BytesIO()
    with ZipFile(datos, "w") as zip_:
        for ruta, contenido in archivos.items():
            zip_.writestr(ruta, contenido)
        zip_.writestr("MANIFIESTO.json", json.dumps(manifiesto))
    cuerpo = datos.getvalue()
    return 200, {"X-Kit-Version": version, "X-Kit-SHA256": _sha(cuerpo)}, cuerpo


def test_instalacion_y_actualizacion_atomica_del_kit(tmp_path):
    from conector.conector_gsp.kit_sync import ErrorKit, sincronizar

    local = ConfigLocal(tmp_path)
    servidor = "https://gestor.example"
    token = "a" * 43
    res = _paquete("1.0.0")
    pedidos = []

    def descargar(url, bearer):
        assert bearer == token
        pedidos.append(parse_qs(urlsplit(url).query))
        return res

    assert sincronizar(local, servidor, token, descargar=descargar) == "1.0.0"
    instalado = tmp_path / "kit"
    assert (instalado / "AGENTS.md").read_bytes() == b"Criterios de prueba"
    marca = (instalado / "AGENTS.md").stat().st_mtime_ns
    res = (304, {}, b"")
    assert sincronizar(local, servidor, token, descargar=descargar) == "1.0.0"
    assert pedidos == [{}, {"version": ["1.0.0"]}]
    assert (instalado / "AGENTS.md").stat().st_mtime_ns == marca
    estado, headers, cuerpo = _paquete("1.1.0")
    res = (estado, headers | {"X-Kit-SHA256": "0" * 64}, cuerpo)
    with pytest.raises(ErrorKit, match="SHA-256"):
        sincronizar(local, servidor, token, descargar=descargar)
    res = _paquete("1.1.0", "../intruso.txt")
    with pytest.raises(ErrorKit, match="ruta"):
        sincronizar(local, servidor, token, descargar=descargar)
    assert not (tmp_path / "intruso.txt").exists()
    assert (instalado / "VERSION").read_text(encoding="utf-8").strip() == "1.0.0"
    res = _paquete("1.1.0", texto=b"Criterios actualizados")
    assert sincronizar(local, servidor, token, descargar=descargar) == "1.1.0"
    assert (instalado / "AGENTS.md").read_bytes() == b"Criterios actualizados"


def test_kit_sin_datos_privados_y_skills_con_frontmatter():
    patron = re.compile(
        r"[A-Z]:[\\/]|[\w.+-]+@[\w.-]+\.[a-z]{2,}|sk-[A-Za-z0-9_-]{10,}|"
        r"(?:[\\/](?:home|Users|Usuarios)[\\/])|"
        r"(?m:^\s*(?:openai_api_key|password|token|secret_key)\s*[:=])",
        re.IGNORECASE,
    )
    for ruta in KIT.rglob("*.md"):
        assert not patron.search(ruta.read_text(encoding="utf-8")), ruta.name
    assert {ruta.parent.name for ruta in KIT.glob("skills/*/SKILL.md")} == SKILLS
    for nombre in SKILLS:
        texto = (KIT / "skills" / nombre / "SKILL.md").read_text(encoding="utf-8")
        _, frente, _ = texto.split("---", maxsplit=2)
        assert re.search(rf"^name: {nombre}$", frente, re.MULTILINE)
        assert re.search(r"^description: \S", frente, re.MULTILINE)


@pytest.mark.parametrize("nombre", sorted(SKILLS))
def test_skill_conserva_flujo_y_permiso_real_de_sus_herramientas(nombre):
    ruta = KIT / "skills" / nombre / "SKILL.md"
    texto = ruta.read_text(encoding="utf-8")
    pasos = re.findall(r"^### (\d+)\. (.+)$", texto, re.MULTILINE)
    inicio = 1 if nombre.startswith("revit-") else 0
    assert pasos == [(str(i), paso) for i, paso in enumerate(PASOS[nombre], inicio)]
    secciones = dict(re.findall(r"^## ([^\n]+)\n(.*?)(?=^## |\Z)", texto, re.MULTILINE | re.DOTALL))
    for seccion in ("Flujo", "Aprobación", "Verificación", "Cuándo parar a preguntar", "Disponibilidad en la sesión"):
        assert secciones.get(seccion, "").strip(), seccion
    assert "panel" in secciones["Aprobación"] and "Leo" in secciones["Aprobación"]

    disponibles = set(re.findall(r"^- `([^`\n]+)` — disponible en la sesión\.$", texto, re.MULTILINE))
    no_disponibles = set(re.findall(
        r"^- `([^`\n]+)` — no disponible en la sesión: pedile a Leo que lo corra o esperá la herramienta\.$",
        texto, re.MULTILINE,
    ))
    permitidas = REVIT_LECTURA | REVIT_EDICION if nombre.startswith("revit-") else AUTOCAD_LECTURA
    if nombre == "revit-exportar-vista":
        permitidas = REVIT_EXPORTACION
    assert disponibles <= permitidas
    assert RELEVOS[nombre] <= no_disponibles
    assert not disponibles & no_disponibles
    citas_de_herramientas = set(re.findall(
        r"`([a-z][a-z0-9]*(?:_[a-z0-9_*]*)+|analizar|computo|AskUserQuestion|SendUserFile)`", texto,
    ))
    assert citas_de_herramientas - {"archivos_salida"} <= disponibles | no_disponibles

    enlaces = set(re.findall(r"\]\(\.\./\.\./criterios/([\w]+)\.md\)", texto))
    assert enlaces == REFERENCIAS.get(nombre, set())
    if enlaces:
        assert "`../criterios/`" in texto
    for enlace in enlaces:
        assert (ruta.parent / f"../../criterios/{enlace}.md").is_file()


def test_kit_declara_herramientas_de_laminas_habilitadas():
    texto = (KIT / "skills" / "revit-laminas-vistas" / "SKILL.md").read_text(encoding="utf-8")
    for nombre in ("get_available_family_types", "get_current_view_elements",
                   "create_sheet", "duplicate_view", "place_viewport"):
        assert f"- `{nombre}` — disponible en la sesión." in texto
    assert tuple(map(int, (KIT / "VERSION").read_text().strip().split("."))) >= (1, 2, 1)
