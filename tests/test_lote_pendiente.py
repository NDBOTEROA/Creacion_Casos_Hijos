import json
import tempfile
import unittest
from pathlib import Path

from lote_pendiente import (
    cargar_lote,
    construir_lote,
    descartar_lote,
    describir_lote,
    guardar_lote,
    hay_trabajo_pendiente,
    indices_reanudables,
    resumen_lote,
)


class LotePendienteTests(unittest.TestCase):
    def test_construye_lote_y_normaliza_estados_transitorios(self):
        lote = construir_lote(
            "Requerimiento",
            " 74022 ",
            [
                (" 123456 ", " Asunto uno ", "completado"),
                ("A1B2", "Asunto dos", "procesando"),
                ("C3D4", "Asunto tres", "cancelado"),
                ("E5F6", "Asunto cuatro", "fallido"),
                ("", "   ", "pendiente"),
            ],
        )
        self.assertEqual(lote["tipo"], "Requerimiento")
        self.assertEqual(lote["caso_padre"], "74022")
        self.assertEqual(len(lote["filas"]), 4)
        self.assertEqual(
            [fila["estado"] for fila in lote["filas"]],
            ["completado", "pendiente", "pendiente", "fallido"],
        )
        self.assertEqual(lote["filas"][0]["ci"], "123456")
        self.assertEqual(lote["filas"][1]["estado"], "pendiente")

    def test_guardar_cargar_y_descartar(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "lote.json"
            lote = construir_lote(
                "Incidente",
                "123456",
                [("A1B2", "Asunto", "pendiente")],
            )
            self.assertTrue(guardar_lote(lote, ruta))
            self.assertFalse((Path(carpeta) / "lote.json.tmp").exists())
            recuperado = cargar_lote(ruta)
            self.assertIsNotNone(recuperado)
            self.assertEqual(recuperado["caso_padre"], "123456")
            self.assertEqual(recuperado["filas"], lote["filas"])
            self.assertEqual(recuperado["fecha"], lote["fecha"])
            descartar_lote(ruta)
            self.assertFalse(ruta.exists())
            self.assertIsNone(cargar_lote(ruta))

    def test_archivo_danado_o_invalido_devuelve_none(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "lote.json"
            ruta.write_text("{no es json", encoding="utf-8")
            self.assertIsNone(cargar_lote(ruta))
            ruta.write_text(
                json.dumps({"tipo": "Otro", "caso_padre": "1", "filas": []}),
                encoding="utf-8",
            )
            self.assertIsNone(cargar_lote(ruta))
            ruta.write_text(
                json.dumps(
                    {
                        "tipo": "Requerimiento",
                        "caso_padre": "",
                        "filas": [{"ci": "A1B2", "asunto": "X"}],
                    }
                ),
                encoding="utf-8",
            )
            self.assertIsNone(cargar_lote(ruta))

    def test_detecta_trabajo_pendiente_e_indices_reanudables(self):
        lote = construir_lote(
            "Requerimiento",
            "74022",
            [
                ("A1B2", "Uno", "completado"),
                ("C3D4", "Dos", "fallido"),
                ("E5F6", "Tres", "pendiente"),
            ],
        )
        self.assertTrue(hay_trabajo_pendiente(lote))
        self.assertEqual(indices_reanudables(lote), [1, 2])
        self.assertEqual(
            resumen_lote(lote),
            {"total": 3, "completados": 1, "fallidos": 1, "pendientes": 1},
        )
        texto = describir_lote(lote)
        self.assertIn("Requerimiento", texto)
        self.assertIn("#74022", texto)
        self.assertIn("Completados: 1", texto)

        completo = construir_lote(
            "Requerimiento", "74022", [("A1B2", "Uno", "completado")]
        )
        self.assertFalse(hay_trabajo_pendiente(completo))
        self.assertEqual(indices_reanudables(completo), [])
        self.assertFalse(hay_trabajo_pendiente(None))


if __name__ == "__main__":
    unittest.main()
