import sys
import types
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
            with patch("platform.machine", return_value="x86_64"):
                self.assertEqual(
                    main._carpeta_selenium_manager(),
                    ("linux-x86_64", "selenium-manager"),
                )
            with patch("platform.machine", return_value="aarch64"):
                self.assertEqual(
                    main._carpeta_selenium_manager(),
                    ("linux-arm64", "selenium-manager"),
                )
        with patch.object(main.sys, "platform", "darwin"):
            self.assertEqual(
                main._carpeta_selenium_manager(),
                ("macos", "selenium-manager"),
            )

    def test_selecciona_modulo_de_credenciales_por_sistema(self):
        import credenciales

        def modulo_falso(nombre):
            modulo = types.ModuleType(nombre)
            llamadas = []
            modulo.solicitar_y_validar_credenciales = lambda *a, **k: (
                llamadas.append((a, k)) or ("u", "p")
            )
            modulo.llamadas = llamadas
            return modulo

        with patch.object(credenciales.os, "name", "nt"):
            windows = modulo_falso("windows_credentials")
            with patch.dict(sys.modules, {"windows_credentials": windows}):
                self.assertEqual(
                    credenciales.solicitar_y_validar_credenciales(), ("u", "p")
                )
            self.assertEqual(len(windows.llamadas), 1)

        with patch.object(credenciales.os, "name", "posix"):
            linux = modulo_falso("linux_credentials")
            with patch.dict(sys.modules, {"linux_credentials": linux}):
                self.assertEqual(
                    credenciales.solicitar_y_validar_credenciales(), ("u", "p")
                )
            self.assertEqual(len(linux.llamadas), 1)


if __name__ == "__main__":
    unittest.main()
