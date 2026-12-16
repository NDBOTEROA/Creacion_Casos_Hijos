import os
import shutil
import sys
import tempfile
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Callable

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from recursos import VERSION, configurar_salida_consola, ruta_datos, ruta_recurso
from ui import seleccionar_caso_padre
from credenciales import solicitar_y_validar_credenciales
from errores import describir_error
from registro_ejecucion import iniciar_registro_ejecucion
from validaciones import validar_lote
from ventanas import argumentos_ventana_chrome, ubicar_driver_en_zona
from browser import (
    cancelar_confirmaciones,
    abrir_modulo,
    abrir_formulario_caso_hijo,
    completar_formulario_caso_hijo,
    guardar_y_salir_caso_hijo,
    animar_clic,
    AutomatizacionCancelada,
    comprobar_cancelacion,
    sesion_expirada,
    volver_a_ventana_lista,
    xpath_celda_caso,
    xpath_fila_caso,
)

URL_LOGIN = "https://aranda.spapps.eafit.edu.co/ASDK/Login.aspx"
LOG_DIR = ruta_datos("logs")
CAPTURE_DIR = LOG_DIR / "captures"
try:
    CAPTURE_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    # Sin permisos de escritura la aplicación sigue funcionando sin capturas.
    pass
MODO_DIAGNOSTICO = os.getenv("ARANDA_MODO_DIAGNOSTICO", "").strip().lower() in {
    "1",
    "true",
    "si",
    "sí",
}


def crear_driver() -> tuple[webdriver.Chrome, str]:
    """Crea un Chrome con perfil temporal limpio; devuelve (driver, ruta_perfil)."""
    # Usar siempre el Chrome instalado y actualizado del equipo: Selenium
    # Manager solo descarga el controlador compatible, nunca un navegador.
    os.environ["SE_AVOID_BROWSER_DOWNLOAD"] = "true"
    os.environ.setdefault("SE_AVOID_STATS", "true")
    perfil_temporal = tempfile.mkdtemp(prefix="aranda_chrome_")
    opciones = Options()
    opciones.add_argument(f"--user-data-dir={perfil_temporal}")
    opciones.add_argument("--no-first-run")
    opciones.add_argument("--no-default-browser-check")
    opciones.add_argument("--disable-extensions")
    opciones.add_argument("--disable-default-apps")
    opciones.add_argument("--disable-notifications")
    opciones.add_argument("--disable-search-engine-choice-screen")
    opciones.add_experimental_option("excludeSwitches", ["enable-automation"])
    opciones.add_experimental_option("useAutomationExtension", False)
    for argumento in argumentos_ventana_chrome("izquierda"):
        opciones.add_argument(argumento)
    try:
        driver = webdriver.Chrome(options=opciones)
    except Exception as error:
        shutil.rmtree(perfil_temporal, ignore_errors=True)
        if isinstance(error, WebDriverException):
            raise RuntimeError(
                "No se pudo iniciar Google Chrome (o Chromium). Verifica que esté "
                "instalado y actualizado, y que el equipo tenga conexión para "
                "preparar el controlador del navegador."
            ) from error
        raise
    ubicar_driver_en_zona(driver, "izquierda")
    return driver, perfil_temporal


def _calcular_exito(resumen: dict[str, object]) -> bool:
    """Indica si el lote terminó con todos los registros completados."""
    return (
        int(resumen.get("total", 0) or 0) > 0
        and resumen.get("completados") == resumen.get("total")
        and resumen.get("fallidos", 0) == 0
        and resumen.get("cancelados", 0) == 0
        and resumen.get("pendientes", 0) == 0
        and "error" not in resumen
    )


def _entero_entorno(
    variable: str,
    defecto: int,
    minimo: int,
    maximo: int,
) -> int:
    """Lee un entero del entorno con límites, sin romper si viene mal escrito."""
    try:
        valor = int(os.getenv(variable, "").strip())
    except (TypeError, ValueError):
        return defecto
    return max(minimo, min(maximo, valor))


