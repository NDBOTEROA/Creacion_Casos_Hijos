"""Selecciona el diálogo de credenciales según el sistema operativo."""

from __future__ import annotations

import os


def solicitar_y_validar_credenciales(*args, **kwargs):
    """Pide las credenciales institucionales usando la interfaz del sistema."""
    if os.name == "nt":
        from windows_credentials import (
            solicitar_y_validar_credenciales as solicitar_windows,
        )

        return solicitar_windows(*args, **kwargs)

    from linux_credentials import (
        solicitar_y_validar_credenciales as solicitar_linux,
    )

    return solicitar_linux(*args, **kwargs)
