import unittest

from selenium.common.exceptions import NoSuchWindowException, WebDriverException

from browser import volver_a_ventana_lista


class FakeSwitch:
    def __init__(self, driver):
        self.driver = driver

    def window(self, handle):
        if handle == self.driver.desaparecer_al_cambiar:
            self.driver.window_handles.remove(handle)
            self.driver.desaparecer_al_cambiar = None
            raise NoSuchWindowException(handle)
        if handle not in self.driver.window_handles:
            raise NoSuchWindowException(handle)
        self.driver.seleccionada = handle


class FakeDriver:
    def __init__(self, handles):
        self.window_handles = handles
        self.seleccionada = None
        self.desaparecer_al_cambiar = None
        self.switch_to = FakeSwitch(self)


class VolverAVentanaListaTests(unittest.TestCase):
    def test_falla_claramente_si_no_quedan_ventanas(self):
        with self.assertRaisesRegex(
            WebDriverException,
            "No quedan ventanas activas de Aranda para continuar",
        ):
            volver_a_ventana_lista(FakeDriver([]), "lista")

    def test_no_sustituye_un_listado_desaparecido_por_otra_ventana(self):
        driver = FakeDriver(["formulario"])

        with self.assertRaisesRegex(WebDriverException, "ventana del listado"):
            volver_a_ventana_lista(driver, "lista")

        self.assertIsNone(driver.seleccionada)

    def test_selecciona_el_handle_del_listado(self):
        driver = FakeDriver(["formulario", "lista"])

        volver_a_ventana_lista(driver, "lista")

        self.assertEqual(driver.seleccionada, "lista")

    def test_detiene_si_el_listado_desaparece_durante_el_cambio_de_ventana(self):
        driver = FakeDriver(["lista", "formulario"])
        driver.desaparecer_al_cambiar = "lista"

        with self.assertRaisesRegex(WebDriverException, "ventana del listado"):
            volver_a_ventana_lista(driver, "lista")

        self.assertIsNone(driver.seleccionada)


if __name__ == "__main__":
    unittest.main()