def espera_reintento(
    intento: int,
    base: float = 2.0,
    maximo: float = 20.0,
) -> float:
    """Espera progresiva entre reintentos: 2 s, 4 s, 8 s… hasta un tope."""
    if intento <= 0:
        return 0.0
    return min(maximo, max(0.0, base) * (2 ** (intento - 1)))


def _espera_base_reintento() -> float:
    try:
        return max(
            0.5,
            min(30.0, float(os.getenv("AUTOCASE_ESPERA_REINTENTO", "2"))),
        )
    except ValueError:
        return 2.0


def _esperar_si_pausado(
    pausa_event: threading.Event | None,
    cancel_event: threading.Event | None,
    informar: Callable[[str], None] | None = None,
) -> None:
    """Bloquea el hilo de trabajo mientras el lote esté en pausa."""
    if pausa_event is None:
        return
    avisado = False
    while pausa_event.is_set():
        comprobar_cancelacion(cancel_event)
        if not avisado:
            avisado = True
            if informar:
                informar("Lote en pausa. Pulsa Reanudar para continuar.")
        time.sleep(0.2)
    if avisado and informar:
        informar("Reanudando el lote")


def _esperar_reintento(
    segundos: float,
    cancel_event: threading.Event | None,
    pausa_event: threading.Event | None = None,
    informar: Callable[[str], None] | None = None,
) -> None:
    """Espera entre reintentos sin ignorar la cancelación ni la pausa."""
    restante = max(0.0, segundos)
    while restante > 0:
        comprobar_cancelacion(cancel_event)
        _esperar_si_pausado(pausa_event, cancel_event, informar)
        paso = min(0.2, restante)
        time.sleep(paso)
        restante -= paso


def _iniciar_sesion(
    driver: webdriver.Chrome,
    wait: WebDriverWait,
    credenciales: tuple[str, str],
    cancel_event: threading.Event | None = None,
) -> None:
    """Inicia sesión en Aranda con las credenciales que solo viven en memoria."""
    usuario, password = credenciales
    comprobar_cancelacion(cancel_event)
    driver.get(URL_LOGIN)
    wait.until(EC.presence_of_element_located((By.ID, "txtUserName")))
    driver.find_element(By.ID, "txtUserName").send_keys(usuario)
    driver.find_element(By.ID, "txtPwd").send_keys(password)
    animar_clic(
        driver,
        driver.find_element(By.ID, "BtnOk"),
        "iniciar sesión",
        cancel_event,
    )
    wait.until(
        lambda browser: browser.current_url != URL_LOGIN
        or not browser.find_elements(By.ID, "BtnOk")
    )
    print("¡Inicio de sesión exitoso!")


def _asegurar_sesion(
    driver: webdriver.Chrome,
    wait: WebDriverWait,
    tipo_caso: str,
    caso_id_buscado: str,
    credenciales: tuple[str, str],
    cancel_event: threading.Event | None,
    informar: Callable[[str], None] | None = None,
) -> str:
    """Renueva la sesión si expiró y deja el listado del caso padre listo."""
    if not sesion_expirada(driver):
        return driver.current_window_handle
    if informar:
        informar("La sesión de Aranda expiró. Iniciando sesión de nuevo…")
    _iniciar_sesion(driver, wait, credenciales, cancel_event)
    abrir_modulo(driver, tipo_caso, cancel_event)
    wait.until(
        EC.presence_of_element_located(
            (By.XPATH, xpath_fila_caso(caso_id_buscado))
        )
    )
    return driver.current_window_handle


