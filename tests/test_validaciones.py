import unittest

from validaciones import (
    buscar_duplicados,
    describir_duplicados,
    normalizar_identificador_caso,
    validar_lote,
)


class ValidarLoteTests(unittest.TestCase):
    def test_lote_valido_y_normalizacion_de_caso_padre(self):
        self.assertEqual(normalizar_identificador_caso(" rf - 2024 - 1 - 123 "), "RF-2024-1-123")
        self.assertEqual(
            validar_lote("Requerimiento", "123456", [("74022", "Asunto válido")]),
            [],
        )

    def test_rechaza_campos_requeridos_tipo_y_limites(self):
        errores = validar_lote(
            "Solicitud",
            "no válido",
            [("", ""), ("1234567", "x" * 131)],
        )

        self.assertTrue(any("tipo" in error for error in errores))
        self.assertTrue(any("caso padre" in error for error in errores))
        self.assertTrue(any("fila 1 no tiene CI" in error for error in errores))
        self.assertTrue(any("fila 1 no tiene asunto" in error for error in errores))
        self.assertTrue(any("CI de la fila 2" in error for error in errores))
        self.assertTrue(any("asunto de la fila 2" in error for error in errores))

    def test_rechaza_lote_vacio(self):
        self.assertTrue(
            any("al menos un registro" in error for error in validar_lote("Incidente", "123", []))
        )


class DuplicadosTests(unittest.TestCase):
    def test_detecta_mismo_ci_y_asunto_ignorando_mayusculas_y_espacios(self):
        detalles = [
            ("74022", "Error de acceso"),
            (" 74022 ", " error DE ACCESO "),
            ("74022", "Otro asunto"),
        ]

        self.assertEqual(buscar_duplicados(detalles), [(1, 2)])
        self.assertIn("Fila 1 y fila 2", describir_duplicados(detalles))

    def test_no_considera_duplicado_si_cambia_el_asunto(self):
        self.assertEqual(
            buscar_duplicados([("74022", "Asunto A"), ("74022", "Asunto B")]),
            [],
        )
        self.assertEqual(describir_duplicados([("1", "A")]), "")

    def test_detecta_duplicados_con_espacios_internos_repetidos(self):
        detalles = [
            ("74022", "Error   de acceso"),
            ("74022", " Error de acceso "),
        ]

        self.assertEqual(buscar_duplicados(detalles), [(1, 2)])

    def test_identificadores_de_caso_validos_e_invalidos(self):
        self.assertEqual(normalizar_identificador_caso("123456"), "123456")
        self.assertEqual(normalizar_identificador_caso("im-2025-2-99"), "IM-2025-2-99")
        for invalido in ("", "abc", "RF-2024-1", "RF-2024-1-123-4", None):
            self.assertIsNone(normalizar_identificador_caso(invalido))


if __name__ == "__main__":
    unittest.main()