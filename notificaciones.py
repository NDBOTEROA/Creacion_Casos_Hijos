"""Notificaciones nativas de Windows para avisar el resultado de un lote."""

from __future__ import annotations

import os
from typing import Any


def texto_resumen_notificacion(
    exito: bool,
    resumen: dict[str, Any] | None = None,
) -> tuple[str, str]:
    """Devuelve el título y el cuerpo de la notificación de fin de lote."""
    datos = resumen or {}
    total = int(datos.get("total", 0) or 0)
    completados = int(datos.get("completados", 0) or 0)
    fallidos = int(datos.get("fallidos", 0) or 0)
    pendientes = int(datos.get("pendientes", 0) or 0)
    cancelados = int(datos.get("cancelados", 0) or 0)

    if exito:
        return (
            "AutoCase · Lote completado",
            f"Se crearon {completados} de {total} casos hijos correctamente.",
        )

    partes = [f"Completados: {completados} de {total}"]
    if fallidos:
        partes.append(f"Fallidos: {fallidos}")
    if pendientes:
        partes.append(f"Pendientes: {pendientes}")
    if cancelados:
        partes.append(f"Cancelados: {cancelados}")
    if datos.get("cancelada_por_usuario"):
        partes.append("Cancelado por el usuario")
    return ("AutoCase · Lote terminado con novedades", " · ".join(partes))


def mostrar_notificacion(
    ventana: Any,
    titulo: str,
    mensaje: str,
    duracion_ms: int = 10000,
) -> bool:
    """Muestra una notificación tipo globo en el área de notificación.

    Se usa la API nativa de Windows para no agregar dependencias. Si algo falla,
    devuelve False y la interfaz conserva el aviso sonoro y el parpadeo normal.
    """
    if os.name != "nt":
        return False
    try:
        import ctypes
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [
                ("Data1", wintypes.DWORD),
                ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8),
            ]

        class NOTIFYICONDATAW(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.DWORD),
                ("hWnd", wintypes.HWND),
                ("uID", wintypes.UINT),
                ("uFlags", wintypes.UINT),
                ("uCallbackMessage", wintypes.UINT),
                ("hIcon", wintypes.HICON),
                ("szTip", wintypes.WCHAR * 128),
                ("dwState", wintypes.DWORD),
                ("dwStateMask", wintypes.DWORD),
                ("szInfo", wintypes.WCHAR * 256),
                ("uTimeoutOrVersion", wintypes.UINT),
                ("szInfoTitle", wintypes.WCHAR * 64),
                ("dwInfoFlags", wintypes.DWORD),
                ("guidItem", GUID),
                ("hBalloonIcon", wintypes.HICON),
            ]

        NIM_ADD = 0
        NIM_MODIFY = 1
        NIM_DELETE = 2
        NIF_ICON = 0x00000002
        NIF_TIP = 0x00000004
        NIF_INFO = 0x00000010
        NIF_SHOWTIP = 0x00000080
        NIIF_INFO = 0x00000001
        IDI_APPLICATION = 32512

        shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        shell32.Shell_NotifyIconW.argtypes = [
            wintypes.DWORD,
            ctypes.POINTER(NOTIFYICONDATAW),
        ]
        shell32.Shell_NotifyIconW.restype = wintypes.BOOL
        user32.LoadIconW.argtypes = [wintypes.HINSTANCE, ctypes.c_void_p]
        user32.LoadIconW.restype = wintypes.HICON
        user32.GetParent.argtypes = [wintypes.HWND]
        user32.GetParent.restype = wintypes.HWND

        hwnd = user32.GetParent(ventana.winfo_id()) or ventana.winfo_id()
        hicon = user32.LoadIconW(None, ctypes.c_void_p(IDI_APPLICATION))
        datos = NOTIFYICONDATAW()
        datos.cbSize = ctypes.sizeof(datos)
        datos.hWnd = hwnd
        datos.uID = 1
        datos.uFlags = NIF_ICON | NIF_TIP | NIF_INFO | NIF_SHOWTIP
        datos.hIcon = hicon
        datos.szTip = "AutoCase"
        datos.szInfoTitle = (titulo or "AutoCase")[:63]
        datos.szInfo = (mensaje or "")[:255]
        datos.uTimeoutOrVersion = max(3000, min(int(duracion_ms), 30000))
        datos.dwInfoFlags = NIIF_INFO

        agregado = shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(datos))
        modificado = shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(datos))
        if not agregado and not modificado:
            return False

        def retirar() -> None:
            try:
                shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(datos))
            except Exception:
                pass

        try:
            ventana.after(datos.uTimeoutOrVersion + 1000, retirar)
        except Exception:
            retirar()
        return True
    except Exception:
        return False
