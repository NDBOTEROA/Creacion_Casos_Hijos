import os
import threading
import time
import unittest
from unittest.mock import Mock, patch

from selenium.common.exceptions import TimeoutException, WebDriverException

from browser import (
    AutomatizacionCancelada,
    _abrir_kendo,
    _clic_con_mouse,
    _contenedor_visible_kendo,
    _desplazamiento_clic,
    _esperar,
    _resolver_punto_clic,
    _segundos_espera,
    _xpath_literal,
    comprobar_cancelacion,
    configurar_tamano_pagina_1000,
    seleccionar_opcion_kendo,
    sesion_expirada,
    xpath_celda_caso,
    xpath_fila_caso,
)


class XPathTests(unittest.TestCase):
    def test_literal_xpath_escapa_comillas(self):
        self.assertEqual(_xpath_literal("123"), "'123'")
        self.assertEqual(_xpath_literal("a'b"), "\"a'b\"")
        self.assertEqual(_xpath_literal("a'b\"c"), "concat('a', \"'\", 'b\"c')")

    def test_xpath_de_caso_numerico_y_codigo(self):
        self.assertIn("normalize-space(.) = '123456'", xpath_fila_caso(" 123456 "))
        self.assertIn("RF-2024-1-123", xpath_fila_caso("RF-2024-1-123"))
        self.assertIn("normalize-space(.) = '123456'", xpath_celda_caso("123456"))


class EsperaTests(unittest.TestCase):
    def test_espera_respeta_cancelacion(self):
        evento = threading.Event()
        evento.set()
        with self.assertRaises(AutomatizacionCancelada):
            _esperar(10, evento)
        with self.assertRaises(AutomatizacionCancelada):
            comprobar_cancelacion(evento)

    def test_espera_devuelve_control_al_cumplir_tiempo(self):
        inicio = time.monotonic()
        _esperar(0.01)
        self.assertLess(time.monotonic() - inicio, 1.0)

    def test_lee_espera_configurable_con_limites(self):
        with patch.dict(os.environ, {"AUTOCASE_PRUEBA_ESPERA": "2.5"}):
            self.assertEqual(_segundos_espera("AUTOCASE_PRUEBA_ESPERA", 10), 2.5)
        with patch.dict(os.environ, {"AUTOCASE_PRUEBA_ESPERA": "999"}):
            self.assertEqual(_segundos_espera("AUTOCASE_PRUEBA_ESPERA", 10), 120)
        with patch.dict(os.environ, {"AUTOCASE_PRUEBA_ESPERA": "no-numero"}):
            self.assertEqual(_segundos_espera("AUTOCASE_PRUEBA_ESPERA", 10), 10)


class ClicPrecisoTests(unittest.TestCase):
    def test_desplazamiento_desde_el_centro_del_elemento(self):
        self.assertEqual(
            _desplazamiento_clic({"dx": 12.6, "dy": -3.2}), (13, -3)
        )
        self.assertEqual(_desplazamiento_clic({}), (0, 0))

    def test_clic_usa_el_punto_exacto_calculado(self):
        registro = {}

        class CadenaFalsa:
            def __init__(self, driver):
                registro["driver"] = driver

            def move_to_element_with_offset(self, elemento, dx, dy):
                registro["offset"] = (elemento, dx, dy)
                return self

            def click(self):
                registro["click"] = True
                return self

            def perform(self):
                registro["perform"] = True

        with patch("browser.ActionChains", CadenaFalsa):
            _clic_con_mouse(
                object(),
                "elemento",
                {"dx": 12.6, "dy": -3.2},
            )

        self.assertEqual(registro["offset"], ("elemento", 13, -3))
        self.assertTrue(registro["click"])
        self.assertTrue(registro["perform"])

    def test_resolver_punto_reintenta_hasta_que_el_punto_es_clicable(self):
        class DriverFalso:
            def __init__(self):
                self.respuestas = [None, {"x": 10, "y": 20, "dx": 0, "dy": 0}]

            def execute_script(self, *args):
                return self.respuestas.pop(0)

        punto = _resolver_punto_clic(
            DriverFalso(), "elemento", espera=1.0
        )
        self.assertEqual((punto["x"], punto["y"]), (10, 20))

    def test_resolver_punto_falla_si_el_elemento_esta_oculto(self):
        class DriverFalso:
            def execute_script(self, *args):
                return None

        with self.assertRaises(WebDriverException):
            _resolver_punto_clic(DriverFalso(), "elemento", espera=0)

        class DriverConError:
            def execute_script(self, *args):
                raise WebDriverException("elemento obsoleto")

        with self.assertRaises(WebDriverException):
            _resolver_punto_clic(DriverConError(), "elemento", espera=0)


