import os
import time
import threading

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.common.exceptions import (
    NoAlertPresentException,
    NoSuchWindowException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains


class AutomatizacionCancelada(Exception):
    """Indica que el usuario solicitó detener la automatización."""


def comprobar_cancelacion(cancel_event: threading.Event | None) -> None:
    if cancel_event is not None and cancel_event.is_set():
        raise AutomatizacionCancelada("La automatización fue cancelada por el usuario.")


def _segundos_espera(variable: str, defecto: float) -> float:
    """Lee una espera configurable desde el entorno, con límites seguros."""
    valor = os.getenv(variable, "").strip()
    if not valor:
        return defecto
    try:
        segundos = float(valor)
    except ValueError:
        return defecto
    return max(0.0, min(segundos, 120.0))


def _esperar(
    segundos: float,
    cancel_event: threading.Event | None = None,
) -> None:
    """Espera de forma cancelable, sin bloquear el aviso de detención."""
    fin = time.monotonic() + max(0.0, segundos)
    while True:
        comprobar_cancelacion(cancel_event)
        restante = fin - time.monotonic()
        if restante <= 0:
            return
        time.sleep(min(0.2, restante))


_JS_PUNTO_CLIC = r"""
const elemento = arguments[0];
const descripcion = arguments[1] || 'elemento';
if (!elemento) {
    return null;
}
elemento.scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'});
const rect = elemento.getBoundingClientRect();
const ancho = window.innerWidth || document.documentElement.clientWidth;
const alto = window.innerHeight || document.documentElement.clientHeight;
const left = Math.max(0, rect.left);
const right = Math.min(ancho, rect.right);
const top = Math.max(0, rect.top);
const bottom = Math.min(alto, rect.bottom);
if (right - left < 2 || bottom - top < 2) {
    return null;
}
const acepta = (hit) => (
    hit && (
        hit === elemento ||
        elemento.contains(hit) ||
        hit.contains(elemento)
    )
);
// Se prueba el centro y varios puntos interiores visibles para evitar
// encabezados fijos, menús superpuestos o bordes fuera del viewport.
const candidatos = [
    [0.5, 0.5], [0.5, 0.35], [0.5, 0.65], [0.25, 0.5], [0.75, 0.5],
    [0.5, 0.2], [0.5, 0.8], [0.2, 0.3], [0.8, 0.3], [0.2, 0.7], [0.8, 0.7],
];
for (const [fx, fy] of candidatos) {
    const px = left + (right - left) * fx;
    const py = top + (bottom - top) * fy;
    const hit = document.elementFromPoint(px, py);
    if (acepta(hit)) {
        const centerX = rect.left + rect.width / 2;
        const centerY = rect.top + rect.height / 2;
        return {
            x: px,
            y: py,
            dx: px - centerX,
            dy: py - centerY,
            descripcion: descripcion,
        };
    }
}
return null;
"""

_JS_ANIMAR_CURSOR = r"""
const punto = arguments[0];
const descripcion = arguments[1];
const conAnillo = arguments[2];
const finalizar = arguments[arguments.length - 1];
let cursor = document.getElementById('cursor-falso-aranda');
let anillo = document.getElementById('anillo-clic-aranda');
if (!cursor) {
    cursor = document.createElement('div');
    cursor.id = 'cursor-falso-aranda';
    cursor.innerHTML = `
        <svg width="30" height="38" viewBox="0 0 30 38">
            <path d="M3 2 L4 31 L11 24 L17 36 L22 34 L16 22 L27 22 Z"
                  fill="#000" stroke="#fff" stroke-width="2"
                  stroke-linejoin="round"/>
        </svg>`;
    Object.assign(cursor.style, {
        position: 'fixed', width: '30px', height: '38px',
        zIndex: '2147483646', pointerEvents: 'none', opacity: '0',
        transform: 'translate(-2px, -2px) scale(.9)',
        transition: 'left .26s ease, top .26s ease, opacity .2s ease, transform .12s ease',
        filter: 'drop-shadow(1px 2px 2px rgba(0,0,0,.5))'
    });
    document.body.appendChild(cursor);
}
if (!anillo) {
    anillo = document.createElement('div');
    anillo.id = 'anillo-clic-aranda';
    Object.assign(anillo.style, {
        position: 'fixed', width: '22px', height: '22px',
        border: '3px solid #f5846f', borderRadius: '50%',
        zIndex: '2147483645', pointerEvents: 'none', opacity: '0',
        transform: 'translate(-50%, -50%) scale(.45)',
        transition: 'transform .28s ease, opacity .28s ease'
    });
    document.body.appendChild(anillo);
}
cursor.style.left = `${punto.x}px`;
cursor.style.top = `${punto.y}px`;
cursor.style.opacity = '1';
cursor.style.transform = 'translate(-2px, -2px) scale(.9)';
anillo.style.opacity = '0';
anillo.style.left = `${punto.x}px`;
anillo.style.top = `${punto.y}px`;
window.setTimeout(() => {
    if (conAnillo) {
        cursor.style.transform = 'translate(-2px, -2px) scale(.72)';
        anillo.style.opacity = '1';
        anillo.style.transform = 'translate(-50%, -50%) scale(1.5)';
        window.setTimeout(() => {
            console.debug(`Clic animado en: ${descripcion}`);
            finalizar();
        }, 120);
    } else {
        console.debug(`Cursor preparado para: ${descripcion}`);
        finalizar();
    }
}, 260);
"""

_JS_REUBICAR_CURSOR = r"""
const punto = arguments[0];
const cursor = document.getElementById('cursor-falso-aranda');
const anillo = document.getElementById('anillo-clic-aranda');
if (cursor) {
    cursor.style.transition = 'none';
    cursor.style.left = `${punto.x}px`;
    cursor.style.top = `${punto.y}px`;
    cursor.style.opacity = '1';
    cursor.style.transform = 'translate(-2px, -2px) scale(.72)';
    window.requestAnimationFrame(() => {
        cursor.style.transition = 'left .26s ease, top .26s ease, opacity .2s ease, transform .12s ease';
    });
}
if (anillo) {
    anillo.style.transition = 'none';
    anillo.style.left = `${punto.x}px`;
    anillo.style.top = `${punto.y}px`;
    anillo.style.opacity = '1';
    anillo.style.transform = 'translate(-50%, -50%) scale(1.5)';
    window.requestAnimationFrame(() => {
        anillo.style.transition = 'transform .28s ease, opacity .28s ease';
    });
}
"""


def _desplazamiento_clic(punto: dict) -> tuple[int, int]:
    """Devuelve el desplazamiento entero desde el centro del elemento."""
    return (
        round(float(punto.get("dx", 0) or 0)),
        round(float(punto.get("dy", 0) or 0)),
    )


def _resolver_punto_clic(
    driver: webdriver.Chrome,
    elemento,
    descripcion: str = "elemento",
    espera: float = 2.0,
    cancel_event: threading.Event | None = None,
) -> dict:
    """Encuentra un punto visible del elemento que realmente recibe el clic."""
    fin = time.monotonic() + max(0.0, espera)
    ultimo_error: Exception | None = None
    while True:
        comprobar_cancelacion(cancel_event)
        try:
            punto = driver.execute_script(
                _JS_PUNTO_CLIC, elemento, descripcion
            )
        except WebDriverException as error:
            ultimo_error = error
            punto = None
        if isinstance(punto, dict) and "x" in punto and "y" in punto:
            return punto
        if time.monotonic() >= fin:
            break
        _esperar(0.1, cancel_event)
    if ultimo_error is not None:
        raise WebDriverException(
            f"No se pudo preparar el clic sobre {descripcion}."
        ) from ultimo_error
    raise WebDriverException(
        f"No se encontró un punto visible y clicable para {descripcion}."
    )


def _animar_cursor(
    driver: webdriver.Chrome,
    punto: dict,
    descripcion: str,
    con_anillo: bool,
    cancel_event: threading.Event | None = None,
) -> None:
    comprobar_cancelacion(cancel_event)
    driver.execute_async_script(
        _JS_ANIMAR_CURSOR,
        punto,
        descripcion,
        bool(con_anillo),
    )
    comprobar_cancelacion(cancel_event)


def _reubicar_cursor(driver: webdriver.Chrome, punto: dict) -> None:
    try:
        driver.execute_script(_JS_REUBICAR_CURSOR, punto)
    except WebDriverException:
        pass


def _clic_con_mouse(
    driver: webdriver.Chrome,
    elemento,
    punto: dict,
    boton_derecho: bool = False,
) -> None:
    """Hace un clic real de WebDriver exactamente en el punto calculado."""
    dx, dy = _desplazamiento_clic(punto)
    if boton_derecho:
        try:
            ActionChains(driver).move_to_element_with_offset(
                elemento, dx, dy
            ).context_click().perform()
            return
        except WebDriverException:
            ActionChains(driver).move_to_element(elemento).context_click().perform()
            return
    try:
        ActionChains(driver).move_to_element_with_offset(
            elemento, dx, dy
        ).click().perform()
    except WebDriverException:
        try:
            elemento.click()
        except WebDriverException:
            driver.execute_script("arguments[0].click();", elemento)


def animar_clic(
    driver: webdriver.Chrome,
    elemento,
    descripcion: str = "elemento",
    cancel_event: threading.Event | None = None,
) -> None:
    """Muestra el cursor y hace clic en el punto visible correcto del elemento."""
    comprobar_cancelacion(cancel_event)
    punto = _resolver_punto_clic(
        driver, elemento, descripcion, cancel_event=cancel_event
    )
    _animar_cursor(driver, punto, descripcion, True, cancel_event)
    # El elemento pudo moverse durante la animación (dropdowns, scroll, etc.):
    # se recalcula el punto antes del clic para no pulsar otra zona.
    try:
        punto_final = _resolver_punto_clic(
            driver, elemento, descripcion, espera=0.8, cancel_event=cancel_event
        )
    except WebDriverException:
        punto_final = punto
    if (
        abs(float(punto_final["x"]) - float(punto["x"])) > 0.5
        or abs(float(punto_final["y"]) - float(punto["y"])) > 0.5
    ):
        _reubicar_cursor(driver, punto_final)
    _clic_con_mouse(driver, elemento, punto_final)


def animar_puntero(
    driver: webdriver.Chrome,
    elemento,
    descripcion: str = "elemento",
    cancel_event: threading.Event | None = None,
) -> dict:
    """Mueve el cursor visual al punto visible del elemento sin hacer clic."""
    comprobar_cancelacion(cancel_event)
    punto = _resolver_punto_clic(
        driver, elemento, descripcion, cancel_event=cancel_event
    )
    _animar_cursor(driver, punto, descripcion, False, cancel_event)
    return punto


def _normalizar_texto_opcion(texto: str) -> str:
    """Normaliza espacios y guiones para comparar textos de Kendo."""
    return " ".join(
        texto.replace("\xa0", " ").replace("–", "-").replace("—", "-").split()
    ).casefold()


def _opcion_corresponde_ci(elemento, ci: str) -> bool:
    """Comprueba el CI aunque el resultado incluya nombre u otros datos."""
    objetivo = _normalizar_texto_opcion(ci)
    texto = elemento.get_attribute("textContent") or elemento.text
    lineas = [_normalizar_texto_opcion(linea) for linea in texto.splitlines()]
    lineas = [linea for linea in lineas if linea]
    return any(
        linea == objetivo
        or linea.startswith(f"{objetivo} -")
        or linea.startswith(f"{objetivo}:")
        or linea.startswith(f"{objetivo} ")
        for linea in lineas
    )


def _contenedor_visible_kendo(driver: webdriver.Chrome, control):
    """Devuelve el contenedor visible de un DropDownList de Kendo.

    Kendo oculta el `<select>` original (`display: none`) y muestra un `span`
    con el valor y la flecha. Animar o hacer clic sobre el select oculto hace
    fallar la automatización; hay que usar el contenedor visible.
    """
    try:
        return driver.execute_script(
            """
            const control = arguments[0];
            if (!control) {
                return null;
            }
            const esVisible = (elemento) => {
                if (!elemento || !elemento.getBoundingClientRect) {
                    return false;
                }
                const rect = elemento.getBoundingClientRect();
                const estilo = window.getComputedStyle(elemento);
                return estilo.display !== 'none' &&
                    estilo.visibility !== 'hidden' &&
                    rect.width > 2 && rect.height > 2;
            };
            let actual = control;
            for (let i = 0; i < 8 && actual; i += 1, actual = actual.parentElement) {
                if (!esVisible(actual)) {
                    continue;
                }
                if (actual.classList.contains('k-dropdown') ||
                    actual.classList.contains('k-widget') ||
                    actual.classList.contains('k-dropdown-wrap') ||
                    actual.getAttribute('role') === 'listbox') {
                    return actual;
                }
            }
            return null;
            """,
            control,
        )
    except WebDriverException:
        return None


def _abrir_kendo(driver: webdriver.Chrome, control) -> None:
    """Abre por JavaScript el DropDownList de Kendo asociado al control."""
    driver.execute_script(
        """
        const elemento = arguments[0];
        const dropdown = $(elemento).data('kendoDropDownList');
        if (!dropdown) {
            throw new Error(`No se encontró el KendoDropDownList de ${elemento.id}.`);
        }
        dropdown.open();
        """,
        control,
    )


def cancelar_confirmaciones(
    driver: webdriver.Chrome,
    timeout: float | None = None,
    cancel_event: threading.Event | None = None,
) -> None:
    """Cancela todas las confirmaciones conocidas que aparezcan en secuencia."""
    if timeout is None:
        timeout = _segundos_espera("AUTOCASE_ESPERA_ALERTA", 10.0)
    textos_confirmacion = (
        "Desea asociar la solución del caso",
        "¿Desea aplicar el guion del Servicio?",
    )
    alertas_canceladas = 0

    try:
        WebDriverWait(driver, timeout).until(EC.alert_is_present())
        while True:
            comprobar_cancelacion(cancel_event)
            alerta = driver.switch_to.alert
            texto_alerta = alerta.text

            if not any(texto in texto_alerta for texto in textos_confirmacion):
                raise RuntimeError(f"Alerta inesperada: {texto_alerta}")

            # IMPORTANTE: mientras hay una alerta nativa abierta no se puede
            # ejecutar JavaScript ni animar el cursor. Hacerlo provoca que Chrome
            # descarte la alerta automáticamente y que el dismiss posterior falle.
            try:
                alerta.dismiss()
            except NoAlertPresentException:
                # La alerta ya se cerró; se considera cancelada igualmente.
                pass
            alertas_canceladas += 1
            try:
                WebDriverWait(driver, timeout).until_not(EC.alert_is_present())
            except TimeoutException:
                pass
            print(f"Alerta cancelada: {texto_alerta}")

            try:
                WebDriverWait(driver, 3).until(EC.alert_is_present())
            except TimeoutException:
                break
    except TimeoutException:
        print("No apareció ninguna confirmación.")

    print(f"Total de alertas canceladas: {alertas_canceladas}.")


def limpiar_datos_sesion(driver: webdriver.Chrome) -> None:
    """Elimina los datos del sitio antes de iniciar una sesión nueva."""
    driver.delete_all_cookies()
    driver.execute_script("window.localStorage.clear(); window.sessionStorage.clear();")


_JS_TAMANO_PAGINA_1000 = r"""
const selects = Array.from(
    document.querySelectorAll('select[data-role="dropdownlist"]')
);
const select = selects.find((candidato) => {
    const valores = Array.from(candidato.options || []).map((opcion) =>
        String(opcion.value || opcion.textContent || '').trim()
    );
    return valores.includes('1000') &&
        valores.some((valor) => ['10', '20', '50', '100'].includes(valor));
});
if (!select) {
    return 'sin-control';
}
const jq = window.jQuery || window.$;
let dropdown = null;
if (jq) {
    try {
        dropdown = jq(select).data('kendoDropDownList');
    } catch (error) {
        dropdown = null;
    }
}
const contenedor = select.closest('.k-dropdown') || select.parentElement;
const visible = contenedor ? contenedor.querySelector('.k-input') : null;
let valor = dropdown ? String(dropdown.value()) : String(select.value || '');
let texto = visible ? visible.textContent.trim() : '';
if (valor !== '1000' || (visible && texto !== '1000')) {
    if (dropdown && typeof dropdown.value === 'function') {
        dropdown.value('1000');
        valor = String(dropdown.value());
        if (valor !== '1000' && typeof dropdown.select === 'function') {
            const indice = Array.from(select.options).findIndex((opcion) =>
                String(opcion.value || opcion.textContent || '').trim() === '1000'
            );
            if (indice >= 0) {
                dropdown.select(indice);
                valor = String(dropdown.value());
            }
        }
    }
    if (!dropdown || valor !== '1000') {
        select.value = '1000';
        select.dispatchEvent(new Event('change', {bubbles: true}));
        valor = String(select.value || '');
    }
    texto = visible ? visible.textContent.trim() : '';
}
if (valor === '1000' && (!visible || texto === '1000')) {
    return 'ok';
}
return `visible:${texto};valor:${valor}`;
"""


def configurar_tamano_pagina_1000(
    driver: webdriver.Chrome,
    wait: WebDriverWait,
    cancel_event: threading.Event | None = None,
) -> bool:
    """Fija automáticamente el listado de casos en 1000 registros por página."""
    comprobar_cancelacion(cancel_event)

    def aplicar(browser: webdriver.Chrome) -> str:
        comprobar_cancelacion(cancel_event)
        try:
            resultado = browser.execute_script(_JS_TAMANO_PAGINA_1000)
        except WebDriverException:
            return "sin-control"
        return str(resultado or "sin-control")

    try:
        wait.until(lambda browser: aplicar(browser) == "ok")
    except TimeoutException:
        print("Aviso: no se pudo fijar el listado en 1000 casos por página.")
        return False
    print("Listado configurado para mostrar 1000 casos por página.")
    return True


def abrir_modulo(
    driver: webdriver.Chrome,
    tipo_caso: str,
    cancel_event: threading.Event | None = None,
) -> None:
    comprobar_cancelacion(cancel_event)
    ventanas_antes = set(driver.window_handles)
    url_antes = driver.current_url
    if tipo_caso == "Requerimiento":
        localizadores = (
            (By.ID, "servicecall"),
            (By.XPATH, "//*[normalize-space()='Requerimientos']"),
        )
    else:
        localizadores = (
            (By.ID, "incident"),
            (By.XPATH, "//*[normalize-space()='Incidentes']"),
        )

    for localizador in localizadores:
        try:
            wait_corto = WebDriverWait(driver, 5)
            elemento = wait_corto.until(EC.element_to_be_clickable(localizador))
            driver.execute_script(
                "arguments[0].scrollIntoView({block: 'center'});", elemento
            )
            animar_clic(driver, elemento, f"abrir {tipo_caso.lower()}", cancel_event)

            def modulo_cargado(browser: webdriver.Chrome) -> bool:
                if len(browser.window_handles) > len(ventanas_antes):
                    return True
                if browser.current_url != url_antes:
                    return True
                return any(
                    elemento.is_displayed()
                    for elemento in browser.find_elements(
                        By.XPATH,
                        (
                            "//*[contains(normalize-space(.), "
                            "'Casos') or contains(normalize-space(.), 'Requerimientos') "
                            "or contains(normalize-space(.), 'Incidentes')]"
                        ),
                    )
                )

            wait_corto.until(modulo_cargado)
            ventanas_nuevas = set(driver.window_handles) - ventanas_antes
            if ventanas_nuevas:
                driver.switch_to.window(next(iter(ventanas_nuevas)))
            try:
                WebDriverWait(driver, 10).until(
                    lambda browser: browser.execute_script(
                        "return document.readyState"
                    )
                    == "complete"
                )
            except TimeoutException:
                pass
            configurar_tamano_pagina_1000(
                driver, WebDriverWait(driver, 15), cancel_event
            )
            print(f"Módulo de {tipo_caso.lower()} seleccionado.")
            comprobar_cancelacion(cancel_event)
            return
        except (TimeoutException, WebDriverException):
            continue

    raise TimeoutException(f"No se encontró el módulo de {tipo_caso.lower()}.")


def sesion_expirada(driver: webdriver.Chrome) -> bool:
    """Indica si Aranda volvió al inicio de sesión o la sesión ya no responde.

    Se usa antes de cada fila para renovar la sesión de forma preventiva. Si el
    navegador no permite consultar la página, se asume que hay que reautenticar.
    """
    try:
        url = str(driver.current_url or "").lower()
    except WebDriverException:
        return True
    if "login.aspx" in url:
        return True
    try:
        campos = driver.find_elements(By.ID, "txtUserName")
        return any(campo.is_displayed() for campo in campos)
    except WebDriverException:
        return True


def seleccionar_crear_caso_hijo(
    driver: webdriver.Chrome,
    wait: WebDriverWait,
    tipo_caso: str,
    cancel_event: threading.Event | None = None,
) -> None:
    comprobar_cancelacion(cancel_event)
    texto_opcion = (
        "Crear relacionado a Requerimiento de servicio"
        if tipo_caso == "Requerimiento"
        else "Crear relacionado a Incidente"
    )
    xpath = (
        "//*[normalize-space(string(.))="
        f"'{texto_opcion}']"
    )

    def encontrar_opciones(browser: webdriver.Chrome):
        opciones = [
            elemento
            for elemento in browser.find_elements(By.XPATH, xpath)
            if elemento.is_displayed()
            and elemento.size["width"] > 0
            and elemento.size["height"] > 0
        ]
        # El elemento más pequeño suele ser el <li> o <a> accionable,
        # no el contenedor completo del menú.
        return sorted(
            opciones,
            key=lambda elemento: elemento.size["width"] * elemento.size["height"],
        )

    try:
        opciones = wait.until(encontrar_opciones)
    except TimeoutException as error:
        raise TimeoutException(
            f"No apareció la opción visible '{texto_opcion}' en el menú contextual."
        ) from error

    opcion = opciones[0]
    driver.execute_script(
        "arguments[0].scrollIntoView({block: 'center', inline: 'nearest'});",
        opcion,
    )
    try:
        animar_clic(driver, opcion, f"opción {texto_opcion}", cancel_event)
    except WebDriverException:
        driver.execute_script(
            """
            const elemento = arguments[0];
            const accionable = elemento.closest('li, a, button, [role="menuitem"]') || elemento;
            accionable.click();
            """,
            opcion,
        )
    print(f"Opción seleccionada: {texto_opcion}")
    return


def seleccionar_opcion_kendo(
    driver: webdriver.Chrome,
    wait: WebDriverWait,
    control_id: str,
    texto_opcion: str,
    abrir_por_clic: bool = False,
    cancel_event: threading.Event | None = None,
) -> None:
    """Abre un Kendo DropDownList y selecciona una opción por texto normalizado."""
    comprobar_cancelacion(cancel_event)
    control = wait.until(EC.presence_of_element_located((By.ID, control_id)))
    # El select original de Kendo está oculto; el cursor y el clic deben ir al
    # contenedor visible para no abortar antes de abrir la lista.
    contenedor = _contenedor_visible_kendo(driver, control)
    if abrir_por_clic:
        if contenedor is None:
            contenedor = wait.until(
                lambda browser: control.find_element(
                    By.XPATH,
                    "./ancestor::span[@role='listbox'][1]",
                )
            )
        animar_clic(driver, contenedor, f"lista {texto_opcion}", cancel_event)
        wait.until(
            lambda browser: contenedor.get_attribute("aria-expanded") == "true"
        )
    else:
        if contenedor is not None:
            try:
                animar_puntero(
                    driver, contenedor, f"abrir lista {texto_opcion}", cancel_event
                )
            except WebDriverException:
                # La animación es solo visual: si el contenedor se movió, la
                # lista se abre igualmente por JavaScript.
                pass
        _abrir_kendo(driver, control)
    _esperar(_segundos_espera("AUTOCASE_ESPERA_OPCION", 0.6), cancel_event)

    def encontrar_opcion(browser: webdriver.Chrome):
        opciones = [
            elemento
            for elemento in browser.find_elements(
                By.CSS_SELECTOR,
                f"#{control_id}_listbox li",
            )
            if elemento.is_displayed()
        ]
        texto_objetivo = _normalizar_texto_opcion(texto_opcion)
        return [
            elemento
            for elemento in opciones
            if _normalizar_texto_opcion(
                elemento.get_attribute("textContent") or elemento.text
            )
            == texto_objetivo
        ]

    try:
        opciones = wait.until(encontrar_opcion)
    except TimeoutException as error:
        opciones_visibles = driver.find_elements(
            By.CSS_SELECTOR,
            f"#{control_id}_listbox li",
        )
        textos_disponibles = [
            " ".join((opcion.get_attribute("textContent") or opcion.text).split())
            for opcion in opciones_visibles
            if opcion.is_displayed()
        ]
        raise TimeoutException(
            f"No apareció la opción '{texto_opcion}' para el control '{control_id}'. "
            f"Opciones visibles: {textos_disponibles!r}"
        ) from error

    opcion = opciones[0]
    driver.execute_script(
        "arguments[0].scrollIntoView({block: 'center', inline: 'nearest'});",
        opcion,
    )
    try:
        animar_clic(driver, opcion, f"opción {texto_opcion}", cancel_event)
    except WebDriverException:
        driver.execute_script("arguments[0].click();", opcion)
    print(f"{control_id} seleccionado: {texto_opcion}")


def abrir_pestana_campos_extendidos(
    driver: webdriver.Chrome,
    wait: WebDriverWait,
    cancel_event: threading.Event | None = None,
) -> None:
    """Abre la pestaña de campos extendidos del formulario."""
    pestaña = wait.until(
        EC.element_to_be_clickable((By.CSS_SELECTOR, '[data-tab="tab_fields_extend"]'))
    )
    try:
        animar_clic(driver, pestaña, "pestaña de campos extendidos", cancel_event)
    except WebDriverException:
        driver.execute_script("arguments[0].click();", pestaña)
    _esperar(_segundos_espera("AUTOCASE_ESPERA_PESTANA", 0.8), cancel_event)
    print("Pestaña de campos extendidos seleccionada.")


def volver_a_ventana_lista(
    driver: webdriver.Chrome,
    ventana_lista: str | None = None,
) -> None:
    """Devuelve el foco de Selenium a la ventana del listado de casos.

    Tras salir de un caso hijo, su pestaña se cierra y el foco queda apuntando a
    una ventana inexistente. Si se indicó el handle del listado, no sustituye una
    ventana perdida por otra pestaña que pueda no ser el listado.
    """
    handles = driver.window_handles
    if not handles:
        raise WebDriverException(
            "No quedan ventanas activas de Aranda para continuar."
        )
    if ventana_lista and ventana_lista in handles:
        objetivo = ventana_lista
    elif ventana_lista:
        raise WebDriverException(
            "No queda activa la ventana del listado de Aranda para continuar."
        )
    elif handles:
        objetivo = handles[0]
    try:
        driver.switch_to.window(objetivo)
    except NoSuchWindowException:
        handles = driver.window_handles
        if not handles:
            raise WebDriverException(
                "No quedan ventanas activas de Aranda para continuar."
            )
        if ventana_lista:
            if ventana_lista not in handles:
                raise WebDriverException(
                    "No queda activa la ventana del listado de Aranda para continuar."
                )
            driver.switch_to.window(ventana_lista)
        else:
            driver.switch_to.window(handles[0])


def guardar_y_salir_caso_hijo(
    driver: webdriver.Chrome,
    wait: WebDriverWait,
    ventana_lista: str | None = None,
    cancel_event: threading.Event | None = None,
) -> None:
    """Guarda el caso, espera a que termine la operación y vuelve al caso padre."""
    boton_guardar = wait.until(
        EC.presence_of_element_located((By.CSS_SELECTOR, ".toolbar-item-save"))
    )
    animar_clic(driver, boton_guardar, "guardar caso hijo", cancel_event)
    _esperar(_segundos_espera("AUTOCASE_ESPERA_GUARDADO", 10.0), cancel_event)

    def caso_registrado(browser: webdriver.Chrome) -> bool:
        return bool(
            browser.execute_script(
                """
                return Array.from(document.querySelectorAll(
                    '.k-dropdown-wrap .k-input, [role="listbox"] .k-input'
                )).some((elemento) =>
                    elemento.offsetParent !== null &&
                    elemento.textContent.trim().toUpperCase() === 'REGISTRADO'
                );
                """
            )
        )

    wait_registro = WebDriverWait(driver, 30)
    wait_registro.until(caso_registrado)
    comprobar_cancelacion(cancel_event)
    _esperar(_segundos_espera("AUTOCASE_ESPERA_SALIDA", 5.0), cancel_event)

    ventana_formulario = driver.current_window_handle
    boton_salir = wait_registro.until(
        EC.presence_of_element_located((By.CSS_SELECTOR, '[ng-click="exit()"]'))
    )
    animar_clic(driver, boton_salir, "salir del caso hijo", cancel_event)

    # Al salir, la pestaña del formulario puede cerrarse o el formulario puede
    # desaparecer dentro de la misma ventana. Cualquiera de los dos casos es éxito.
    def formulario_cerrado(browser: webdriver.Chrome) -> bool:
        try:
            if ventana_formulario not in browser.window_handles:
                return True
            return not browser.find_elements(
                By.CSS_SELECTOR,
                '[ng-model="model.Subject.Value"]',
            )
        except NoSuchWindowException:
            return True

    try:
        wait_registro.until(formulario_cerrado)
    except NoSuchWindowException:
        pass

    # Volver a la ventana del listado para poder procesar el siguiente caso.
    volver_a_ventana_lista(driver, ventana_lista)
    print("De vuelta en el listado de casos.")


def abrir_formulario_caso_hijo(
    driver: webdriver.Chrome,
    wait: WebDriverWait,
    tipo_caso: str,
    caso_id_buscado: str,
    cancel_event: threading.Event | None = None,
) -> str:
    """Busca el padre y abre un formulario nuevo de caso hijo.

    Devuelve el identificador de la ventana del listado de casos para poder
    regresar a ella después de guardar y salir del caso hijo.
    """
    ventana_lista = driver.current_window_handle
    fila_caso = wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, xpath_fila_caso(caso_id_buscado))
        )
    )
    print(f"Caso padre encontrado: {fila_caso.text!r}")
    celda_caso = wait.until(
        EC.visibility_of_element_located(
            (By.XPATH, xpath_celda_caso(caso_id_buscado))
        )
    )
    comprobar_cancelacion(cancel_event)
    punto_caso = animar_puntero(
        driver,
        celda_caso,
        f"clic derecho en caso padre {caso_id_buscado}",
        cancel_event,
    )
    _clic_con_mouse(driver, celda_caso, punto_caso, boton_derecho=True)
    ventanas_antes = set(driver.window_handles)
    seleccionar_crear_caso_hijo(driver, wait, tipo_caso, cancel_event)
    try:
        wait.until(lambda browser: len(browser.window_handles) > len(ventanas_antes))
        ventana_nueva = next(
            handle for handle in driver.window_handles if handle not in ventanas_antes
        )
        driver.switch_to.window(ventana_nueva)
    except TimeoutException:
        pass
    cancelar_confirmaciones(driver, cancel_event=cancel_event)
    return ventana_lista


