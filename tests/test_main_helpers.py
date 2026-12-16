import logging
import threading
import time
import unittest
from unittest.mock import Mock, patch

from selenium.common.exceptions import TimeoutException

import main


class ResumenExitoTests(unittest.TestCase):
    def test_exito_solo_si_todo_completo(self):
        self.assertTrue(
            main._calcular_exito(
                {
                    "total": 2,
                    "completados": 2,
                    "fallidos": 0,
                    "cancelados": 0,
                    "pendientes": 0,
                }
            )
        )
        self.assertFalse(
            main._calcular_exito(
                {
                    "total": 2,
                    "completados": 1,
                    "fallidos": 1,
                    "cancelados": 0,
                    "pendientes": 0,
                }
            )
        )
        self.assertFalse(
            main._calcular_exito(
                {
                    "total": 0,
                    "completados": 0,
                    "fallidos": 0,
                    "cancelados": 0,
                    "pendientes": 0,
                }
            )
        )
        self.assertFalse(
            main._calcular_exito(
                {
                    "total": 1,
                    "completados": 1,
                    "fallidos": 0,
                    "cancelados": 0,
                    "pendientes": 0,
                    "error": "Fallo",
                }
            )
        )


class FakeRegistro:
    def __init__(self):
        self.logger = logging.getLogger("prueba.main")
        self.resumen = None

    def guardar_resumen(self, resumen, caso_padre, tipo):
        self.resumen = (dict(resumen), caso_padre, tipo)

    def cerrar(self):
        pass


class AutomatizarValidacionTests(unittest.TestCase):
    def test_lote_invalido_no_abre_chrome_y_notifica_error(self):
        fake = FakeRegistro()
        finalizaciones = []
        with (
            patch.object(main, "iniciar_registro_ejecucion", return_value=fake),
            patch.object(main, "crear_driver") as crear_driver,
        ):
            main.automatizar_caso_hijo(
                "Solicitud inválida",
                "no-valido",
                [("", "")],
                ("usuario", "clave"),
                threading.Event(),
                on_finalizar=lambda exito, resumen: finalizaciones.append((exito, resumen)),
            )

        crear_driver.assert_not_called()
        self.assertEqual(len(finalizaciones), 1)
        exito, resumen = finalizaciones[0]
        self.assertFalse(exito)
        self.assertIn("error", resumen)
        self.assertEqual(fake.resumen[1:], ("no-valido", "Solicitud inválida"))
        self.assertEqual(fake.resumen[0]["pendientes"], 1)