class KendoTests(unittest.TestCase):
    def test_contenedor_visible_devuelve_el_elemento_del_driver(self):
        driver = Mock()
        driver.execute_script.return_value = "contenedor"
        self.assertEqual(_contenedor_visible_kendo(driver, "select"), "contenedor")

    def test_contenedor_visible_no_interrumpe_si_falla_el_driver(self):
        driver = Mock()
        driver.execute_script.side_effect = WebDriverException("sin DOM")
        self.assertIsNone(_contenedor_visible_kendo(driver, "select"))

    def test_abrir_kendo_usa_el_dropdown_de_jquery(self):
        driver = Mock()
        _abrir_kendo(driver, "select")
        driver.execute_script.assert_called_once()
        self.assertIn("kendoDropDownList", driver.execute_script.call_args.args[0])

    def test_seleccionar_opcion_kendo_anima_sobre_el_contenedor_visible(self):
        driver = Mock()
        wait = Mock()
        control = object()
        contenedor = object()
        opcion = object()
        wait.until.side_effect = [control, [opcion]]

        with patch(
            "browser._contenedor_visible_kendo", return_value=contenedor
        ) as buscar, patch("browser._abrir_kendo") as abrir, patch(
            "browser.animar_puntero"
        ) as animar, patch(
            "browser.animar_clic"
        ) as clic:
            seleccionar_opcion_kendo(driver, wait, "RegistryType", "PRESENCIAL")

        buscar.assert_called_once_with(driver, control)
        abrir.assert_called_once_with(driver, control)
        animar.assert_called_once()
        self.assertIs(animar.call_args.args[1], contenedor)
        clic.assert_called_once()
        self.assertIs(clic.call_args.args[1], opcion)

    def test_seleccionar_opcion_kendo_sigue_si_no_puede_animar(self):
        driver = Mock()
        wait = Mock()
        control = object()
        opcion = object()
        wait.until.side_effect = [control, [opcion]]

        with patch("browser._contenedor_visible_kendo", return_value=None), patch(
            "browser._abrir_kendo"
        ) as abrir, patch("browser.animar_clic") as clic:
            seleccionar_opcion_kendo(driver, wait, "RegistryType", "PRESENCIAL")

        abrir.assert_called_once_with(driver, control)
        clic.assert_called_once()
        self.assertIs(clic.call_args.args[1], opcion)


class TamanoPaginaTests(unittest.TestCase):
    class EsperaFalsa:
        def __init__(self, driver):
            self.driver = driver

        def until(self, condicion):
            for _ in range(10):
                resultado = condicion(self.driver)
                if resultado:
                    return resultado
            raise TimeoutException("No se cumplió la condición")

    class DriverFalso:
        def __init__(self, respuestas):
            self.respuestas = list(respuestas)

        def execute_script(self, _script):
            return self.respuestas.pop(0) if self.respuestas else "sin-control"

    def test_fija_el_listado_en_1000_aunque_tarde_en_aparecer(self):
        driver = self.DriverFalso(
            ["sin-control", "visible:10;valor:10", "ok"]
        )
        self.assertTrue(
            configurar_tamano_pagina_1000(
                driver, self.EsperaFalsa(driver)
            )
        )

    def test_avisa_sin_interrumpir_si_no_encuentra_el_selector(self):
        driver = self.DriverFalso([])
        self.assertFalse(
            configurar_tamano_pagina_1000(
                driver, self.EsperaFalsa(driver)
            )
        )


class SesionExpiradaTests(unittest.TestCase):
    def test_detecta_url_de_login(self):
        driver = Mock()
        driver.current_url = "https://aranda/ASDK/Login.aspx"
        self.assertTrue(sesion_expirada(driver))

    def test_detecta_formulario_de_login_visible(self):
        driver = Mock()
        driver.current_url = "https://aranda/ASDK/Home.aspx"
        campo = Mock()
        campo.is_displayed.return_value = True
        driver.find_elements.return_value = [campo]
        self.assertTrue(sesion_expirada(driver))

    def test_listado_normal_no_esta_expirado(self):
        driver = Mock()
        driver.current_url = "https://aranda/ASDK/CaseList.aspx"
        campo = Mock()
        campo.is_displayed.return_value = False
        driver.find_elements.return_value = [campo]
        self.assertFalse(sesion_expirada(driver))

    def test_sin_respuesta_del_navegador_se_asume_expirada(self):
        driver = Mock()
        driver.current_url = "https://aranda/ASDK/CaseList.aspx"
        driver.find_elements.side_effect = WebDriverException("sin sesión")
        self.assertTrue(sesion_expirada(driver))

        driver2 = Mock()
        type(driver2).current_url = property(
            lambda _self: (_ for _ in ()).throw(WebDriverException("caído"))
        )
        self.assertTrue(sesion_expirada(driver2))


if __name__ == "__main__":
    unittest.main()