def remover_ci_seleccionado(
    driver: webdriver.Chrome,
    segundos: float = 5,
    motivo: str = "CI anterior removido.",
) -> bool:
    """Hace clic en la 'x' que limpia el CI del formulario.

    Equivale a $('a[ng-click="remove(\'Ci\')"]')[0].click(). Si el enlace no
    existe (no hay CI puesto) devuelve False sin interrumpir el flujo.
    """
    try:
        # El selector se pasa como argumento de Selenium: dentro de un string
        # de JavaScript embebido en Python las comillas se rompen.
        enlace = WebDriverWait(driver, segundos).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, 'a[ng-click="remove(\'Ci\')"]')
            )
        )
        driver.execute_script("arguments[0].click();", enlace)
    except (TimeoutException, WebDriverException):
        print("No hay CI que remover; se continúa.")
        return False
    print(motivo)
    return True


def completar_formulario_caso_hijo(
    driver: webdriver.Chrome,
    wait: WebDriverWait,
    ci: str,
    asunto: str,
    cancel_event: threading.Event | None = None,
) -> None:
    comprobar_cancelacion(cancel_event)
    seleccionar_opcion_kendo(
        driver,
        wait,
        "RegistryType",
        "PRESENCIAL",
        cancel_event=cancel_event,
    )
    print("Tipo de registro seleccionado: PRESENCIAL")

    comprobar_cancelacion(cancel_event)
    remover_ci_seleccionado(driver)

    campo_ci = wait.until(EC.element_to_be_clickable((By.ID, "searcherCi")))
    animar_clic(driver, campo_ci, "campo CI", cancel_event)
    campo_ci.clear()
    campo_ci.send_keys(ci)

    def encontrar_resultados_ci(browser: webdriver.Chrome):
        return [
            elemento
            for elemento in browser.find_elements(
                By.CSS_SELECTOR, "#searcherCi_listbox li"
            )
            if elemento.is_displayed() and _opcion_corresponde_ci(elemento, ci)
        ]

    try:
        resultados_ci = WebDriverWait(driver, 8).until(encontrar_resultados_ci)
    except TimeoutException:
        # No hubo coincidencia: se limpia lo que quedó escrito en el buscador
        # antes de pasar al asunto, para no guardar un CI a medio digitar.
        comprobar_cancelacion(cancel_event)
        remover_ci_seleccionado(driver, segundos=2, motivo="Buscador de CI limpiado.")
        asunto = f"{ci} - {asunto}"
        print(
            f"No se encontró el CI {ci}; se usará como prefijo del asunto: {asunto!r}"
        )
    else:
        try:
            animar_clic(driver, resultados_ci[0], f"CI {ci}", cancel_event)
        except WebDriverException:
            driver.execute_script("arguments[0].click();", resultados_ci[0])
        print(f"CI seleccionado: {ci}")

    campo_asunto = wait.until(
        EC.element_to_be_clickable(
            (By.CSS_SELECTOR, 'input[ng-model="model.Subject.Value"]')
        )
    )
    animar_clic(driver, campo_asunto, "campo asunto", cancel_event)
    driver.execute_script(
        """
        const elemento = arguments[0];
        const valor = arguments[1];
        elemento.focus();
        elemento.value = valor;
        elemento.dispatchEvent(new Event('input', {bubbles: true}));
        elemento.dispatchEvent(new Event('change', {bubbles: true}));
        elemento.dispatchEvent(new Event('blur', {bubbles: true}));
        """,
        campo_asunto,
        asunto,
    )
    print(f"Asunto escrito: {asunto!r}")

    seleccionar_opcion_kendo(
        driver,
        wait,
        "sla",
        "ACOMPAÑAMIENTO Y GESTIÓN - Prioridad Moderada",
        cancel_event=cancel_event,
    )
    seleccionar_opcion_kendo(
        driver,
        wait,
        "cmbSpecialistGroup",
        "MESA DE SERVICIO - SOPORTE PRESENCIAL",
        cancel_event=cancel_event,
    )
    seleccionar_opcion_kendo(
        driver,
        wait,
        "cmbSpecialist",
        "Nilson Daniel Botero Alzate",
        cancel_event=cancel_event,
    )
    abrir_pestana_campos_extendidos(driver, wait, cancel_event)
    seleccionar_opcion_kendo(
        driver,
        wait,
        "additional-714",
        "No Crítico",
        abrir_por_clic=True,
        cancel_event=cancel_event,
    )