class ReintentosYPausaTests(unittest.TestCase):
    def test_espera_progresiva_con_tope(self):
        self.assertEqual(main.espera_reintento(1, 2), 2)
        self.assertEqual(main.espera_reintento(2, 2), 4)
        self.assertEqual(main.espera_reintento(3, 2), 8)
        self.assertEqual(main.espera_reintento(10, 2, maximo=20), 20)
        self.assertEqual(main.espera_reintento(0, 2), 0)
        self.assertEqual(main.espera_reintento(1, -5), 0)

    def test_lee_entero_de_entorno_con_limites(self):
        with patch.dict("os.environ", {"AUTOCASE_X": "4"}):
            self.assertEqual(main._entero_entorno("AUTOCASE_X", 3, 1, 5), 4)
        with patch.dict("os.environ", {"AUTOCASE_X": "99"}):
            self.assertEqual(main._entero_entorno("AUTOCASE_X", 3, 1, 5), 5)
        with patch.dict("os.environ", {"AUTOCASE_X": "malo"}):
            self.assertEqual(main._entero_entorno("AUTOCASE_X", 3, 1, 5), 3)

    def test_pausa_bloquea_hasta_reanudar_e_informa(self):
        pausa = threading.Event()
        pausa.set()
        mensajes = []

        def reanudar():
            time.sleep(0.05)
            pausa.clear()

        hilo = threading.Thread(target=reanudar)
        inicio = time.monotonic()
        hilo.start()
        main._esperar_si_pausado(pausa, threading.Event(), mensajes.append)
        hilo.join()
        self.assertGreaterEqual(time.monotonic() - inicio, 0.04)
        self.assertEqual(
            mensajes,
            [
                "Lote en pausa. Pulsa Reanudar para continuar.",
                "Reanudando el lote",
            ],
        )

    def test_pausa_respeta_cancelacion(self):
        pausa = threading.Event()
        pausa.set()
        cancelar = threading.Event()
        cancelar.set()
        with self.assertRaises(main.AutomatizacionCancelada):
            main._esperar_si_pausado(pausa, cancelar)

    def test_espera_de_reintento_respeta_cancelacion(self):
        cancelar = threading.Event()
        cancelar.set()
        with self.assertRaises(main.AutomatizacionCancelada):
            main._esperar_reintento(1, cancelar)

    def test_iniciar_sesion_envia_credenciales_sin_escribirlas(self):
        driver = Mock()
        campo_usuario = Mock()
        campo_clave = Mock()
        boton = Mock()
        elementos = {
            "txtUserName": campo_usuario,
            "txtPwd": campo_clave,
            "BtnOk": boton,
        }
        driver.find_element.side_effect = lambda _by, valor: elementos[valor]
        wait = Mock()
        wait.until.return_value = True
        with patch.object(main, "animar_clic") as animar:
            main._iniciar_sesion(
                driver,
                wait,
                ("ndboteroa", "secreta"),
                threading.Event(),
            )
        driver.get.assert_called_once_with(main.URL_LOGIN)
        campo_usuario.send_keys.assert_called_once_with("ndboteroa")
        campo_clave.send_keys.assert_called_once_with("secreta")
        animar.assert_called_once()

    def test_asegurar_sesion_renueva_si_expiro(self):
        driver = Mock()
        driver.current_window_handle = "lista-nueva"
        wait = Mock()
        with (
            patch.object(main, "sesion_expirada", return_value=True),
            patch.object(main, "_iniciar_sesion") as iniciar,
            patch.object(main, "abrir_modulo") as abrir,
        ):
            resultado = main._asegurar_sesion(
                driver,
                wait,
                "Requerimiento",
                "123456",
                ("u", "p"),
                threading.Event(),
                lambda texto: None,
            )
        self.assertEqual(resultado, "lista-nueva")
        iniciar.assert_called_once()
        abrir.assert_called_once()
        wait.until.assert_called_once()

    def test_asegurar_sesion_no_hace_nada_si_sigue_activa(self):
        driver = Mock()
        driver.current_window_handle = "lista"
        with (
            patch.object(main, "sesion_expirada", return_value=False),
            patch.object(main, "_iniciar_sesion") as iniciar,
        ):
            resultado = main._asegurar_sesion(
                driver,
                Mock(),
                "Requerimiento",
                "123456",
                ("u", "p"),
                threading.Event(),
            )
        self.assertEqual(resultado, "lista")
        iniciar.assert_not_called()

    def test_recuperar_usa_relogin_si_no_puede_volver_al_listado(self):
        driver = Mock()
        driver.current_window_handle = "nueva"
        wait = Mock()
        with (
            patch.object(
                main, "volver_a_ventana_lista", side_effect=TimeoutException()
            ),
            patch.object(main, "_iniciar_sesion") as iniciar,
            patch.object(main, "abrir_modulo") as abrir,
        ):
            resultado = main._recuperar_tras_error(
                driver,
                wait,
                "Requerimiento",
                "123456",
                ("u", "p"),
                "lista",
                threading.Event(),
                lambda texto: None,
            )
        self.assertEqual(resultado, "nueva")
        iniciar.assert_called_once()
        abrir.assert_called_once()

    def test_recuperar_devuelve_none_si_todo_falla(self):
        with (
            patch.object(
                main, "volver_a_ventana_lista", side_effect=TimeoutException()
            ),
            patch.object(
                main, "_iniciar_sesion", side_effect=TimeoutException()
            ),
        ):
            self.assertIsNone(
                main._recuperar_tras_error(
                    Mock(),
                    Mock(),
                    "Requerimiento",
                    "123456",
                    ("u", "p"),
                    "lista",
                    threading.Event(),
                )
            )


if __name__ == "__main__":
    unittest.main()