def _recuperar_tras_error(
    driver: webdriver.Chrome,
    wait: WebDriverWait,
    tipo_caso: str,
    caso_id_buscado: str,
    credenciales: tuple[str, str],
    ventana_lista: str | None,
    cancel_event: threading.Event | None,
    informar: Callable[[str], None] | None = None,
) -> str | None:
    """Vuelve al listado; si la sesión se perdió, inicia sesión otra vez."""
    try:
        comprobar_cancelacion(cancel_event)
        volver_a_ventana_lista(driver, ventana_lista)
        abrir_modulo(driver, tipo_caso, cancel_event)
        wait.until(
            EC.presence_of_element_located(
                (By.XPATH, xpath_fila_caso(caso_id_buscado))
            )
        )
        return driver.current_window_handle
    except AutomatizacionCancelada:
        raise
    except (TimeoutException, WebDriverException, RuntimeError):
        pass

    try:
        if informar:
            informar("Se perdió la sesión de Aranda. Iniciando sesión de nuevo…")
        _iniciar_sesion(driver, wait, credenciales, cancel_event)
        abrir_modulo(driver, tipo_caso, cancel_event)
        wait.until(
            EC.presence_of_element_located(
                (By.XPATH, xpath_fila_caso(caso_id_buscado))
            )
        )
        return driver.current_window_handle
    except AutomatizacionCancelada:
        raise
    except (TimeoutException, WebDriverException, RuntimeError):
        return None


def _guardar_captura(
    driver: webdriver.Chrome,
    logger,
    indice: int,
    intento: int,
) -> None:
    """Guarda una captura del fallo sin interrumpir el lote si no se puede."""
    captura = CAPTURE_DIR / (
        f"fila_{indice + 1}_intento_{intento}_"
        f"{datetime.now():%Y%m%d_%H%M%S_%f}.png"
    )
    try:
        CAPTURE_DIR.mkdir(parents=True, exist_ok=True)
        driver.save_screenshot(str(captura))
        logger.info("Captura de fallo guardada en %s.", captura)
    except (WebDriverException, OSError):
        logger.exception(
            "No se pudo guardar captura de la fila %s.", indice + 1
        )