def _xpath_literal(texto: str) -> str:
    """Convierte texto en un literal XPath seguro, incluso con comillas."""
    if "'" not in texto:
        return f"'{texto}'"
    if '"' not in texto:
        return f'"{texto}"'
    partes = texto.split("'")
    return "concat(" + ", \"'\", ".join(f"'{parte}'" for parte in partes) + ")"


def xpath_fila_caso(identificador: str) -> str:
    identificador = str(identificador).strip()
    literal = _xpath_literal(identificador)
    if identificador.isdigit():
        return f"//tr[.//td[normalize-space(.) = {literal}]]"
    return (
        f"//tr[.//td[contains(translate(normalize-space(.), ' ', ''), "
        f"{literal})]]"
    )


def xpath_celda_caso(identificador: str) -> str:
    identificador = str(identificador).strip()
    literal = _xpath_literal(identificador)
    if identificador.isdigit():
        return (
            f"{xpath_fila_caso(identificador)}//td[normalize-space(.) = "
            f"{literal}]//a[normalize-space(.) = {literal}]"
        )
    return (
        f"{xpath_fila_caso(identificador)}//td[contains("
        f"translate(normalize-space(.), ' ', ''), {literal})]//a[contains("
        f"translate(normalize-space(.), ' ', ''), {literal})]"
    )
