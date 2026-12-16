import unittest

from selenium.common.exceptions import TimeoutException, WebDriverException

from errores import describir_error


class DescribirErrorTests(unittest.TestCase):
    def test_timeout_segun_etapa(self):
        error = TimeoutException("timeout")
        self.assertIn("formulario del caso hijo", describir_error(error, "abrir"))
        self.assertIn("campo del formulario", describir_error(error, "completar"))
        self.assertIn("quedara guardado", describir_error(error, "guardar"))
        self.assertIn("recuperar la sesión", describir_error(error, "recuperar"))
        self.assertIn("tardó más de lo esperado", describir_error(error, "otra"))

    def test_errores_del_navegador_son_legibles(self):
        self.assertIn(
            "recuperar la sesión de Aranda",
            describir_error(
                WebDriverException(
                    "No se pudo recuperar la sesión de Aranda ni confirmar "
                    "el caso padre en el listado."
                )
            ),
        )
        self.assertIn(
            "perdió la conexión con Chrome",
            describir_error(WebDriverException("chrome not reachable")),
        )
        self.assertIn(
            "cerró la ventana de Aranda",
            describir_error(
                WebDriverException("No quedan ventanas activas de Aranda")
            ),
        )
        self.assertIn(
            "Revisa que Chrome siga abierto",
            describir_error(WebDriverException("otro fallo")),
        )

    def test_runtime_error_y_error_generico(self):
        self.assertEqual(
            describir_error(RuntimeError("No se pudo iniciar Chrome"), "abrir"),
            "No se pudo iniciar Chrome",
        )
        self.assertIn(
            "inesperado: división",
            describir_error(ZeroDivisionError("división"), "preparar"),
        )
        self.assertIn(
            "inesperado durante la automatización",
            describir_error(Exception(), "preparar"),
        )


if __name__ == "__main__":
    unittest.main()