def automatizar_caso_hijo(
    tipo_caso: str,
    caso_id_buscado: str,
    detalles: list[tuple[str, str]],
    credenciales: tuple[str, str],
    cancel_event: threading.Event,
    on_finalizar: Callable[..., None] | None = None,
    on_estado: Callable[[int, bool, str], None] | None = None,
    on_progreso: Callable[[str], None] | None = None,
    indices_origen: list[int] | None = None,
    pausa_event: threading.Event | None = None,
) -> None:
    print(
        f"Selección confirmada: tipo={tipo_caso}, caso padre={caso_id_buscado}, "
        f"filas={len(detalles)}"
    )
    # Credenciales ya verificadas contra el dominio; solo viven en memoria.
    registro = iniciar_registro_ejecucion()
    logger = registro.logger
    inicio_lote = time.monotonic()
    driver: webdriver.Chrome | None = None
    perfil_temporal: str | None = None
    estados = ["pendiente"] * len(detalles)
    if indices_origen is None or len(indices_origen) != len(detalles):
        indices_origen = list(range(len(detalles)))
    resumen: dict[str, object] = {
        "total": len(detalles),
        "completados": 0,
        "fallidos": 0,
        "cancelados": 0,
        "pendientes": len(detalles),
    }
    ventana_lista: str | None = None
    max_intentos = _entero_entorno("AUTOCASE_REINTENTOS", 3, 1, 5)
    base_reintento = _espera_base_reintento()
    etapa_actual = "preparar"

    def actualizar_resumen() -> None:
        resumen["completados"] = estados.count("completado")
        resumen["fallidos"] = estados.count("fallido")
        resumen["cancelados"] = estados.count("cancelado")
        resumen["pendientes"] = estados.count("pendiente")

    def notificar_estado(indice: int, estado: str) -> None:
        estados[indice] = estado
        actualizar_resumen()
        if on_estado:
            on_estado(indices_origen[indice], estado == "completado", estado)

    def informar_progreso(accion: str) -> None:
        if on_progreso:
            on_progreso(accion)

    try:
        errores = validar_lote(tipo_caso, caso_id_buscado, detalles)
        if errores:
            resumen["error"] = "Lote inválido: " + " ".join(errores)
            logger.error("Lote rechazado antes de abrir Chrome: %s", " ".join(errores))
            return

        driver, perfil_temporal = crear_driver()
        comprobar_cancelacion(cancel_event)
        wait = WebDriverWait(driver, 20)
        print("Iniciando sesión en Aranda...")
        etapa_actual = "abrir"
        _iniciar_sesion(driver, wait, credenciales, cancel_event)
        print(f"Navegando a {tipo_caso.lower()}...")
        abrir_modulo(driver, tipo_caso, cancel_event)
        ventana_lista = driver.current_window_handle

        for indice, (ci, asunto) in enumerate(detalles):
            try:
                _esperar_si_pausado(pausa_event, cancel_event, informar_progreso)
                comprobar_cancelacion(cancel_event)
                notificar_estado(indice, "procesando")
                informar_progreso(
                    f"Guardando caso hijo {indice + 1} de {len(detalles)}"
                )
                print(f"Procesando caso hijo {indice + 1}/{len(detalles)}: CI={ci}")
                intento = 1
                while True:
                    etapa_actual = "abrir"
                    try:
                        ventana_lista = _asegurar_sesion(
                            driver,
                            wait,
                            tipo_caso,
                            caso_id_buscado,
                            credenciales,
                            cancel_event,
                            informar_progreso,
                        )
                        ventana_lista = abrir_formulario_caso_hijo(
                            driver,
                            wait,
                            tipo_caso,
                            caso_id_buscado,
                            cancel_event,
                        )
                        # Si Aranda abrió una ventana nueva para el formulario,
                        # también se ubica en la mitad izquierda (salvo que
                        # esté minimizada).
                        ubicar_driver_en_zona(driver, "izquierda")
                        etapa_actual = "completar"
                        completar_formulario_caso_hijo(
                            driver, wait, ci, asunto, cancel_event
                        )
                        etapa_actual = "guardar"
                        guardar_y_salir_caso_hijo(
                            driver, wait, ventana_lista, cancel_event
                        )
                        notificar_estado(indice, "completado")
                        break
                    except AutomatizacionCancelada:
                        raise
                    except (
                        TimeoutException,
                        WebDriverException,
                        RuntimeError,
                    ) as error:
                        print(
                            f"Falló el caso hijo {indice + 1} "
                            f"(intento {intento})."
                        )
                        traceback.print_exc()
                        logger.exception(
                            "Falló la fila %s en la etapa %s (intento %s).",
                            indice + 1,
                            etapa_actual,
                            intento,
                        )
                        _guardar_captura(driver, logger, indice, intento)
                        mensaje = describir_error(error, etapa_actual)

                        # Si el error ocurre al guardar, el caso pudo quedar
                        # creado: no se reintenta solo para evitar duplicados.
                        sin_reintento = (
                            etapa_actual == "guardar"
                            or intento >= max_intentos
                        )
                        if sin_reintento:
                            notificar_estado(indice, "fallido")
                            informar_progreso(
                                f"Fila {indice + 1}: {mensaje}"
                            )
                            ventana_lista = _recuperar_tras_error(
                                driver,
                                wait,
                                tipo_caso,
                                caso_id_buscado,
                                credenciales,
                                ventana_lista,
                                cancel_event,
                                informar_progreso,
                            )
                            if ventana_lista is None:
                                raise WebDriverException(
                                    "No se pudo recuperar la sesión de Aranda "
                                    "ni confirmar el caso padre en el listado."
                                ) from error
                            break

                        espera = espera_reintento(intento, base_reintento)
                        informar_progreso(
                            f"Reintentando la fila {indice + 1} en "
                            f"{espera:.0f} s: {mensaje}"
                        )
                        logger.info(
                            "Reintentando la fila %s en %.1f s tras fallar en "
                            "la etapa %s.",
                            indice + 1,
                            espera,
                            etapa_actual,
                        )
                        _esperar_reintento(
                            espera,
                            cancel_event,
                            pausa_event,
                            informar_progreso,
                        )
                        ventana_lista = _recuperar_tras_error(
                            driver,
                            wait,
                            tipo_caso,
                            caso_id_buscado,
                            credenciales,
                            ventana_lista,
                            cancel_event,
                            informar_progreso,
                        )
                        if ventana_lista is None:
                            raise WebDriverException(
                                "No se pudo recuperar la sesión de Aranda ni "
                                "confirmar el caso padre en el listado."
                            ) from error
                        intento += 1
            except AutomatizacionCancelada:
                logger.info("Automatización cancelada durante la fila %s.", indice + 1)
                resumen["cancelada_por_usuario"] = True
                notificar_estado(indice, "cancelado")
                break

        actualizar_resumen()
        if _calcular_exito(resumen):
            print("Todos los registros se crearon. Cerrando el navegador...")

    except AutomatizacionCancelada:
        logger.info("Automatización cancelada por el usuario.")
        resumen["cancelada_por_usuario"] = True
    except TimeoutException as error:
        print("Ocurrió un error de tiempo de espera al localizar algún elemento.")
        traceback.print_exc()
        logger.exception("Se agotó el tiempo de espera durante la automatización.")
        resumen["error"] = describir_error(error, etapa_actual)
    except WebDriverException as error:
        print("Selenium no pudo continuar la navegación.")
        if driver is not None:
            try:
                print(f"URL actual: {driver.current_url}")
                print(f"Ventanas abiertas: {len(driver.window_handles)}")
            except WebDriverException:
                pass
        traceback.print_exc()
        logger.exception("Selenium no pudo continuar la navegación.")
        resumen["error"] = describir_error(error, etapa_actual)
    except Exception as error:
        traceback.print_exc()
        logger.exception("Error inesperado durante la automatización.")
        resumen["error"] = describir_error(error, etapa_actual)
    finally:
        try:
            for indice, estado in enumerate(estados):
                if estado == "procesando":
                    notificar_estado(indice, "pendiente")
            actualizar_resumen()
            resumen["duracion_segundos"] = round(time.monotonic() - inicio_lote, 1)
            todos_exitosos = _calcular_exito(resumen)
            logger.info(
                "Resumen: total=%s, completados=%s, fallidos=%s, "
                "cancelados=%s, pendientes=%s, duración=%.1fs.",
                resumen["total"],
                resumen["completados"],
                resumen["fallidos"],
                resumen["cancelados"],
                resumen["pendientes"],
                resumen["duracion_segundos"],
            )
            try:
                registro.guardar_resumen(resumen, caso_id_buscado, tipo_caso)
            except OSError:
                logger.exception("No se pudo guardar el resumen de ejecución.")
            if on_finalizar:
                on_finalizar(todos_exitosos, resumen)
            if MODO_DIAGNOSTICO and not todos_exitosos and driver is not None:
                try:
                    input("Modo diagnóstico: presiona Enter para cerrar Chrome...")
                except (EOFError, OSError, RuntimeError):
                    # Sin consola (ejecutable empaquetado) no hay dónde esperar.
                    pass
        finally:
            try:
                if driver is not None:
                    try:
                        driver.quit()
                    except WebDriverException:
                        logger.exception("El navegador ya no estaba disponible al cerrar.")
            finally:
                if perfil_temporal:
                    shutil.rmtree(perfil_temporal, ignore_errors=True)
                print("Perfil temporal de Chrome eliminado.")
                registro.cerrar()


