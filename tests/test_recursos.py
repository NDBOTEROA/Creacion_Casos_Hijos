import sys
import unittest
from pathlib import Path

import recursos


class RutaRecursoTests(unittest.TestCase):
    def tearDown(self):
        recursos._directorio_datos = None
        if hasattr(sys, "_MEIPASS"):
            del sys._MEIPASS
        if getattr(sys, "frozen", False):
            del sys.frozen

    def test_en_desarrollo_usa_la_carpeta_del_proyecto(self):
        esperada = Path(recursos.__file__).resolve().parent
        self.assertEqual(recursos.ruta_recurso("images", "logo.jpg"), esperada / "images" / "logo.jpg")
        self.assertTrue(recursos.ruta_recurso("images", "logo.jpg").exists())
        self.assertTrue(recursos.ruta_recurso("images", "icon.ico").exists())

    def test_empaquetado_usa_la_carpeta_temporal_de_pyinstaller(self):
        sys._MEIPASS = r"C:\temp\_MEI123"

        self.assertEqual(
            recursos.ruta_recurso("images", "icon.ico"),
            Path(r"C:\temp\_MEI123") / "images" / "icon.ico",
        )

    def test_directorio_de_datos_es_escribible(self):
        destino = recursos.directorio_datos()

        self.assertTrue(destino.is_dir())
        self.assertEqual(recursos.ruta_datos("logs"), destino / "logs")


if __name__ == "__main__":
    unittest.main()
