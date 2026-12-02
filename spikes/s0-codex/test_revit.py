import json
import unittest
from pathlib import Path

from revit import CONSULTA, NOTA, datos_activos, decidir_nota, responder_sonda


class RevitTest(unittest.TestCase):
    def test_exige_el_documento_que_autorizo_el_usuario(self):
        esperado = Path.cwd() / "prueba.rvt"
        datos = {"projectName": "Prueba S0", "filePath": str(esperado), "levelsCount": 9,
                 "projectAddress": "dato que queda afuera"}
        resultado = {"content": [{"type": "text", "text": json.dumps({"Success": True, "Response": datos})}]}
        self.assertEqual(datos_activos(resultado, esperado), ("Prueba S0", 9))
        with self.assertRaises(ValueError):
            datos_activos(resultado, esperado.with_name("otro.rvt"))

    def test_sonda_solo_expone_la_nota_y_nunca_la_aplica(self):
        herramienta = {"name": NOTA, "inputSchema": {"type": "object"}}
        listado = responder_sonda({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, herramienta)
        self.assertEqual(listado["result"]["tools"], [herramienta])
        pedido = {"id": 2, "method": "tools/call", "params": {"name": NOTA, "arguments": {}}}
        self.assertTrue(responder_sonda(pedido, herramienta)["result"]["isError"])
        for nombre in (CONSULTA, "send_code_to_revit"):
            pedido["params"]["name"] = nombre
            self.assertIn("error", responder_sonda(pedido, herramienta))
        self.assertIsNone(responder_sonda({"method": "notifications/initialized"}, herramienta))

    def test_aprueba_una_nota_explicita_sin_persistir_la_decision(self):
        nota = {"textNotes": [{"text": "Prueba", "position": {"x": 0, "y": 0, "z": 0}}]}
        peticion = {"mode": "form", "serverName": "revit-mcp", "threadId": "sonda",
                    "message": 'Allow the revit-mcp MCP server to run tool "create_text_note"?',
                    "requestedSchema": {"type": "object", "properties": {}},
                    "_meta": {"codex_approval_kind": "mcp_tool_call", "tool_params": nota}}
        self.assertEqual(decidir_nota(peticion, "sonda", nota), {"action": "accept", "content": {}})
        self.assertEqual(decidir_nota(peticion, "sonda", None), {"action": "decline"})
        self.assertEqual(decidir_nota(peticion, "otro", nota), {"action": "decline"})
        self.assertEqual(decidir_nota(peticion | {"mode": "url"}, "sonda", nota), {"action": "decline"})
        self.assertEqual(decidir_nota(peticion | {"_meta": {}}, "sonda", nota), {"action": "decline"})