def iniciar_automatizacion(
    tipo_caso: str,
    caso_id_buscado: str,
    detalles: list[tuple[str, str]],
    credenciales: tuple[str, str],
    cancel_event: threading.Event,
    on_finalizar: Callable[..., None] | None = None,
    on_estado: Callable[[int, bool, str], None] | None = None,
    on_progreso: Callable[[str], None] | None = None,
    indices_origen: list[int] | None = None,
    pausa_event: threading.Event | None = None,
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
            on_progreso,
            indices_origen,
            pausa_event,
        ),
        name="automatizacion-caso-hijo",
        daemon=False,
    )
    hilo.start()


def main():
    # En el .exe sin consola no existe stdout: se redirige antes de nada para
    # que ningún `print` ni traza se pierda (ni rompa la ejecución).
    configurar_salida_consola()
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

    def _on_continuar(
        tipo,
        caso,
        detalles,
        cancel_event,
        on_fin,
        on_estado,
        on_progreso,
        indices_origen=None,
        pausa_event=None,
    ):
        iniciar_automatizacion(
            tipo,
            caso,
            detalles,
            credenciales[0],
            cancel_event,
            on_fin,
            on_estado,
            on_progreso,
            indices_origen,
            pausa_event,
        )

    try:
        seleccionar_caso_padre(on_continuar=_on_continuar)
    finally:
        credenciales.clear()


