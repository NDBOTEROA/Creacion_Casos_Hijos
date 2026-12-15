import unittest
from unittest.mock import patch

import main


class PlataformaLinuxTests(unittest.TestCase):
    def test_normaliza_formatos_de_usuario(self):
        try:
            import linux_credentials as lc
        except ImportError:  # pragma: no cover - sin tkinter disponible
            self.skipTest("Requiere tkinter")
        for valor in (
            "ndboteroa",
            "CINFO\\ndboteroa",
            "ndboteroa@eafit.edu.co",
            "  CINFO/ndboteroa  ",
        ):
            self.assertEqual(lc.normalizar_usuario(valor), "ndboteroa")
        self.assertEqual(lc.normalizar_usuario(""), "")

    def test_selenium_manager_segun_plataforma(self):
        with patch.object(main.sys, "platform", "win32"):
            self.assertEqual(
                main._carpeta_selenium_manager(),
                ("windows", "selenium-manager.exe"),
            )
        with patch.object(main.sys, "platform", "linux"):
            self.assertEqual(
                main._carpeta_selenium_manager(),
                ("linux", "selenium-manager"),
            )
        with patch.object(main.sys, "platform", "darwin"):
            self.assertEqual(
                main._carpeta_selenium_manager(),
                ("mac", "selenium-manager"),
            )

    def test_selecciona_modulo_de_credenciales_por_sistema(self):
        import credenciales

        with patch.object(credenciales.os, "name", "nt"):
            with patch(
                "windows_credentials.solicitar_y_validar_credenciales",
                return_value=("u", "p"),
            ) as windows:
                self.assertEqual(
                    credenciales.solicitar_y_validar_credenciales(), ("u", "p")
                )
                windows.assert_called_once()

        with patch.object(credenciales.os, "name", "posix"):
            with patch(
                "linux_credentials.solicitar_y_validar_credenciales",
                return_value=("u", "p"),
            ) as linux:
                self.assertEqual(
                    credenciales.solicitar_y_validar_credenciales(), ("u", "p")
                )
                linux.assert_called_once()


if __name__ == "__main__":
    unittest.main()
