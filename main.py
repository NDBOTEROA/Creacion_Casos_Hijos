import shutil
import tempfile
import threading
import traceback
import logging
from datetime import datetime
from pathlib import Path
from typing import Callable

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains

from ui import seleccionar_caso_padre
from windows_credentials import solicitar_y_validar_credenciales
from browser import (
    cancelar_confirmaciones,
    abrir_modulo,
    abrir_formulario_caso_hijo,
    completar_formulario_caso_hijo,
    guardar_y_salir_caso_hijo,
    animar_clic,
    AutomatizacionCancelada,
    comprobar_cancelacion,
    seleccionar_crear_caso_hijo,
    volver_a_ventana_lista,
    xpath_celda_caso,
    xpath_fila_caso,
)

URL_LOGIN = "https://aranda.spapps.eafit.edu.co/ASDK/Login.aspx"
RUTA_DRIVER = Path(__file__).resolve().parent / "chromedriver.exe"
LOG_DIR = Path(__file__).resolve().parent / "logs"
CAPTURE_DIR = LOG_DIR / "captures"
LOG_DIR.mkdir(exist_ok=True)
CAPTURE_DIR.mkdir(exist_ok=True)
logging.basicConfig(
    filename=LOG_DIR / "automatizacion.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    encoding="utf-8",
)


def crear_driver() -> tuple[webdriver.Chrome, str]:
    """Crea un Chrome con perfil temporal limpio; devuelve (driver, ruta_perfil)."""
    perfil_temporal = tempfile.mkdtemp(prefix="aranda_chrome_")
    opciones = Options()
    opciones.add_argument(f"--user-data-dir={perfil_temporal}")
    opciones.add_argument("--no-first-run")
    opciones.add_argument("--disable-extensions")
    opciones.add_argument("--disable-default-apps")
    service = Service(executable_path=str(RUTA_DRIVER))
    driver = webdriver.Chrome(service=service, options=opciones)
    return driver, perfil_temporal