def _candidatos_selenium_manager() -> list[tuple[str, str]]:
    """Carpetas posibles de selenium-manager según plataforma y versión."""
    if sys.platform.startswith("win"):
        return [("windows", "selenium-manager.exe")]
    if sys.platform == "darwin":
        return [("macos", "selenium-manager"), ("mac", "selenium-manager")]
    import platform

    maquina = platform.machine().lower()
    moderna = (
        "linux-arm64"
        if maquina in ("aarch64", "arm64")
        else "linux-x86_64"
    )
    return [(moderna, "selenium-manager"), ("linux", "selenium-manager")]


def _carpeta_selenium_manager() -> tuple[str, str]:
    """Devuelve (carpeta de plataforma, nombre) del selenium-manager empaquetado."""
    return _candidatos_selenium_manager()[0]


def _ruta_selenium_manager() -> Path:
    import selenium

    candidatos = _candidatos_selenium_manager()
    base_empaquetada = ruta_recurso("selenium", "webdriver", "common")
    for carpeta, nombre in candidatos:
        ruta = base_empaquetada / carpeta / nombre
        if ruta.exists():
            return ruta
    base_instalada = Path(selenium.__file__).parent / "webdriver" / "common"
    for carpeta, nombre in candidatos:
        ruta = base_instalada / carpeta / nombre
        if ruta.exists():
            return ruta
    carpeta, nombre = candidatos[0]
    return base_instalada / carpeta / nombre


def _mostrar_error_critico(titulo: str, mensaje: str) -> None:
    """Muestra un aviso de error grave con la API disponible en cada sistema."""
    if os.name == "nt":
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, mensaje, titulo, 0x10 | 0x10000)
            return
        except Exception:
            pass
    try:
        import tkinter as tk
        from tkinter import messagebox

        raiz = tk.Tk()
        raiz.withdraw()
        try:
            messagebox.showerror(titulo, mensaje)
        finally:
            raiz.destroy()
    except Exception:
        print(f"{titulo}: {mensaje}", file=sys.stderr)


