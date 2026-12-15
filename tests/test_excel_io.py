import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook, load_workbook

from excel_io import (
    ErrorPlantilla,
    HOJA_DATOS,
    crear_plantilla,
    leer_casos_desde_excel,
)


class PlantillaExcelTests(unittest.TestCase):
    def test_crear_y_leer_plantilla_con_datos(self):
        with tempfile.TemporaryDirectory() as temporal:
            ruta = Path(temporal) / "subcarpeta" / "plantilla.xlsx"
            crear_plantilla(ruta)
            self.assertTrue(ruta.exists())

            libro = load_workbook(ruta)
            try:
                hoja = libro[HOJA_DATOS]
                hoja["B1"] = "RF-2024-1-123"
                hoja["A4"] = 74022
                hoja["B4"] = "  Error\n de   acceso  "
                hoja["A5"] = "A1B2C3"
                hoja["B5"] = "Segundo asunto"
                libro.save(ruta)
            finally:
                libro.close()

            caso_padre, casos = leer_casos_desde_excel(ruta)
            self.assertEqual(caso_padre, "RF-2024-1-123")
            self.assertEqual(
                casos,
                [
                    ("74022", "Error de acceso"),
                    ("A1B2C3", "Segundo asunto"),
                ],
            )

    def test_acepta_plantilla_antigua_con_encabezado_en_fila_1(self):
        with tempfile.TemporaryDirectory() as temporal:
            ruta = Path(temporal) / "antigua.xlsx"
            libro = Workbook()
            hoja = libro.active
            hoja.title = HOJA_DATOS
            hoja.append(["CI / ACTIVO", "ASUNTO"])
            hoja.append(["74022", "Asunto heredado"])
            libro.save(ruta)
            libro.close()

            caso_padre, casos = leer_casos_desde_excel(ruta)
            self.assertEqual(caso_padre, "")
            self.assertEqual(casos, [("74022", "Asunto heredado")])

    def test_rechaza_registros_incompletos_o_demasiado_largos(self):
        with tempfile.TemporaryDirectory() as temporal:
            ruta = Path(temporal) / "invalida.xlsx"
            crear_plantilla(ruta)
            libro = load_workbook(ruta)
            try:
                hoja = libro[HOJA_DATOS]
                hoja["A4"] = "1234567"
                hoja["B4"] = "x" * 131
                hoja["B5"] = "Sin CI"
                hoja["A6"] = "74022"
                libro.save(ruta)
            finally:
                libro.close()

            with self.assertRaises(ErrorPlantilla) as contexto:
                leer_casos_desde_excel(ruta)
            errores = "\n".join(contexto.exception.errores)
            self.assertIn("Fila 4", errores)
            self.assertIn("supera los 6 caracteres", errores)
            self.assertIn("Fila 5", errores)
            self.assertIn("asunto está vacío", errores)
            self.assertIn("Fila 6", errores)

    def test_rechaza_archivo_corrupto_o_sin_hoja_datos(self):
        with tempfile.TemporaryDirectory() as temporal:
            temporal = Path(temporal)
            corrupto = temporal / "corrupto.xlsx"
            corrupto.write_text("esto no es un excel", encoding="utf-8")
            with self.assertRaisesRegex(ErrorPlantilla, "válido"):
                leer_casos_desde_excel(corrupto)

            sin_hoja = temporal / "sin_hoja.xlsx"
            libro = Workbook()
            libro.active.title = "Otra"
            libro.save(sin_hoja)
            libro.close()
            with self.assertRaisesRegex(ErrorPlantilla, "no tiene la hoja"):
                leer_casos_desde_excel(sin_hoja)

            with self.assertRaisesRegex(ErrorPlantilla, "No se encontró"):
                leer_casos_desde_excel(temporal / "no_existe.xlsx")

    def test_rechaza_hoja_vacia_o_sin_registros(self):
        with tempfile.TemporaryDirectory() as temporal:
            ruta = Path(temporal) / "vacia.xlsx"
            crear_plantilla(ruta)
            with self.assertRaisesRegex(ErrorPlantilla, "no tiene registros"):
                leer_casos_desde_excel(ruta)


if __name__ == "__main__":
    unittest.main()
