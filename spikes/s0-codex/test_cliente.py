import json
import unittest
from pathlib import Path

from cliente import BASE, PoliticaEdicion, codificar, conforme, peticion, respuesta


class ProtocoloTest(unittest.TestCase):
    def test_paquetes_del_protocolo_instalado(self):
        paquete = peticion(3, "account/read", {"refreshToken": False})
        self.assertEqual(json.loads(codificar(paquete)), {
            "id": 3, "method": "account/read", "params": {"refreshToken": False},
        })
        self.assertTrue(codificar(paquete).endswith("\n"))
        self.assertEqual(respuesta("p1", {"decision": "decline"}), {
            "id": "p1", "result": {"decision": "decline"},
        })

    def test_informe(self):
        esquema = json.loads((BASE / "informe.schema.json").read_text(encoding="utf-8"))
        informe = {"resumen": "Prueba", "pasos": [], "archivos_salida": [
            {"ruta": "aprobado.txt", "tipo": "txt", "descripcion": "Prueba"},
        ], "verificaciones": [], "pendientes": [], "lecciones_propuestas": []}
        self.assertEqual(esquema["$schema"], "http://json-schema.org/draft-07/schema#")
        self.assertTrue(conforme(informe, esquema))
        self.assertFalse(conforme({k: v for k, v in informe.items() if k != "resumen"}, esquema))
        self.assertFalse(conforme(informe | {"archivos_salida": [{"ruta": "aprobado.txt"}]}, esquema))
        self.assertFalse(conforme(informe | {"pasos": [8]}, esquema))

    def test_aprobaciones_acotadas(self):
        carpeta = Path.cwd() / "zona-de-prueba"
        politica = PoliticaEdicion(carpeta)
        def decision(ruta, *, tipo="add", raiz=None, turno="turno", server_id="uno"):
            politica.observar({"threadId": "hilo", "turnId": turno, "item": {
                "id": server_id, "type": "fileChange", "changes": [{"path": ruta, "kind": {"type": tipo}}],
            }})
            return politica.decidir({
                "method": "item/fileChange/requestApproval", "params": {
                    "itemId": server_id, "threadId": "hilo", "turnId": "turno", "grantRoot": raiz,
                },
            })

        politica.habilitar("hilo", "aprobado.txt")
        self.assertEqual(decision("aprobado.txt"), "accept")
        self.assertEqual(decision("../aprobado.txt"), "decline")
        self.assertEqual(decision("otra.txt"), "decline")
        self.assertEqual(decision("aprobado.txt", tipo="update"), "decline")
        self.assertEqual(decision("aprobado.txt", raiz=str(carpeta.parent)), "decline")
        self.assertEqual(decision("aprobado.txt", turno="ajeno", server_id="dos"), "decline")
        self.assertEqual(politica.decidir({"method": "item/commandExecution/requestApproval"}), "decline")
        politica.habilitar("hilo", None)
        self.assertEqual(decision("aprobado.txt"), "decline")
