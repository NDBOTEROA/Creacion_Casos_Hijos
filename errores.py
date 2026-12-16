"""Mensajes de error entendibles para la persona que usa AutoCase."""

from __future__ import annotations

from selenium.common.exceptions import TimeoutException, WebDriverException


def _texto_tecnico(error: BaseException) -> str:
    return " ".join(str(error or "").split())


def describir_error(error: BaseException, etapa: str = "") -> str:
    """Traduce una excepción del flujo a una explicación breve y accionable.

    La traza completa se conserva en el log; este texto es el que se muestra
    en la interfaz para que la persona sepa qué pasó y qué puede hacer.
    """
    texto = _texto_tecnico(error).lower()

    if isinstance(error, TimeoutException):
        if etapa == "abrir":
            return (
                "No se abrió el formulario del caso hijo. Puede que Aranda "
                "haya cambiado o que la sesión se haya cerrado. Revisa el "
                "navegador y vuelve a intentarlo."
            )
        if etapa == "completar":
            return (
                "No se encontró un campo del formulario del caso hijo. "
                "Verifica que Aranda esté disponible y que el formulario "
                "haya cargado completamente."
            )
        if etapa == "guardar":
            return (
                "No se pudo confirmar que el caso hijo quedara guardado. "
                "Revisa en Aranda si el caso se creó antes de reintentarlo."
            )
        if etapa == "recuperar":
            return (
                "No se pudo recuperar la sesión de Aranda. Vuelve a iniciar "
                "sesión y reintenta las filas pendientes."
            )
        return (
            "Aranda tardó más de lo esperado en responder. Revisa la "
            "conexión y vuelve a intentarlo."
        )

    if isinstance(error, WebDriverException):
        if "recuperar la sesión" in texto or "confirmar el caso padre" in texto:
            return (
                "No se pudo recuperar la sesión de Aranda ni confirmar el caso "
                "padre en el listado. Vuelve a iniciar sesión y reintenta las "
                "filas pendientes."
            )
        if any(
            fragmento in texto
            for fragmento in (
                "chrome not reachable",
                "disconnected",
                "no such window",
                "target window already closed",
                "invalid session id",
            )
        ):
            return (
                "Se perdió la conexión con Chrome. AutoCase intentará "
                "recuperar la sesión automáticamente."
            )
        if "no queda" in texto or "no quedan" in texto:
            return (
                "Se cerró la ventana de Aranda. Vuelve a iniciar sesión "
                "para continuar con las filas pendientes."
            )
        return (
            "El navegador no pudo completar la operación en Aranda. "
            "Revisa que Chrome siga abierto y vuelve a intentarlo."
        )

    if isinstance(error, RuntimeError):
        detalle = _texto_tecnico(error)
        return detalle or "Ocurrió un error inesperado al preparar el lote."

    detalle = _texto_tecnico(error)
    if detalle:
        return f"Ocurrió un error inesperado: {detalle}"
    return "Ocurrió un error inesperado durante la automatización."
