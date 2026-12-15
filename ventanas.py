"""Ubicación de ventanas en zonas de pantalla (mitad izquierda/derecha).

En Windows permite colocar la ventana de Chrome en la mitad izquierda del
área de trabajo. En otras plataformas las funciones devuelven `None` o `False`
para no alterar el comportamiento existente.
"""

from __future__ import annotations

import os


def area_de_trabajo() -> tuple[int, int, int, int] | None:
    """Devuelve (izquierda, arriba, derecha, abajo) del área visible de Windows."""
    if os.name != "nt":
        return None
    try:
        import ctypes

        class Rect(ctypes.Structure):
            _fields_ = [
                ("left", ctypes.c_long),
                ("top", ctypes.c_long),
                ("right", ctypes.c_long),
                ("bottom", ctypes.c_long),
            ]

        rect = Rect()
        if ctypes.windll.user32.SystemParametersInfoW(
            0x0030, 0, ctypes.byref(rect), 0
        ):
            if rect.right > rect.left and rect.bottom > rect.top:
                return rect.left, rect.top, rect.right, rect.bottom
    except Exception:
        pass
    return None


def geometria_mitad(
    lado: str,
    area: tuple[int, int, int, int] | None = None,
) -> tuple[int, int, int, int] | None:
    """Calcula (x, y, ancho, alto) para ocupar media pantalla en un lado."""
    if lado not in {"izquierda", "derecha"}:
        raise ValueError("El lado debe ser 'izquierda' o 'derecha'.")
    izquierda, arriba, derecha, abajo = area or area_de_trabajo() or (0, 0, 0, 0)
    ancho_total = derecha - izquierda
    alto_total = abajo - arriba
    if ancho_total <= 0 or alto_total <= 0:
        return None
    mitad = ancho_total // 2
    if lado == "derecha":
        return izquierda + mitad, arriba, ancho_total - mitad, alto_total
    return izquierda, arriba, mitad, alto_total


def argumentos_ventana_chrome(lado: str = "izquierda") -> list[str]:
    """Argumentos de línea de comandos para abrir Chrome en una media pantalla."""
    geometria = geometria_mitad(lado)
    if geometria is None:
        return []
    x, y, ancho, alto = geometria
    return [f"--window-position={x},{y}", f"--window-size={ancho},{alto}"]


def ubicar_driver_en_zona(driver, lado: str = "izquierda") -> bool:
    """Mueve la ventana de Chrome a la mitad indicada, sin des-minimizarla."""
    geometria = geometria_mitad(lado)
    if geometria is None:
        return False
    try:
        estado = driver.execute_script("return document.visibilityState")
        if estado == "hidden":
            # El usuario minimizó el navegador: se respeta su decisión.
            return False
    except Exception:
        pass
    try:
        x, y, ancho, alto = geometria
        driver.set_window_rect(x=x, y=y, width=ancho, height=alto)
        return True
    except Exception:
        return False
