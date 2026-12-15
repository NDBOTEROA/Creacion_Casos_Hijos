import logging
import threading
import unittest
from unittest.mock import patch

import main


class ResumenExitoTests(unittest.TestCase):
    def test_exito_solo_si_todo_completo(self):
        self.assertTrue(
            main._calcular_exito(
                {
                    "total": 2,
                    "completados": 2,
                    "fallidos": 0,
                    "cancelados": 0,
                    "pendientes": 0,
                }
            )
        )
        self.assertFalse(
            main._calcular_exito(
                {
                    "total": 2,
                    "completados": 1,
                    "fallidos": 1,
                    "cancelados": 0,
                    "pendientes": 0,
                }
            )
        )
        self.assertFalse(
            main._calcular_exito(
                {
                    "total": 0,
                    "completados": 0,
                    "fallidos": 0,
                    "cancelados": 0,
                    "pendientes": 0,
                }
            )
        )
        self.assertFalse(
            main._calcular_exito(
                {
                    "total": 1,
                    "completados": 1,
                    "fallidos": 0,
                    "cancelados": 0,
                    "pendientes": 0,
                    "error": "Fallo",
                }
            )
        )


class FakeRegistro:
    def __init__(self):
        self.logger = logging.getLogger("prueba.main")
        self.resumen = None

    def guardar_resumen(self, resumen, caso_padre, tipo):
        self.resumen = (dict(resumen), caso_padre, tipo)

    def cerrar(self):
        pass


class AutomatizarValidacionTests(unittest.TestCase):
    def test_lote_invalido_no_abre_chrome_y_notifica_error(self):
        fake = FakeRegistro()
        finalizaciones = []
        with (
            patch.object(main, "iniciar_registro_ejecucion", return_value=fake),
            patch.object(main, "crear_driver") as crear_driver,
        ):
            main.automatizar_caso_hijo(
                "Solicitud inválida",
                "no-valido",
                [("", "")],
                ("usuario", "clave"),
                threading.Event(),
                on_finalizar=lambda exito, resumen: finalizaciones.append((exito, resumen)),
            )

        crear_driver.assert_not_called()
        self.assertEqual(len(finalizaciones), 1)
        exito, resumen = finalizaciones[0]
        self.assertFalse(exito)
        self.assertIn("error", resumen)
        self.assertEqual(fake.resumen[1:], ("no-valido", "Solicitud inválida"))
        self.assertEqual(fake.resumen[0]["pendientes"], 1)


if __name__ == "__main__":
    unittest.main()
