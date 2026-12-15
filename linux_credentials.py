"""Diálogo de credenciales para Linux/macOS.

En Windows la validación contra Active Directory se hace con la API nativa
(ver `windows_credentials.py`). En Linux/macOS el equipo normalmente no tiene
esa API disponible, así que aquí se solicita usuario y contraseña en una
ventana Tkinter y Aranda confirma la identidad al iniciar sesión.

Las credenciales viven solo en memoria y nunca se escriben en disco.
"""

from __future__ import annotations

import getpass
import os
import tkinter as tk
from tkinter import ttk

from recursos import NOMBRE_APP, ruta_recurso


def normalizar_usuario(usuario: str) -> str:
    """Devuelve el identificador simple aceptando dominio o correo."""
    limpio = (usuario or "").strip()
    if "\\" in limpio:
        limpio = limpio.rsplit("\\", 1)[-1]
    if "/" in limpio:
        limpio = limpio.rsplit("/", 1)[-1]
    if "@" in limpio:
        limpio = limpio.split("@", 1)[0]
    return limpio.strip()


def solicitar_credenciales(
    dominio: str = "CINFO",
    error_previo: int = 0,
    usuario_previo: str = "",
) -> tuple[str, str] | None:
    """Muestra un diálogo modal de usuario y contraseña."""
    del dominio, error_previo  # La validación la hace Aranda en Linux/macOS.
    try:
        raiz = tk.Tk()
    except tk.TclError as error:
        print(f"No se pudo abrir el diálogo de credenciales: {error}")
        return None

    raiz.title(f"{NOMBRE_APP} · Inicio de sesión")
    raiz.resizable(False, False)
    raiz.configure(bg="#F5F2ED")
    raiz.protocol("WM_DELETE_WINDOW", raiz.destroy)
    try:
        icono = tk.PhotoImage(file=str(ruta_recurso("images", "icon.png")))
        raiz._icono_app = icono  # type: ignore[attr-defined]
        raiz.iconphoto(True, icono)
    except tk.TclError:
        pass

    resultado: list[tuple[str, str] | None] = [None]
    usuario_inicial = usuario_previo.strip() or _usuario_del_sistema()

    contenedor = tk.Frame(raiz, bg="#F5F2ED", padx=28, pady=24)
    contenedor.pack(fill="both", expand=True)

    tk.Label(
        contenedor,
        text=NOMBRE_APP,
        bg="#F5F2ED",
        fg="#292D32",
        font=("TkDefaultFont", 20, "bold"),
    ).pack(anchor="w")
    tk.Label(
        contenedor,
        text="Ingresa tus credenciales institucionales para iniciar sesión.",
        bg="#F5F2ED",
        fg="#77736C",
        font=("TkDefaultFont", 10),
    ).pack(anchor="w", pady=(4, 18))

    usuario_var = tk.StringVar(value=usuario_inicial)
    password_var = tk.StringVar()
    mensaje_var = tk.StringVar(value="")

    tk.Label(
        contenedor,
        text="Usuario",
        bg="#F5F2ED",
        fg="#292D32",
        font=("TkDefaultFont", 10, "bold"),
    ).pack(anchor="w")
    campo_usuario = ttk.Entry(
        contenedor, textvariable=usuario_var, width=38, font=("TkDefaultFont", 11)
    )
    campo_usuario.pack(fill="x", pady=(4, 12))

    tk.Label(
        contenedor,
        text="Contraseña",
        bg="#F5F2ED",
        fg="#292D32",
        font=("TkDefaultFont", 10, "bold"),
    ).pack(anchor="w")
    campo_password = ttk.Entry(
        contenedor,
        textvariable=password_var,
        width=38,
        show="*",
        font=("TkDefaultFont", 11),
    )
    campo_password.pack(fill="x", pady=(4, 8))

    tk.Label(
        contenedor,
        textvariable=mensaje_var,
        bg="#F5F2ED",
        fg="#B84B43",
        font=("TkDefaultFont", 9),
        wraplength=360,
        justify="left",
    ).pack(anchor="w", pady=(0, 12))

    acciones = tk.Frame(contenedor, bg="#F5F2ED")
    acciones.pack(fill="x")

    def cancelar(_event=None) -> None:
        resultado[0] = None
        raiz.destroy()

    def aceptar(_event=None) -> None:
        usuario = normalizar_usuario(usuario_var.get())
        password = password_var.get()
        if not usuario or not password:
            mensaje_var.set("Escribe tu usuario y contraseña.")
            (campo_usuario if not usuario else campo_password).focus_set()
            return
        resultado[0] = (usuario, password)
        password_var.set("")
        raiz.destroy()

    ttk.Button(acciones, text="Cancelar", command=cancelar).pack(
        side="right", padx=(10, 0)
    )
    boton_ingresar = ttk.Button(
        acciones, text="Ingresar", command=aceptar, default="active"
    )
    boton_ingresar.pack(side="right")

    raiz.bind("<Return>", aceptar)
    raiz.bind("<Escape>", cancelar)
    raiz.update_idletasks()
    ancho = max(440, raiz.winfo_reqwidth())
    alto = raiz.winfo_reqheight()
    x = max(0, (raiz.winfo_screenwidth() - ancho) // 2)
    y = max(0, (raiz.winfo_screenheight() - alto) // 3)
    raiz.geometry(f"{ancho}x{alto}+{x}+{y}")
    (campo_password if usuario_inicial else campo_usuario).focus_set()
    raiz.mainloop()
    return resultado[0]


def _usuario_del_sistema() -> str:
    try:
        return os.getlogin()
    except OSError:
        try:
            return getpass.getuser()
        except (OSError, KeyError):
            return ""


def solicitar_y_validar_credenciales(
    dominio: str = "CINFO",
    max_intentos: int = 3,
) -> tuple[str, str] | None:
    """Solicita credenciales; Aranda validará la identidad en el inicio de sesión."""
    del max_intentos
    credenciales = solicitar_credenciales(dominio)
    if credenciales is None:
        return None
    usuario, password = credenciales
    usuario = normalizar_usuario(usuario)
    if not usuario or not password:
        return None
    return usuario, password