def autoprueba() -> int:
    """Comprueba que el programa (o el .exe) encuentra todos sus recursos.

    Se invoca con `AutoCase.exe --autoprueba`; no abre Aranda ni pide
    credenciales. Deja el resultado en `logs/autoprueba.log` y devuelve 0 si
    todo está correcto.
    """
    import subprocess
    import tkinter as tk

    from PIL import Image

    from recursos import directorio_datos, esta_empaquetado
    from ui import _aplicar_icono

    lineas: list[str] = [
        f"Autoprueba {datetime.now():%Y-%m-%d %H:%M:%S}",
        f"Versión: {VERSION}",
        f"Empaquetado: {esta_empaquetado()}",
        f"Carpeta de datos: {directorio_datos()}",
    ]
    fallos = 0

    def comprobar(nombre: str, accion: Callable[[], str]) -> None:
        nonlocal fallos
        try:
            lineas.append(f"[OK] {nombre}: {accion()}")
        except Exception as error:
            fallos += 1
            lineas.append(f"[FALLA] {nombre}: {error!r}")

    for imagen in (
        "logo.jpg",
        "cargar.png",
        "xlsx.png",
        "requerimiento.png",
        "incidente.png",
        "cargando.gif",
        "icon.ico",
        "icon.png",
    ):
        comprobar(
            f"imagen {imagen}",
            lambda imagen=imagen: str(Image.open(ruta_recurso("images", imagen)).size),
        )

    comprobar(
        "selenium-manager",
        lambda: subprocess.run(
            [str(_ruta_selenium_manager()), "--version"],
            capture_output=True,
            text=True,
            timeout=30,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout.strip()
        or "sin salida",
    )

    def probar_interfaz() -> str:
        ventana = tk.Tk()
        try:
            ventana.withdraw()
            _aplicar_icono(ventana)
            imagen = tk.PhotoImage(file=str(ruta_recurso("images", "requerimiento.png")))
            return f"Tk {ventana.tk.call('info', 'patchlevel')}, icono {imagen.width()}px"
        finally:
            ventana.destroy()

    comprobar("interfaz Tk", probar_interfaz)

    def probar_registro() -> str:
        registro = iniciar_registro_ejecucion()
        try:
            registro.logger.info("Autoprueba del ejecutable.")
            return str(registro.ruta_log)
        finally:
            registro.cerrar()

    comprobar("escritura de logs", probar_registro)

    def probar_plantilla_excel() -> str:
        from openpyxl import load_workbook

        from excel_io import crear_plantilla, leer_casos_desde_excel

        with tempfile.TemporaryDirectory(prefix="autocase_autoprueba_") as temporal:
            ruta = Path(temporal) / "plantilla.xlsx"
            crear_plantilla(ruta)
            libro = load_workbook(ruta)
            try:
                hoja = libro["Datos"]
                hoja["A4"] = "74022"
                hoja["B4"] = "Asunto de autoprueba"
                libro.save(ruta)
            finally:
                libro.close()
            caso_padre, casos = leer_casos_desde_excel(ruta)
            esperado = [("74022", "Asunto de autoprueba")]
            if caso_padre or casos != esperado:
                raise ValueError(f"Lectura inesperada: {caso_padre!r}, {casos!r}")
            return f"plantilla creada y leída ({len(casos)} registro)"

    comprobar("plantilla Excel", probar_plantilla_excel)

    lineas.append("RESULTADO: " + ("OK" if fallos == 0 else f"{fallos} falla(s)"))
    informe = "\n".join(lineas)
    print(informe)
    try:
        destino = ruta_datos("logs") / "autoprueba.log"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(informe, encoding="utf-8")
    except OSError:
        pass
    return 1 if fallos else 0


def _ejecutar() -> None:
    """Punto de entrada del ejecutable: ningún error queda sin explicación."""
    try:
        if "--autoprueba" in sys.argv[1:]:
            configurar_salida_consola()
            raise SystemExit(autoprueba())
        main()
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        detalle = traceback.format_exc()
        try:
            destino = ruta_datos("logs") / "error_inicio.log"
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(detalle, encoding="utf-8")
            ubicacion = f"\n\nDetalle guardado en:\n{destino}"
        except OSError:
            ubicacion = ""
        _mostrar_error_critico(
            "AutoCase",
            "La aplicación no pudo continuar."
            f"\n\n{detalle.strip().splitlines()[-1]}{ubicacion}",
        )
        raise SystemExit(1)


if __name__ == "__main__":
    _ejecutar()
