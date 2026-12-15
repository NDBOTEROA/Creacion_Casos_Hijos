import unittest

from ui_components import ControladorAutomatizacion, RegistrosPanel


class VariableFalsa:
    def __init__(self, valor=""):
        self.valor = valor

    def get(self):
        return self.valor

    def set(self, valor):
        self.valor = valor


class RegistrosPanelTests(unittest.TestCase):
    def _panel(self, filas, estado="Todos", ci=""):
        return RegistrosPanel(filas, VariableFalsa(estado), VariableFalsa(ci))

    def test_detalles_y_validacion_basica(self):
        filas = [
            {"ci": VariableFalsa(" 74022 "), "asunto": VariableFalsa(" Asunto "), "status": "pendiente"}
        ]
        panel = self._panel(filas)
        self.assertEqual(panel.detalles(), [("74022", "Asunto")])
        self.assertTrue(panel.son_validos())
        self.assertFalse(self._panel([]).son_validos())

    def test_filtra_por_estado_ci_y_valor_desconocido(self):
        filas = [
            {"ci": VariableFalsa("74022"), "asunto": VariableFalsa("A"), "status": "completado"},
            {"ci": VariableFalsa("A1B2"), "asunto": VariableFalsa("B"), "status": "fallido"},
        ]
        self.assertTrue(self._panel(filas, "Completados").coincide_filtro(filas[0]))
        self.assertFalse(self._panel(filas, "Completados").coincide_filtro(filas[1]))
        self.assertTrue(self._panel(filas, "Todos", "b2").coincide_filtro(filas[1]))
        self.assertFalse(self._panel(filas, "Inexistente").coincide_filtro(filas[0]))

    def test_actualizar_estado_y_color(self):
        filas = [{"status": "pendiente"}]
        panel = self._panel(filas)
        self.assertEqual(panel.actualizar_estado(0, "completado"), ("✓", "#3C866A"))
        self.assertEqual(filas[0]["status"], "completado")
        self.assertEqual(panel.actualizar_estado(9, "fallido"), ("•", "#77736C"))


class ControladorAutomatizacionTests(unittest.TestCase):
    def test_encola_eventos_en_orden(self):
        controlador = ControladorAutomatizacion()
        controlador.notificar_progreso("Paso")
        controlador.notificar_estado(2, True, "completado")
        controlador.notificar_excel([("1", "A")], None, "123")
        controlador.notificar_fin(True, {"total": 1})

        eventos = list(controlador.extraer_eventos())
        self.assertEqual([evento[0] for evento in eventos], ["progreso", "estado", "excel", "fin"])
        self.assertEqual(eventos[1][1:], (2, True, "completado"))

    def test_cancelacion_se_reinicia(self):
        controlador = ControladorAutomatizacion()
        controlador.solicitar_cancelacion()
        self.assertTrue(controlador.cancel_event.is_set())
        controlador.reiniciar()
        self.assertFalse(controlador.cancel_event.is_set())


if __name__ == "__main__":
    unittest.main()
