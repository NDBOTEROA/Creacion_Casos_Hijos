import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import registro_ejecucion as reg
from recursos import VERSION


class RegistroEjecucionTests(unittest.TestCase):
    def _con_registro(self, temporal: str, prueba):
        with patch.object(
            reg, "ruta_datos", lambda *partes: Path(temporal).joinpath(*partes)
        ):
            registro = reg.iniciar_registro_ejecucion()
            try:
                prueba(registro)
            finally:
                registro.cerrar()

    def test_guarda_resumen_completo_sin_datos_sensibles(self):
        with tempfile.TemporaryDirectory() as temporal:
            def prueba(registro):
                registro.logger.info("Prueba de ejecución")
                resumen = {
                    "total": 3,
                    "completados": 3,
                    "fallidos": 0,
                    "cancelados": 0,
                    "pendientes": 0,
                    "duracion_segundos": 12.5,
                }

                registro.guardar_resumen(resumen, "123456", "Requerimiento")

                datos = json.loads(registro.ruta_resumen.read_text(encoding="utf-8"))
                self.assertEqual(datos["resultado"], "exitoso")
                self.assertEqual(datos["version"], VERSION)
                self.assertEqual(datos["completados"], 3)
                self.assertEqual(datos["duracion_segundos"], 12.5)
                self.assertIsNone(datos["error"])
                self.assertTrue(datos["fecha_inicio"])
                self.assertTrue(datos["fecha_fin"])
                self.assertTrue(registro.ruta_log.exists())
                self.assertNotIn(
                    "contraseña", registro.ruta_resumen.read_text(encoding="utf-8")
                )

            self._con_registro(temporal, prueba)

    def test_clasifica_cancelado_con_error_y_con_novedades(self):
        with tempfile.TemporaryDirectory() as temporal:
            def prueba(registro):
                casos = [
                    (
                        {
                            "total": 2,
                            "completados": 1,
                            "fallidos": 0,
                            "cancelados": 1,
                            "pendientes": 0,
                            "cancelada_por_usuario": True,
                        },
                        "cancelado",
                    ),
                    (
                        {
                            "total": 2,
                            "completados": 1,
                            "fallidos": 1,
                            "pendientes": 0,
                            "error": "Fallo de prueba",
                        },
                        "error",
                    ),
                    (
                        {
                            "total": 2,
                            "completados": 1,
                            "fallidos": 1,
                            "pendientes": 0,
                        },
                        "con_novedades",
                    ),
                ]
                for resumen, esperado in casos:
                    registro.guardar_resumen(resumen, "123456", "Incidente")
                    datos = json.loads(registro.ruta_resumen.read_text(encoding="utf-8"))
                    self.assertEqual(datos["resultado"], esperado)

            self._con_registro(temporal, prueba)


if __name__ == "__main__":
    unittest.main()
