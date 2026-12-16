import json
import shutil

import pytest

from scripts import verificar_bundle as vb


def test_reproducible(tmp_path):
    for nombre in ("modelo", "cad"):
        carpeta = vb.SALIDA / nombre
        info = json.loads((carpeta / "MANIFIESTO.json").read_text(encoding="utf8"))
        assert info["paquetes"] == vb.paquetes(vb.FUENTE)
        assert info["archivos"][nombre + ".js"]
    assert list((vb.SALIDA / "modelo").glob("*.wasm"))
    copia = tmp_path / "bundles"
    shutil.copytree(vb.SALIDA, copia)
    vb.comparar(vb.SALIDA, copia)
    archivo = copia / "cad/cad.js"
    datos = archivo.read_bytes()
    archivo.write_bytes(bytes([datos[0] ^ 1]) + datos[1:])
    with pytest.raises(ValueError, match="cad/cad.js"):
        vb.comparar(vb.SALIDA, copia)


def test_licencia_indirecta(tmp_path):
    lock = json.loads((vb.FUENTE / "package-lock.json").read_text())
    lock["packages"]["node_modules/earcut"]["license"] = "GPL-3.0"
    (tmp_path / "package-lock.json").write_text(json.dumps(lock))
    with pytest.raises(ValueError, match="earcut"):
        vb.paquetes(tmp_path)

