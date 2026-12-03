import hashlib
import json
import re
from io import BytesIO
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zipfile import ZipFile

import pytest

from conector.conector_gsp.config import ConfigLocal
from tests.test_conector_canal import pc_falsa as pc_falsa
from tests.test_dispositivos import cabeceras

RUTA = "/conector/kit"
KIT = Path(__file__).resolve().parents[1] / "kit-agentes"
SKILLS = {
    "estructura-fundaciones", "instalacion-electrica", "presentar", "revit-acotar-vista", "revit-colocar-tags",
    "revit-laminas-vistas", "revit-planilla-carpinterias", "revit-tipo-piso",
}


def _sha(datos):
    return hashlib.sha256(datos).hexdigest()


def test_kit_auth_zip_manifiesto_y_version(mundo, pc_falsa, app_client):
    assert app_client().get(RUTA, headers={"Accept": "application/json"}).status_code == 401
    pc = pc_falsa(mundo["ana"])
    respuesta = pc.pc.get(RUTA, headers=cabeceras(pc.token))
    assert respuesta.status_code == 200
    version = respuesta.headers["X-Kit-Version"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", version)
    assert respuesta.headers["X-Kit-SHA256"] == _sha(respuesta.content)
    with ZipFile(BytesIO(respuesta.content)) as archivo:
        nombres = set(archivo.namelist())
        esperados = {"AGENTS.md", "VERSION", "README.md"}
        esperados |= {f"disciplinas/{tipo}/AGENTS.md" for tipo in ("revit", "autocad", "sketchup")}
        esperados |= {f"skills/{skill}/SKILL.md" for skill in SKILLS}
        assert nombres == esperados | {"MANIFIESTO.json"}
        manifiesto = json.loads(archivo.read("MANIFIESTO.json"))
        assert manifiesto == {"version": version, "archivos": {f: _sha(archivo.read(f)) for f in esperados}}
    sin_cambios = pc.pc.get(RUTA, headers=cabeceras(pc.token), params={"version": version})
    assert sin_cambios.status_code == 304 and not sin_cambios.content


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
