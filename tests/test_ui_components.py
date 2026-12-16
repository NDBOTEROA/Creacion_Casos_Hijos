import unittest
from pathlib import Path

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

    def test_pausa_y_reanudacion(self):
        controlador = ControladorAutomatizacion()
        self.assertFalse(controlador.esta_pausado())
        controlador.solicitar_pausa()
        self.assertTrue(controlador.esta_pausado())
        controlador.reanudar()
        self.assertFalse(controlador.esta_pausado())
        controlador.solicitar_pausa()
        controlador.solicitar_cancelacion()
        controlador.reiniciar()
        self.assertFalse(controlador.esta_pausado())
        self.assertFalse(controlador.cancel_event.is_set())


class BarraAccionesTests(unittest.TestCase):
    class WidgetFalso:
        def __init__(self):
            self.estado = []
            self.texto = ""

        def state(self, valores):
            self.estado.extend(valores)

        def configure(self, **kwargs):
            if "state" in kwargs:
                self.estado.append(kwargs["state"])
            if "text" in kwargs:
                self.texto = kwargs["text"]

    def test_iniciar_y_finalizar_habilitan_pausa(self):
        from ui_components import BarraAcciones

        continuar = self.WidgetFalso()
        cancelar = self.WidgetFalso()
        agregar = self.WidgetFalso()
        pausar = self.WidgetFalso()
        barra = BarraAcciones(continuar, cancelar, agregar, pausar)
        barra.iniciar()
        self.assertIn("disabled", continuar.estado)
        self.assertEqual(pausar.texto, "Pausar")
        self.assertIn("normal", pausar.estado)
        barra.finalizar()
        self.assertEqual(pausar.texto, "Pausar")
        self.assertEqual(pausar.estado[-1], "disabled")


class InterfazProgresoTests(unittest.TestCase):
    def test_actualiza_estado_con_la_variable_correcta(self):
        fuente = Path("ui.py").read_text(encoding="utf-8")
        self.assertNotIn("symbolo", fuente)
        self.assertIn("text=simbolo, fg=color", fuente)

    def test_cola_de_eventos_protegida_y_reprogramada(self):
        fuente = Path("ui.py").read_text(encoding="utf-8")
        self.assertIn("def _procesar_evento_ui", fuente)
        self.assertIn("No se pudo procesar un evento de la interfaz", fuente)
        self.assertIn("ventana.after(200, _procesar_cola_ui)", fuente)

    def test_incluye_pausa_reanudacion_y_notificacion(self):
        fuente = Path("ui.py").read_text(encoding="utf-8")
        self.assertIn("def alternar_pausa", fuente)
        self.assertIn("def _ofrecer_reanudar_lote", fuente)
        self.assertIn("AUTOCASE_SIN_NOTIFICACIONES", fuente)
        self.assertIn("mostrar_notificacion", fuente)
        self.assertIn("controlador.pausa_event", fuente)


if __name__ == "__main__":
    unittest.main()