def automatizar_caso_hijo(
    tipo_caso: str,
    caso_id_buscado: str,
    detalles: list[tuple[str, str]],
    credenciales: tuple[str, str],
    cancel_event: threading.Event,
    on_finalizar: Callable[..., None] | None = None,
    on_estado: Callable[[int, bool, str], None] | None = None,
) -> None:
    print(
        f"Selección confirmada: tipo={tipo_caso}, caso padre={caso_id_buscado}, "
        f"filas={len(detalles)}"
    )
    # Credenciales ya verificadas contra el dominio; solo viven en memoria.
    usuario, password = credenciales

    driver, perfil_temporal = crear_driver()

    try:
        comprobar_cancelacion(cancel_event)
        driver.get(URL_LOGIN)
        wait = WebDriverWait(driver, 20)
        print("Iniciando sesión en Aranda...")
        wait.until(EC.presence_of_element_located((By.ID, "txtUserName")))
        driver.find_element(By.ID, "txtUserName").send_keys(usuario)
        driver.find_element(By.ID, "txtPwd").send_keys(password)
        animar_clic(
            driver,
            driver.find_element(By.ID, "BtnOk"),
            "iniciar sesión",
        )

        wait.until(
            lambda browser: browser.current_url != URL_LOGIN
            or not browser.find_elements(By.ID, "BtnOk")
        )
        print("¡Inicio de sesión exitoso!")

        print(f"Navegando a {tipo_caso.lower()}...")
        abrir_modulo(driver, tipo_caso, cancel_event)

        todos_exitosos = True
        resumen = {
            "total": len(detalles),
            "completados": 0,
            "fallidos": 0,
            "cancelados": 0,
        }
        for indice, (ci, asunto) in enumerate(detalles):
            comprobar_cancelacion(cancel_event)
            if on_estado:
                on_estado(indice, False, "procesando")
            try:
                print(f"Procesando caso hijo {indice + 1}/{len(detalles)}: CI={ci}")
                ventana_lista = abrir_formulario_caso_hijo(
                    driver,
                    wait,
                    tipo_caso,
                    caso_id_buscado,
                    cancel_event,
                )
                completar_formulario_caso_hijo(driver, wait, ci, asunto, cancel_event)
                guardar_y_salir_caso_hijo(driver, wait, ventana_lista, cancel_event)
                comprobar_cancelacion(cancel_event)
                resumen["completados"] += 1
                if on_estado:
                    on_estado(indice, True, "completado")
            except AutomatizacionCancelada:
                logging.info("Automatización cancelada durante la fila %s.", indice + 1)
                todos_exitosos = False
                resumen["cancelados"] = len(detalles) - resumen["completados"]
                if on_estado:
                    on_estado(indice, False, "cancelado")
                break
            except (TimeoutException, WebDriverException, RuntimeError) as error:
                todos_exitosos = False
                resumen["fallidos"] += 1
                print(f"Falló el caso hijo {indice + 1}.")
                traceback.print_exc()
                logging.exception("Falló la fila %s (CI=%s).", indice + 1, ci)
                captura = CAPTURE_DIR / (
                    f"fila_{indice + 1}_{datetime.now():%Y%m%d_%H%M%S}.png"
                )
                try:
                    driver.save_screenshot(str(captura))
                    logging.info("Captura de fallo guardada en %s.", captura)
                except WebDriverException:
                    logging.exception("No se pudo guardar captura de la fila %s.", indice + 1)
                if on_estado:
                    on_estado(indice, False, "fallido")
                try:
                    comprobar_cancelacion(cancel_event)
                    volver_a_ventana_lista(driver)
                    abrir_modulo(driver, tipo_caso, cancel_event)
                except (TimeoutException, WebDriverException):
                    print("No se pudo recuperar la vista del caso padre.")

        logging.info(
            "Resumen: %s de %s completados, %s fallidos, %s cancelados.",
            resumen["completados"],
            resumen["total"],
            resumen["fallidos"],
            resumen["cancelados"],
        )
        if on_finalizar:
            on_finalizar(todos_exitosos, resumen)
        if todos_exitosos:
            # Todo salió bien: el navegador se cierra solo en el finally.
            print("Todos los registros se crearon. Cerrando el navegador...")
        else:
            # Quedó algo por revisar: la ventana sigue abierta hasta que se
            # confirme en la terminal, igual que antes.
            input("Presiona Enter en la terminal para cerrar el navegador...")

    except AutomatizacionCancelada:
        logging.info("Automatización cancelada por el usuario.")
        if on_finalizar:
            on_finalizar(False)
    except TimeoutException:
        print("Ocurrió un error de tiempo de espera al localizar algún elemento.")
        traceback.print_exc()
        if on_finalizar:
            on_finalizar(False)
        input("El navegador permanecerá abierto para revisar el error. Presiona Enter para cerrarlo...")
    except WebDriverException:
        print("Selenium no pudo continuar la navegación.")
        print(f"URL actual: {driver.current_url}")
        print(f"Ventanas abiertas: {len(driver.window_handles)}")
        traceback.print_exc()
        if on_finalizar:
            on_finalizar(False)
        input("El navegador permanecerá abierto para revisar el error. Presiona Enter para cerrarlo...")
    finally:
        driver.quit()
        shutil.rmtree(perfil_temporal, ignore_errors=True)
        print("Perfil temporal de Chrome eliminado.")


def iniciar_automatizacion(
    tipo_caso: str,
    caso_id_buscado: str,
    detalles: list[tuple[str, str]],
    credenciales: tuple[str, str],
    cancel_event: threading.Event,
    on_finalizar: Callable[..., None] | None = None,
    on_estado: Callable[[int, bool, str], None] | None = None,
) -> None:
    hilo = threading.Thread(
        target=automatizar_caso_hijo,
        args=(
            tipo_caso,
            caso_id_buscado,
            detalles,
            credenciales,
            cancel_event,
            on_finalizar,
            on_estado,
        ),
        name="automatizacion-caso-hijo",
        daemon=False,
    )
    hilo.start()


def main():
    # La autenticación ocurre antes de abrir la UI: si falla o se cancela,
    # el programa termina sin exponer la interfaz ni crear el navegador.
    resultado = solicitar_y_validar_credenciales()
    if resultado is None:
        print("Inicio de sesión cancelado. La aplicación se cerrará.")
        return

    # Se guarda en una lista para poder limpiar la referencia en el finally
    # sin reasignar la variable que el lambda captura como closure.
    credenciales = [resultado]
    del resultado

    def _on_continuar(tipo, caso, detalles, cancel_event, on_fin, on_estado):
        iniciar_automatizacion(
            tipo,
            caso,
            detalles,
            credenciales[0],
            cancel_event,
            on_fin,
            on_estado,
        )

    try:
        seleccionar_caso_padre(on_continuar=_on_continuar)
    finally:
        credenciales.clear()


if __name__ == "__main__":
    main()
