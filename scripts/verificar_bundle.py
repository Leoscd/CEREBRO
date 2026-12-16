"""Reconstruye los visores dos veces sin usar dependencias del checkout."""

import json
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

RAIZ = Path(__file__).resolve().parents[1]
FUENTE = RAIZ / "frontend-vendor"
SALIDA = RAIZ / "app/static/bundles"


def paquetes(fuente):
    lock = json.loads((fuente / "package-lock.json").read_text(encoding="utf8"))
    resultado = {}
    for ruta, datos in lock["packages"].items():
        if not ruta:
            continue
        licencia = datos.get("license")
        nombre = ruta.split("node_modules/")[-1]
        if nombre == "jszip" and licencia == "(MIT OR GPL-3.0-or-later)":
            licencia = "MIT"
        if licencia not in {"MIT", "ISC", "Zlib", "MPL-2.0", "Apache-2.0", "(MIT AND Zlib)"}:
            raise ValueError(f"Licencia no permitida: {ruta} ({licencia})")
        if not datos.get("resolved", "").startswith("https://registry.npmjs.org/") or not datos.get(
            "integrity", ""
        ).startswith("sha512-"):
            raise ValueError(f"Origen o integridad inválida: {ruta}")
        resultado[ruta] = {"version": datos["version"], "licencia": licencia}
    return resultado


def comparar(original, copia):
    def archivos(base):
        return {p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file()}

    a, b = archivos(original), archivos(copia)
    for ruta in sorted(a | b):
        if ruta not in a or ruta not in b or (original / ruta).read_bytes() != (copia / ruta).read_bytes():
            raise ValueError(f"Bundle distinto, ausente o adicional: {ruta}")


def verificar():
    esperados = paquetes(FUENTE)
    with TemporaryDirectory() as tmp:
        base = Path(tmp)
        src = base / "frontend-vendor"
        shutil.copytree(FUENTE, src, ignore=shutil.ignore_patterns("node_modules"))
        npm = shutil.which("npm")
        if not npm:
            raise RuntimeError("Se necesita npm con Node 22")
        subprocess.run([npm, "ci", "--ignore-scripts", "--no-audit", "--no-fund"], cwd=src, check=True)
        salida = base / "app/static/bundles"
        for i in range(2):
            subprocess.run(["node", "build.mjs"], cwd=src, check=True)
            for visor in ("modelo", "cad"):
                archivo = salida / visor / "MANIFIESTO.json"
                if json.loads(archivo.read_text(encoding="utf8"))["paquetes"] != esperados:
                    raise ValueError(f"Manifiesto incompleto: {visor}")
            if i == 0:
                salida.rename(base / "primero")
        comparar(base / "primero", salida)
        comparar(salida, SALIDA)


if __name__ == "__main__":
    verificar()
