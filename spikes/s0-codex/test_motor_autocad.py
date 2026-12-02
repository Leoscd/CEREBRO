import unittest

from motor_autocad_mcp import LIMITE_SALIDA, recortar, responder


class MotorMcpTest(unittest.TestCase):
    def test_inventario_y_llamada_de_analisis(self):
        def ejecutar():
            return {"ok": True, "salida": "Unidades: metros"}

        lista = responder({"id": 1, "method": "tools/list"}, ejecutar)
        herramienta, = lista["result"]["tools"]
        self.assertEqual(herramienta["name"], "analizar")
        self.assertTrue(herramienta["annotations"]["readOnlyHint"])
        llamada = responder({"id": 2, "method": "tools/call", "params": {"name": "analizar"}}, ejecutar)
        self.assertFalse(llamada["result"]["isError"])
        self.assertIn("Unidades: metros", llamada["result"]["content"][0]["text"])

    def test_rechaza_otras_herramientas_argumentos_y_notificaciones(self):
        def prohibido():
            self.fail("El cliente jamás autorizó ejecutar otra operación")

        for parametros in ({"name": "presentar"}, {"name": "analizar", "arguments": {"ruta": "otra.dwg"}}):
            r = responder({"id": "a", "method": "tools/call", "params": parametros}, prohibido)
            self.assertIn("error", r)
        self.assertIsNone(responder({"method": "notifications/initialized"}, prohibido))

    def test_salida_acotada(self):
        self.assertEqual(recortar("informe"), "informe")
        self.assertLessEqual(len(recortar("x" * (LIMITE_SALIDA + 90))), LIMITE_SALIDA)
