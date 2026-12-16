import os
import threading
import time
import tkinter as tk
import traceback
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Callable, TypedDict
from PIL import Image, ImageSequence, ImageTk

from actualizaciones import (
    ErrorActualizacion,
    descargar_actualizacion,
    lanzar_instalador,
    obtener_ultima_actualizacion,
)
from excel_io import (
    ErrorPlantilla,
    crear_plantilla,
    exportar_resultados,
    leer_casos_desde_excel,
)
from lote_pendiente import (
    cargar_lote,
    construir_lote,
    descartar_lote,
    describir_lote,
    guardar_lote,
    hay_trabajo_pendiente,
    resumen_lote,
)
from notificaciones import (
    mostrar_notificacion,
    texto_resumen_notificacion,
)
from preferencias import (
    actualizar_preferencias,
    cargar_preferencias,
    carpeta_inicial,
)
from recursos import (
    AUTOR as APP_CREADOR,
    DESCRIPCION_APP as APP_DESCRIPTION,
    NOMBRE_APP,
    VERSION,
    ruta_recurso,
)
from validaciones import (
    describir_duplicados,
    normalizar_identificador_caso,
    validar_lote,
)
from ui_components import (
    BarraAcciones,
    CasoPadrePanel,
    ControladorAutomatizacion,
    RegistrosPanel,
    calcular_scroll_para_fila,
    limitar_longitud,
)

COLORS = {
    "app_bg": "#F5F2ED",
    "sidebar": "#292D32",
    "sidebar_deep": "#202429",
    "sidebar_text": "#F5F2EA",
    "sidebar_muted": "#B9B7B0",
    "sidebar_line": "#3D434A",
    "sidebar_inactive": "#3A4046",
    "surface": "#FFFEFC",
    "surface_alt": "#F7F4EF",
    "ink": "#292D32",
    "muted": "#77736C",
    "line": "#E9E2D8",
    "line_dark": "#D6CCBF",
    "primary": "#C56B45",
    "primary_dark": "#A94F2E",
    "primary_soft": "#F8EDE6",
    "success": "#3C866A",
    "success_soft": "#EAF4EF",
    "danger": "#B84B43",
    "danger_soft": "#F9ECEA",
    "warning": "#B98539",
}


FONT = "Segoe UI" if os.name == "nt" else "DejaVu Sans"
_ICON_IMAGES: dict[str, tk.PhotoImage] = {}
_LOGO_IMAGES: dict[tuple[str, int], ImageTk.PhotoImage] = {}


def _cargar_logo(tamaño: int) -> ImageTk.PhotoImage:
    clave = ("logo.jpg", tamaño)
    imagen_guardada = _LOGO_IMAGES.get(clave)
    if imagen_guardada is not None:
        return imagen_guardada

    ruta_logo = ruta_recurso("images", "logo.jpg")
    imagen = Image.open(ruta_logo).convert("RGB")
    imagen.thumbnail((tamaño, tamaño), Image.Resampling.LANCZOS)
    logo = ImageTk.PhotoImage(imagen)
    _LOGO_IMAGES[clave] = logo
    return logo


def _cargar_icono(nombre: str, tamaño: int) -> ImageTk.PhotoImage:
    clave = (nombre, tamaño)
    imagen_guardada = _LOGO_IMAGES.get(clave)
    if imagen_guardada is not None:
        return imagen_guardada

    ruta = ruta_recurso("images", nombre)
    imagen = Image.open(ruta).convert("RGBA")
    imagen.thumbnail((tamaño, tamaño), Image.Resampling.LANCZOS)
    icono = ImageTk.PhotoImage(imagen)
    _LOGO_IMAGES[clave] = icono
    return icono


def _cargar_animacion(nombre: str, tamaño: int, fondo: str) -> tuple[list[ImageTk.PhotoImage], int]:
    """Devuelve los cuadros del GIF ya aplanados sobre `fondo` y su duración."""
    ruta = ruta_recurso("images", nombre)
    cuadros: list[ImageTk.PhotoImage] = []
    with Image.open(ruta) as animacion:
        duracion = int(animacion.info.get("duration", 80) or 80)
        color = tuple(int(fondo[i : i + 2], 16) for i in (1, 3, 5))
        for cuadro in ImageSequence.Iterator(animacion):
            capa = cuadro.convert("RGBA")
            capa.thumbnail((tamaño, tamaño), Image.Resampling.LANCZOS)
            lienzo = Image.new("RGBA", capa.size, (*color, 255))
            lienzo.alpha_composite(capa)
            cuadros.append(ImageTk.PhotoImage(lienzo.convert("RGB")))
    return cuadros, max(duracion, 30)


def _aplicar_icono(ventana: tk.Misc) -> None:
    """Asigna el ícono de la aplicación según la plataforma."""
    if os.name == "nt":
        try:
            ventana.iconbitmap(default=str(ruta_recurso("images", "icon.ico")))
            return
        except tk.TclError:
            pass
    try:
        icono = tk.PhotoImage(file=str(ruta_recurso("images", "icon.png")))
        ventana.iconphoto(True, icono)  # type: ignore[attr-defined]
        # Se conserva una referencia para que Tk no libere la imagen.
        ventana._icono_app = icono  # type: ignore[attr-defined]
    except tk.TclError:
        pass


def _area_de_trabajo() -> tuple[int, int, int, int]:
    """Devuelve el área visible de Windows, excluyendo la barra de tareas."""
    if os.name != "nt":
        return 0, 0, 0, 0
    import ctypes

    class Rect(ctypes.Structure):
        _fields_ = [
            ("left", ctypes.c_long),
            ("top", ctypes.c_long),
            ("right", ctypes.c_long),
            ("bottom", ctypes.c_long),
        ]

    rect = Rect()
    if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
        return rect.left, rect.top, rect.right, rect.bottom
    return 0, 0, 0, 0


def _mostrar_acerca_de(parent: tk.Misc) -> None:
    """Abre una ventana modal con la descripción y el creador del programa."""
    existente = getattr(parent, "_ventana_acerca", None)
    if existente is not None:
        try:
            if existente.winfo_exists():
                existente.deiconify()
                existente.lift()
                existente.focus_force()
                return
        except tk.TclError:
            pass

    acerca = tk.Toplevel(parent)
    parent._ventana_acerca = acerca  # type: ignore[attr-defined]
    acerca.withdraw()
    acerca.title(f"Acerca de {NOMBRE_APP}")
    acerca.configure(bg=COLORS["app_bg"])
    acerca.resizable(False, False)
    try:
        acerca.transient(parent.winfo_toplevel())
    except tk.TclError:
        pass
    _aplicar_icono(acerca)

    def cerrar() -> None:
        try:
            acerca.grab_release()
        except tk.TclError:
            pass
        parent._ventana_acerca = None  # type: ignore[attr-defined]
        acerca.destroy()

    tarjeta = tk.Frame(
        acerca,
        bg=COLORS["surface"],
        highlightthickness=1,
        highlightbackground=COLORS["line_dark"],
    )
    tarjeta.pack(padx=24, pady=24, fill="both", expand=True)
    tk.Label(
        tarjeta,
        image=_cargar_logo(84),
        bg=COLORS["surface"],
    ).pack(pady=(26, 12))
    tk.Label(
        tarjeta,
        text=NOMBRE_APP,
        bg=COLORS["surface"],
        fg=COLORS["ink"],
        font=(FONT, 20, "bold"),
    ).pack()
    tk.Label(
        tarjeta,
        text=f"Versión {VERSION}",
        bg=COLORS["surface"],
        fg=COLORS["muted"],
        font=(FONT, 9),
    ).pack(pady=(3, 14))
    tk.Label(
        tarjeta,
        text=APP_DESCRIPTION,
        bg=COLORS["surface"],
        fg=COLORS["ink"],
        font=(FONT, 10),
        wraplength=360,
        justify="center",
    ).pack(padx=34)
    tk.Frame(tarjeta, bg=COLORS["line"], height=1).pack(
        fill="x", padx=34, pady=18
    )
    tk.Label(
        tarjeta,
        text="CREADO POR",
        bg=COLORS["surface"],
        fg=COLORS["muted"],
        font=(FONT, 8, "bold"),
    ).pack()
    tk.Label(
        tarjeta,
        text=APP_CREADOR,
        bg=COLORS["surface"],
        fg=COLORS["ink"],
        font=(FONT, 12, "bold"),
    ).pack(pady=(4, 0))
    ttk.Button(
        tarjeta,
        text="Cerrar",
        style="Primary.TButton",
        command=cerrar,
    ).pack(pady=(22, 0))

    acerca.protocol("WM_DELETE_WINDOW", cerrar)
    acerca.bind("<Escape>", lambda _event: cerrar())
    acerca.bind("<Return>", lambda _event: cerrar())
    acerca.update_idletasks()
    ancho = max(430, acerca.winfo_reqwidth())
    alto = acerca.winfo_reqheight()
    try:
        padre = parent.winfo_toplevel()
        x = padre.winfo_rootx() + max(
            0, (padre.winfo_width() - ancho) // 2
        )
        y = padre.winfo_rooty() + max(
            0, (padre.winfo_height() - alto) // 2
        )
    except tk.TclError:
        x = y = 0
    acerca.geometry(f"{ancho}x{alto}+{x}+{y}")
    acerca.deiconify()
    try:
        acerca.grab_set()
    except tk.TclError:
        pass
    acerca.focus_set()


def _avisar_fin_escritorio(ventana: tk.Misc) -> None:
    """Hace sonar un aviso breve y parpadea el botón de la tarea (Windows)."""
    if os.name != "nt":
        return
    try:
        import winsound

        winsound.MessageBeep(winsound.MB_ICONASTERISK)
    except Exception:
        pass
    try:
        import ctypes

        hwnd = ctypes.windll.user32.GetParent(ventana.winfo_id()) or ventana.winfo_id()

        class FlashInfo(ctypes.Structure):
            _fields_ = [
                ("cbSize", ctypes.c_uint),
                ("hwnd", ctypes.c_void_p),
                ("dwFlags", ctypes.c_uint),
                ("uCount", ctypes.c_uint),
                ("dwTimeout", ctypes.c_uint),
            ]

        info = FlashInfo(
            ctypes.sizeof(FlashInfo), hwnd, 0x0000000F, 0, 0
        )
        ctypes.windll.user32.FlashWindowEx(ctypes.byref(info))
    except Exception:
        pass


class FilaCaso(TypedDict):
    frame: tk.Frame
    numero: tk.Label
    ci: tk.StringVar
    asunto: tk.StringVar
    ci_widget: ttk.Entry
    asunto_widget: ttk.Entry
    delete_button: ttk.Button
    status_widget: tk.Label
    status: str


def seleccionar_caso_padre(
    on_continuar: Callable[..., None] | None = None,
) -> tuple[str, str, list[tuple[str, str]]] | None:
    """Muestra la UI y devuelve los datos; opcionalmente inicia el flujo sin cerrarla."""
    resultado = {
        "tipo": "",
        "caso": "",
        "detalles": [],
    }

    ventana = tk.Tk()
    ventana.title("AutoCase")
    _aplicar_icono(ventana)
    ventana.configure(bg=COLORS["app_bg"])
    # La ventana se abre siempre acoplada a la mitad derecha del área de trabajo.
    ventana.resizable(True, True)
    ventana.update_idletasks()
    izquierda, arriba, derecha, abajo = _area_de_trabajo()
    if derecha <= izquierda or abajo <= arriba:
        izquierda, arriba = 0, 0
        derecha, abajo = ventana.winfo_screenwidth(), ventana.winfo_screenheight()

    area_ancho = derecha - izquierda
    area_alto = abajo - arriba
    ancho = max(area_ancho // 2, 600) if area_ancho >= 600 else area_ancho
    alto = area_alto
    pos_x = derecha - ancho
    pos_y = arriba
    geometria_derecha = f"{ancho}x{alto}+{pos_x}+{pos_y}"
    ventana.geometry(geometria_derecha)
    ventana.minsize(min(600, area_ancho), min(500, area_alto))

    def _fijar_mitad_derecha() -> None:
        try:
            if ventana.winfo_exists() and ventana.wm_state() != "zoomed":
                ventana.geometry(geometria_derecha)
        except tk.TclError:
            pass

    ventana.after(60, _fijar_mitad_derecha)

    style = ttk.Style(ventana)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    _configurar_estilos(style)

    preferencias = cargar_preferencias()
    tipo = tk.StringVar(
        value=preferencias.get("tipo")
        if preferencias.get("tipo") in {"Requerimiento", "Incidente"}
        else "Requerimiento"
    )
    caso_var = tk.StringVar()
    estado_var = tk.StringVar(value="")
    filas: list[FilaCaso] = []
    opciones: dict[str, tk.Frame] = {}
    contenedor_filas: tk.Frame | None = None
    canvas: tk.Canvas | None = None
    boton_continuar: ttk.Button | None = None
    boton_cancelar: ttk.Button | None = None
    boton_agregar: ttk.Button | None = None
    boton_pausar: ttk.Button | None = None
    etiqueta_estado: ttk.Label | None = None
    etiqueta_contador: ttk.Label | None = None
    etiqueta_progreso: tk.Label | None = None
    etiqueta_ultima_accion: tk.Label | None = None
    etiqueta_tiempo: tk.Label | None = None
    barra_progreso: ttk.Progressbar | None = None
    estadisticas_widgets: dict[str, tk.Label] = {}
    proceso_iniciado = False
    proceso_activo = [False]
    lote_activo = [False]
    cierre_pendiente = [False]
    inicio_operacion: list[float | None] = [None]
    accion_actual = ["Esperando inicio"]
    tarea_reloj: list[str | None] = [None]
    tipos_habilitados = True
    filtro_estado = tk.StringVar(value="Todos")
    filtro_ci = tk.StringVar()
    controlador = ControladorAutomatizacion()
    cancel_event = controlador.cancel_event
    # Durante una carga masiva se omiten los refrescos por fila; al terminar
    # se hace uno solo, porque recalcular el scroll 500 veces congela la UI.
    carga_en_bloque = [False]
    # [texto tal como venía en el Excel, versión normalizada o ""].
    caso_padre_cargado = ["", ""]
    duplicados_confirmados: list[tuple[tuple[str, str], ...] | None] = [None]
    registros_panel = RegistrosPanel(filas, filtro_estado, filtro_ci)
    caso_padre_panel: CasoPadrePanel | None = None
    barra_acciones: BarraAcciones | None = None
    boton_actualizar: ttk.Button | None = None
    boton_acerca: ttk.Button | None = None
    actualizacion_disponible: list = [None]
    descargando_actualizacion = [False]
    # Se registran una sola vez: crear comandos Tcl por cada fila (500+) los
    # acumula durante toda la sesión y ralentiza la interfaz.
    validar_entrada_ci = ventana.register(
        lambda propuesta: limitar_longitud(propuesta, 6)
    )
    validar_entrada_asunto = ventana.register(
        lambda propuesta: limitar_longitud(propuesta, 130)
    )

    def seleccionar_tipo(valor: str) -> None:
        if not tipos_habilitados:
            return
        tipo.set(valor)
        _pintar_opciones(opciones, tipo.get())

    def actualizar_estado(texto: str | None = None, tono: str = "muted") -> None:
        if texto is not None:
            estado_var.set(texto)
        if etiqueta_estado is not None:
            colores = {
                "muted": COLORS["muted"],
                "success": COLORS["success"],
                "danger": COLORS["danger"],
            }
            etiqueta_estado.configure(foreground=colores.get(tono, COLORS["muted"]))

    def limpiar_estado() -> None:
        actualizar_estado("", "muted")

    def actualizar_contador() -> None:
        if etiqueta_contador is not None:
            cantidad = len(filas)
            etiqueta_contador.configure(text=f"{cantidad} {'registro' if cantidad == 1 else 'registros'}")

    def aplicar_filtro(*_args) -> None:
        for fila in filas:
            if registros_panel.coincide_filtro(fila):
                fila["frame"].pack(fill="x", pady=(0, 8))
            else:
                fila["frame"].pack_forget()
        actualizar_scroll()

    def actualizar_estado_fila(indice: int, exito: bool, estado: str) -> None:
        if indice < 0 or indice >= len(filas):
            return
        fila = filas[indice]
        simbolo, color = registros_panel.actualizar_estado(indice, estado)
        fila["status_widget"].configure(text=simbolo, fg=color)
        aplicar_filtro()
        actualizar_panel_progreso()
        if estado == "procesando":
            _asegurar_fila_visible(indice)
        elif estado in {"completado", "fallido", "cancelado"}:
            # Al terminar una fila, el listado avanza automáticamente hacia el
            # siguiente registro pendiente aunque esté fuera de la vista.
            _asegurar_fila_visible(_siguiente_registro_visible(indice))

    def _siguiente_registro_visible(desde: int) -> int:
        """Devuelve el siguiente pendiente/procesando o el propio registro."""
        for pos in range(desde + 1, len(filas)):
            if filas[pos]["status"] in {"pendiente", "procesando"}:
                return pos
        for pos, otra in enumerate(filas):
            if otra["status"] in {"pendiente", "procesando"}:
                return pos
        for pos in range(max(desde - 1, 0), min(desde + 2, len(filas))):
            if 0 <= pos < len(filas):
                return pos
        return desde

    def _asegurar_fila_visible(indice: int) -> None:
        if indice < 0 or indice >= len(filas):
            return
        if not filas[indice]["frame"].winfo_ismapped() and (
            filtro_estado.get() != "Todos" or filtro_ci.get().strip()
        ):
            filtro_estado.set("Todos")
            filtro_ci.set("")
            aplicar_filtro()
        ventana.after_idle(lambda i=indice: desplazar_fila_a_visible(i))

    def actualizar_panel_progreso() -> None:
        total = len(filas)
        estados = [fila["status"] for fila in filas]
        completados = estados.count("completado")
        fallidos = estados.count("fallido")
        cancelados = estados.count("cancelado")
        pendientes = estados.count("pendiente")
        en_curso = estados.count("procesando")
        procesados = completados + fallidos + cancelados + en_curso
        valores = {
            "procesados": f"{procesados} / {total}",
            "completados": str(completados),
            "fallidos": str(fallidos),
            "en_curso": str(en_curso),
            "pendientes": str(pendientes),
            "cancelados": str(cancelados),
        }
        for clave, valor in valores.items():
            widget = estadisticas_widgets.get(clave)
            if widget is not None:
                widget.configure(text=valor)
        if etiqueta_progreso is not None:
            etiqueta_progreso.configure(
                text=f"Progreso del lote · {procesados} de {total} procesados"
            )
        if barra_progreso is not None:
            barra_progreso.configure(maximum=max(total, 1), value=procesados)
        if etiqueta_tiempo is not None:
            etiqueta_tiempo.configure(text=f"Tiempo: {_tiempo_transcurrido()}")
        if etiqueta_ultima_accion is not None:
            etiqueta_ultima_accion.configure(text=f"Última acción: {accion_actual[0]}")

    def _tiempo_transcurrido() -> str:
        inicio = inicio_operacion[0]
        if inicio is None:
            return "00:00"
        segundos = int(time.monotonic() - inicio)
        horas, resto = divmod(segundos, 3600)
        minutos, segundos = divmod(resto, 60)
        if horas:
            return f"{horas:02d}:{minutos:02d}:{segundos:02d}"
        return f"{minutos:02d}:{segundos:02d}"

    def _actualizar_reloj() -> None:
        if not proceso_activo[0]:
            tarea_reloj[0] = None
            return
        try:
            if not ventana.winfo_exists():
                proceso_activo[0] = False
                tarea_reloj[0] = None
                return
            actualizar_panel_progreso()
            tarea_reloj[0] = ventana.after(1000, _actualizar_reloj)
        except tk.TclError:
            proceso_activo[0] = False
            tarea_reloj[0] = None

    def actualizar_scroll() -> None:
        if canvas is None or carga_en_bloque[0]:
            return

        canvas.update_idletasks()
        region = canvas.bbox("all") or (0, 0, 0, 0)
        canvas.configure(scrollregion=region)

        alto_contenido = max(0, region[3] - region[1])
        alto_visible = max(0, canvas.winfo_height())
        necesita_scroll = alto_contenido > alto_visible + 2

        # La barra solo aparece cuando realmente hay más filas que espacio.
        if necesita_scroll:
            scrollbar.grid()
        else:
            scrollbar.grid_remove()
            canvas.yview_moveto(0)

    def desplazar_fila_a_visible(indice: int) -> None:
        """Baja o sube el listado para mostrar el registro que se está procesando."""
        if canvas is None or carga_en_bloque[0]:
            return
        if indice < 0 or indice >= len(filas):
            return
        frame = filas[indice]["frame"]
        if not frame.winfo_ismapped():
            return
        try:
            canvas.update_idletasks()
            region = canvas.bbox("all") or (0, 0, 0, 0)
            canvas.configure(scrollregion=region)
            alto_contenido = max(0.0, float(region[3] - region[1]))
            alto_visible = max(0.0, float(canvas.winfo_height()))
            if alto_contenido <= 0 or alto_visible <= 0:
                return
            fraccion = calcular_scroll_para_fila(
                float(frame.winfo_y()),
                float(frame.winfo_height()),
                float(canvas.canvasy(0)),
                alto_visible,
                alto_contenido,
            )
            if fraccion is not None:
                canvas.yview_moveto(fraccion)
        except tk.TclError:
            pass

    def _puntero_dentro_del_scroll(event: tk.Event) -> bool:
        if canvas is None:
            return False
        widget = ventana.winfo_containing(event.x_root, event.y_root)
        while widget is not None:
            if widget == canvas or widget == contenedor_filas:
                return True
            widget = widget.master
        return False

    def activar_scroll(event: tk.Event) -> None:
        if canvas is None or not _puntero_dentro_del_scroll(event):
            return

        # Si todo el contenido cabe, la rueda no mueve la primera fila.
        region = canvas.bbox("all") or (0, 0, 0, 0)
        alto_contenido = max(0, region[3] - region[1])
        if alto_contenido <= canvas.winfo_height() + 2:
            canvas.yview_moveto(0)
            return

        # Windows/macOS envían delta; Linux usa Button-4/Button-5.
        if getattr(event, "num", None) == 4:
            movimiento = -3
        elif getattr(event, "num", None) == 5:
            movimiento = 3
        elif event.delta > 0:
            movimiento = -3
        elif event.delta < 0:
            movimiento = 3
        else:
            return
        canvas.yview_scroll(movimiento, "units")

    def actualizar_boton() -> None:
        if boton_continuar is None or proceso_iniciado or carga_en_bloque[0]:
            return
        caso_valido = normalizar_identificador_caso(caso_var.get()) is not None
        filas_validas = registros_panel.son_validos()
        boton_continuar.configure(state="normal" if caso_valido and filas_validas else "disabled")

    def reordenar_filas() -> None:
        for numero, fila in enumerate(filas, start=1):
            fila["numero"].configure(text=str(numero).zfill(2))

    def eliminar_fila(fila: FilaCaso) -> None:
        fila["frame"].destroy()
        filas.remove(fila)
        reordenar_filas()
        actualizar_contador()
        if not carga_en_bloque[0]:
            actualizar_scroll()
            actualizar_boton()
            actualizar_panel_progreso()

    def agregar_fila(desplazar_al_nuevo: bool = True) -> None:
        assert contenedor_filas is not None
        numero = len(filas) + 1
        ci_var = tk.StringVar()
        asunto_var = tk.StringVar()

        fila_frame = tk.Frame(
            contenedor_filas,
            bg=COLORS["surface"],
            highlightthickness=1,
            highlightbackground=COLORS["line"],
        )
        fila_frame.pack(fill="x", pady=(0, 8))
        fila_frame.pack_propagate(True)
        fila_frame.grid_columnconfigure(0, minsize=30)
        fila_frame.grid_columnconfigure(1, minsize=40)
        fila_frame.grid_columnconfigure(2, minsize=180)
        fila_frame.grid_columnconfigure(3, weight=3, minsize=180)
        fila_frame.grid_columnconfigure(4, minsize=90)

        status_label = tk.Label(
            fila_frame, text="•", bg=COLORS["surface"], fg=COLORS["muted"],
            font=(FONT, 14, "bold"), width=2,
        )
        status_label.grid(row=0, column=0, sticky="ns")

        numero_label = tk.Label(
            fila_frame,
            text=str(numero).zfill(2),
            bg=COLORS["primary_soft"],
            fg=COLORS["primary_dark"],
            font=(FONT, 10, "bold"),
            width=4,
            pady=10,
        )
        numero_label.grid(row=0, column=1, sticky="ns", padx=(0, 12))

        campo_ci = ttk.Entry(
            fila_frame,
            textvariable=ci_var,
            style="Field.TEntry",
            width=18,
            validate="key",
            validatecommand=(validar_entrada_ci, "%P"),
        )
        campo_ci.grid(row=0, column=2, sticky="ew", padx=(0, 12), pady=10)

        campo_asunto = ttk.Entry(
            fila_frame,
            textvariable=asunto_var,
            style="Field.TEntry",
            validate="key",
            validatecommand=(validar_entrada_asunto, "%P"),
        )
        campo_asunto.grid(row=0, column=3, sticky="ew", padx=(0, 12), pady=10)
        fila_frame.grid_columnconfigure(3, weight=3)

        boton_eliminar = ttk.Button(
            fila_frame,
            text="Eliminar",
            style="Quiet.TButton",
            command=lambda: eliminar_fila(fila),
        )
        boton_eliminar.grid(row=0, column=4, padx=(0, 12), pady=10)

        fila: FilaCaso = {
            "frame": fila_frame,
            "numero": numero_label,
            "ci": ci_var,
            "asunto": asunto_var,
            "ci_widget": campo_ci,
            "asunto_widget": campo_asunto,
            "delete_button": boton_eliminar,
            "status_widget": status_label,
            "status": "pendiente",
        }
        filas.append(fila)
        ci_var.trace_add("write", lambda *_: (limpiar_estado(), actualizar_boton()))
        asunto_var.trace_add("write", lambda *_: (limpiar_estado(), actualizar_boton()))
        actualizar_contador()
        if not carga_en_bloque[0]:
            actualizar_scroll()
            actualizar_boton()
            actualizar_panel_progreso()
            campo_ci.focus_set()

        # Después de crear una fila, lleva la vista hasta el registro nuevo.
        # Se programa para después del redibujado: así funciona también
        # cuando la nueva fila hace aparecer la barra de desplazamiento.
        if desplazar_al_nuevo and canvas is not None:
            canvas_filas = canvas
            ventana.after_idle(
                lambda: (actualizar_scroll(), canvas_filas.yview_moveto(1.0))
            )

    # Capa que tapa la ventana y bloquea el ratón mientras se lee el Excel.
    # El GIF trae fondo blanco opaco, así que la tarjeta usa el mismo blanco
    # para que no se note el recuadro de la imagen.
    _BLANCO_CARGA = "#FFFFFF"
    capa_carga = tk.Frame(ventana, bg=COLORS["app_bg"])
    centro_carga = tk.Frame(
        capa_carga,
        bg=_BLANCO_CARGA,
        highlightthickness=1,
        highlightbackground=COLORS["line_dark"],
    )
    centro_carga.place(relx=0.5, rely=0.5, anchor="center")
    lienzo_gif = tk.Label(centro_carga, bg=_BLANCO_CARGA)
    lienzo_gif.pack(padx=46, pady=(34, 0))
    leyenda_carga = tk.Label(
        centro_carga,
        text="Leyendo el archivo de Excel…",
        bg=_BLANCO_CARGA,
        fg=COLORS["ink"],
        font=(FONT, 11, "bold"),
    )
    leyenda_carga.pack(padx=46, pady=(18, 34))

    # Capa final: confirma de un vistazo que todos los registros se crearon.
    capa_resumen = tk.Frame(ventana, bg=COLORS["app_bg"])
    tarjeta_resumen = tk.Frame(
        capa_resumen,
        bg=COLORS["surface"],
        highlightthickness=1,
        highlightbackground=COLORS["line_dark"],
    )
    tarjeta_resumen.place(relx=0.5, rely=0.5, anchor="center")
    marca_resumen = tk.Label(
        tarjeta_resumen,
        text="✓",
        bg=COLORS["success_soft"],
        fg=COLORS["success"],
        font=(FONT, 30, "bold"),
        width=3,
        pady=4,
    )
    marca_resumen.pack(padx=52, pady=(36, 18))
    titulo_resumen = tk.Label(
        tarjeta_resumen,
        text="¡Todo listo!",
        bg=COLORS["surface"],
        fg=COLORS["ink"],
        font=(FONT, 15, "bold"),
    )
    titulo_resumen.pack(padx=52)
    detalle_resumen = tk.Label(
        tarjeta_resumen,
        text="",
        bg=COLORS["surface"],
        fg=COLORS["muted"],
        font=(FONT, 10),
        wraplength=320,
        justify="center",
    )
    detalle_resumen.pack(padx=52, pady=(10, 22))
    acciones_resumen = tk.Frame(tarjeta_resumen, bg=COLORS["surface"])
    acciones_resumen.pack(padx=52, pady=(0, 34))
    boton_reintentar = ttk.Button(
        acciones_resumen,
        text="Reintentar fallidos y pendientes",
        style="Primary.TButton",
        command=lambda: reintentar_fallidos(),
    )
    boton_exportar_resultados = ttk.Button(
        acciones_resumen,
        text="Exportar resultados",
        style="Secondary.TButton",
        command=lambda: exportar_resultados_ui(),
    )
    boton_ver_registros = ttk.Button(
        acciones_resumen,
        text="Ver registros",
        style="Secondary.TButton",
        command=lambda: capa_resumen.place_forget(),
    )
    boton_ver_registros.pack(side="left", padx=(0, 10))
    boton_exportar_resultados.pack(side="left", padx=(0, 10))
    ttk.Button(
        acciones_resumen,
        text="Cerrar",
        style="Primary.TButton",
        command=lambda: ventana.destroy(),
    ).pack(side="left")

    def _recordar_carpeta(ruta: str | Path) -> None:
        try:
            actualizar_preferencias(ultima_carpeta=str(Path(ruta).resolve().parent))
        except OSError:
            pass

    def exportar_resultados_ui() -> None:
        caso_actual = resultado.get("caso") or caso_var.get().strip() or "casos"
        nombre_seguro = "".join(
            caracter if caracter.isalnum() or caracter in "-_" else "_"
            for caracter in caso_actual
        )
        destino = filedialog.asksaveasfilename(
            parent=ventana,
            title="Exportar resultados",
            defaultextension=".xlsx",
            initialfile=f"resultados_{nombre_seguro}.xlsx",
            initialdir=carpeta_inicial(),
            filetypes=[("Libro de Excel", "*.xlsx")],
        )
        if not destino:
            return
        registros = [
            (
                fila["ci"].get().strip(),
                fila["asunto"].get().strip(),
                fila["status"],
            )
            for fila in filas
        ]
        try:
            exportar_resultados(
                destino,
                tipo.get(),
                resultado.get("caso") or caso_var.get().strip(),
                registros,
            )
        except OSError as error:
            messagebox.showerror(
                "No se pudieron exportar los resultados",
                f"Revisa que el archivo no esté abierto en Excel.\n\n{error}",
                parent=ventana,
            )
            return
        _recordar_carpeta(destino)
        actualizar_estado(f"Resultados exportados en {destino}", "success")
        messagebox.showinfo(
            "Resultados exportados",
            f"Se guardó el archivo:\n{destino}",
            parent=ventana,
        )

    def mostrar_resumen_final(exito: bool, resumen: dict | None = None) -> None:
        datos = resumen or {}
        estados = [fila["status"] for fila in filas]
        total = len(filas)
        completados = estados.count("completado")
        fallidos = estados.count("fallido")
        cancelados = estados.count("cancelado")
        pendientes = estados.count("pendiente") + estados.count("procesando")
        hubo_exito = total > 0 and completados == total
        error = datos.get("error")
        boton_reintentar.pack_forget()

        if hubo_exito:
            marca_resumen.configure(
                text="✓", bg=COLORS["success_soft"], fg=COLORS["success"]
            )
            titulo_resumen.configure(text="¡Todo listo!")
            partes = [f"Total: {total}", f"Completados: {completados}"]
            actualizar_estado(
                f"✓ Completados: {completados} de {total} registros.",
                "success",
            )
        else:
            partes = [
                f"Total: {total}",
                f"Completados: {completados}",
                f"Fallidos: {fallidos}",
                f"Cancelados: {cancelados}",
                f"Pendientes: {pendientes}",
            ]
            marca_resumen.configure(
                text="!", bg=COLORS["danger_soft"], fg=COLORS["danger"]
            )
            titulo_resumen.configure(text="Terminó con novedades")
            if fallidos or pendientes:
                boton_reintentar.pack(
                    side="left", padx=(0, 10), before=boton_ver_registros
                )
            actualizar_estado(" · ".join(partes), "danger")

        texto_resumen = "\n".join(partes)
        if datos.get("cancelada_por_usuario"):
            texto_resumen += "\nLa operación se canceló por solicitud del usuario."
        if error:
            texto_resumen += f"\n\n{error}"
        elif not hubo_exito:
            texto_resumen += "\nRevisa el log de esta ejecución y las capturas disponibles."
        detalle_resumen.configure(text=texto_resumen)

        capa_resumen.place(relx=0, rely=0, relwidth=1, relheight=1)
        capa_resumen.lift()

    cuadros_gif: list[ImageTk.PhotoImage] = []
    duracion_gif = [80]
    indice_gif = [0]
    tarea_gif: list[str | None] = [None]
    habilitadores_excel: list[Callable[[bool], None]] = []

    def _animar_gif() -> None:
        if not cuadros_gif:
            return
        lienzo_gif.configure(image=cuadros_gif[indice_gif[0] % len(cuadros_gif)])
        indice_gif[0] += 1
        try:
            tarea_gif[0] = ventana.after(duracion_gif[0], _animar_gif)
        except tk.TclError:
            tarea_gif[0] = None

    def mostrar_cargando(visible: bool, leyenda: str = "Leyendo el archivo de Excel…") -> None:
        for habilitar in habilitadores_excel:
            habilitar(not visible)
        if not visible:
            if tarea_gif[0] is not None:
                try:
                    ventana.after_cancel(tarea_gif[0])
                except tk.TclError:
                    pass
                tarea_gif[0] = None
            capa_carga.place_forget()
            return

        if not cuadros_gif:
            marcos, duracion = _cargar_animacion("cargando.gif", 120, _BLANCO_CARGA)
            cuadros_gif.extend(marcos)
            duracion_gif[0] = duracion
        leyenda_carga.configure(text=leyenda)
        # La capa se crea antes que el resto, así que hay que subirla al frente.
        capa_carga.place(relx=0, rely=0, relwidth=1, relheight=1)
        capa_carga.lift()
        # Se repinta ya: si no, el trabajo que viene detrás deja la capa a medias.
        ventana.update_idletasks()
        indice_gif[0] = 0
        _animar_gif()

    def descargar_plantilla() -> None:
        if carga_en_bloque[0]:
            return
        destino = filedialog.asksaveasfilename(
            parent=ventana,
            title="Guardar plantilla de casos hijos",
            defaultextension=".xlsx",
            initialfile="plantilla_casos_hijos.xlsx",
            initialdir=carpeta_inicial(),
            filetypes=[("Libro de Excel", "*.xlsx")],
        )
        if not destino:
            return
        try:
            crear_plantilla(destino)
        except OSError as error:
            messagebox.showerror(
                "No se pudo guardar la plantilla",
                f"Revisa que el archivo no esté abierto en Excel.\n\n{error}",
                parent=ventana,
            )
            return
        try:
            actualizar_preferencias(
                ultima_carpeta=str(Path(destino).resolve().parent)
            )
        except OSError:
            pass
        actualizar_estado(f"Plantilla guardada en {destino}", "success")

    def _leer_excel_en_segundo_plano(origen: str) -> None:
        try:
            caso_padre, casos = leer_casos_desde_excel(origen)
        except ErrorPlantilla as error:
            controlador.notificar_excel(None, "\n".join(error.errores))
        except Exception as error:  # openpyxl falla de muchas formas con archivos dañados
            controlador.notificar_excel(None, f"No se pudo leer el archivo.\n\n{error}")
        else:
            controlador.notificar_excel(casos, None, caso_padre)

    def cargar_excel() -> None:
        if proceso_iniciado or carga_en_bloque[0]:
            return
        origen = filedialog.askopenfilename(
            parent=ventana,
            title="Selecciona el Excel con los casos hijos",
            initialdir=carpeta_inicial(),
            filetypes=[("Libro de Excel", "*.xlsx"), ("Todos los archivos", "*.*")],
        )
        if not origen:
            return
        try:
            actualizar_preferencias(ultima_carpeta=str(Path(origen).resolve().parent))
        except OSError:
            pass
        hay_datos = any(
            fila["ci"].get().strip() or fila["asunto"].get().strip() for fila in filas
        )
        if hay_datos and not messagebox.askyesno(
            "Reemplazar registros",
            "Los registros actuales se reemplazarán por los del Excel. ¿Continuar?",
            parent=ventana,
        ):
            return
        mostrar_cargando(True)
        threading.Thread(
            target=_leer_excel_en_segundo_plano,
            args=(origen,),
            name="lectura-excel",
            daemon=True,
        ).start()

    def _insertar_por_lotes(pendientes: list[tuple[str, str]], total: int) -> None:
        for ci, asunto in pendientes[:25]:
            agregar_fila(desplazar_al_nuevo=False)
            filas[-1]["ci"].set(ci)
            filas[-1]["asunto"].set(asunto)
        del pendientes[:25]
        if pendientes:
            ventana.after(1, lambda: _insertar_por_lotes(pendientes, total))
            return
        carga_en_bloque[0] = False
        actualizar_contador()
        actualizar_scroll()
        actualizar_boton()
        actualizar_panel_progreso()
        mostrar_cargando(False)

        mensaje = f"Se cargaron {total} registros desde el Excel."
        tono = "success"
        crudo, normalizado = caso_padre_cargado
        if crudo and normalizado:
            mensaje += f" Caso padre {normalizado} tomado del archivo."
        elif crudo:
            mensaje += (
                f" Ojo: el caso padre «{crudo}» del archivo no tiene un formato"
                " válido; corrígelo arriba."
            )
            tono = "danger"
        actualizar_estado(mensaje, tono)

    def terminar_carga_excel(
        casos: list[tuple[str, str]] | None,
        error: str | None,
        caso_padre: str = "",
    ) -> None:
        if error is not None or not casos:
            mostrar_cargando(False)
            lineas = (error or "El archivo no tenía registros.").splitlines()
            detalle = "\n".join(lineas[:12])
            if len(lineas) > 12:
                detalle += f"\n… y {len(lineas) - 12} problema(s) más."
            messagebox.showerror("No se cargó el Excel", detalle, parent=ventana)
            actualizar_estado("La carga se canceló: revisa el archivo.", "danger")
            return

        if not confirmar_duplicados(casos, "Cancelar carga"):
            mostrar_cargando(False)
            actualizar_estado("La carga del Excel se canceló.", "danger")
            return

        # El caso padre se escribe antes de insertar las filas: al hacerlo se
        # dispara el trace que limpia el estado, y el mensaje final quedaría
        # borrado si se hiciera al revés.
        crudo = caso_padre.strip()
        normalizado = normalizar_identificador_caso(crudo) if crudo else None
        caso_padre_cargado[0] = crudo
        caso_padre_cargado[1] = normalizado or ""
        if crudo:
            caso_var.set(normalizado or crudo)

        # Al cargar un lote nuevo se limpian los filtros para que todas las
        # filas recién cargadas queden visibles.
        filtro_estado.set("Todos")
        filtro_ci.set("")
        carga_en_bloque[0] = True
        mostrar_cargando(True, f"Cargando {len(casos)} registros…")
        for fila in list(filas):
            eliminar_fila(fila)
        _insertar_por_lotes(list(casos), len(casos))

    def _firma_detalles(detalles: list[tuple[str, str]]) -> tuple[tuple[str, str], ...]:
        return tuple(
            (ci.strip().casefold(), asunto.strip().casefold())
            for ci, asunto in detalles
        )

    def confirmar_duplicados(
        detalles: list[tuple[str, str]],
        accion_cancelar: str,
    ) -> bool:
        descripcion = describir_duplicados(detalles)
        if not descripcion:
            return True
        firma = _firma_detalles(detalles)
        if firma == duplicados_confirmados[0]:
            return True
        continuar = messagebox.askyesno(
            "Registros duplicados",
            f"{descripcion}\n\nPuedes continuar igualmente o {accion_cancelar.lower()}.",
            parent=ventana,
        )
        if continuar:
            duplicados_confirmados[0] = firma
        return continuar

    def _persistir_lote() -> None:
        """Guarda el estado del lote para poder reanudarlo si se cierra o falla."""
        if not lote_activo[0] or not filas:
            return
        caso = str(resultado.get("caso") or caso_var.get()).strip()
        tipo_actual = tipo.get()
        if not caso or tipo_actual not in {"Requerimiento", "Incidente"}:
            return
        lote = construir_lote(
            tipo_actual,
            caso,
            [
                (
                    fila["ci"].get().strip(),
                    fila["asunto"].get().strip(),
                    fila["status"],
                )
                for fila in filas
            ],
        )
        if not lote["filas"]:
            return
        if hay_trabajo_pendiente(lote):
            guardar_lote(lote)
        else:
            descartar_lote()

    def _cargar_lote_en_ui(lote: dict) -> None:
        """Carga en el formulario las filas y estados de un lote guardado."""
        tipo_guardado = lote.get("tipo")
        if tipo_guardado in {"Requerimiento", "Incidente"}:
            tipo.set(tipo_guardado)
            _pintar_opciones(opciones, tipo.get())
        caso_guardado = str(lote.get("caso_padre", "")).strip()
        caso_var.set(caso_guardado)
        resultado["tipo"] = tipo.get()
        resultado["caso"] = caso_guardado

        filtro_estado.set("Todos")
        filtro_ci.set("")
        carga_en_bloque[0] = True
        for fila in list(filas):
            eliminar_fila(fila)
        for item in lote.get("filas") or []:
            agregar_fila(desplazar_al_nuevo=False)
            fila = filas[-1]
            fila["ci"].set(str(item.get("ci", "")))
            fila["asunto"].set(str(item.get("asunto", "")))
            estado = str(item.get("estado", "pendiente"))
            simbolo, color = registros_panel.actualizar_estado(
                len(filas) - 1, estado
            )
            fila["status_widget"].configure(text=simbolo, fg=color)
        carga_en_bloque[0] = False
        detalles = registros_panel.detalles()
        resultado["detalles"] = detalles
        duplicados_confirmados[0] = _firma_detalles(detalles)
        actualizar_contador()
        actualizar_scroll()
        actualizar_boton()
        actualizar_panel_progreso()
        conteo = resumen_lote(lote)
        por_procesar = conteo["pendientes"] + conteo["fallidos"]
        actualizar_estado(
            f"Lote restaurado: {conteo['completados']} completados y "
            f"{por_procesar} por procesar.",
            "success",
        )

    def _ofrecer_reanudar_lote() -> None:
        """Al abrir la ventana ofrece retomar un lote que quedó sin terminar."""
        if proceso_iniciado:
            return
        try:
            if not ventana.winfo_exists():
                return
        except tk.TclError:
            return
        try:
            lote = cargar_lote()
        except Exception:
            lote = None
        if not lote or not hay_trabajo_pendiente(lote):
            if lote is not None:
                descartar_lote()
            return
        respuesta = messagebox.askyesnocancel(
            "Lote sin terminar",
            "Se encontró un lote que no terminó de procesarse.\n\n"
            f"{describir_lote(lote)}\n\n"
            "Sí: cargar y continuar con los registros pendientes.\n"
            "No: cargar solo para revisar.\n"
            "Cancelar: descartar el lote guardado.",
            parent=ventana,
        )
        if respuesta is None:
            descartar_lote()
            return
        _cargar_lote_en_ui(lote)
        if respuesta:
            reintentar_fallidos()

    def iniciar_lote(
        detalles: list[tuple[str, str]],
        indices_origen: list[int] | None = None,
    ) -> None:
        nonlocal proceso_iniciado, tipos_habilitados
        controlador.reiniciar()
        if tarea_reloj[0] is not None:
            try:
                ventana.after_cancel(tarea_reloj[0])
            except tk.TclError:
                pass
            tarea_reloj[0] = None
        proceso_iniciado = True
        proceso_activo[0] = True
        lote_activo[0] = True
        cierre_pendiente[0] = False
        inicio_operacion[0] = time.monotonic()
        accion_actual[0] = "Preparando la sesión de Aranda"
        if boton_cancelar is not None:
            boton_cancelar.configure(text="Cancelar", state="normal")
        if barra_acciones is not None:
            barra_acciones.iniciar()
        if caso_padre_panel is not None and tipos_habilitados:
            caso_padre_panel.bloquear(_pintar_opciones)
        tipos_habilitados = False
        for habilitar in habilitadores_excel:
            habilitar(False)
        for fila in filas:
            fila["ci_widget"].configure(state="disabled")
            fila["asunto_widget"].configure(state="disabled")
            fila["delete_button"].configure(state="disabled")
        actualizar_estado(
            "El navegador se está preparando. Puedes cancelar la sesión desde aquí.",
            "success",
        )
        _persistir_lote()
        actualizar_panel_progreso()
        _iniciar_animacion_paso_03()
        _actualizar_reloj()
        if on_continuar is not None:
            on_continuar(
                tipo.get(),
                resultado["caso"],
                detalles,
                cancel_event,
                notificar_fin,
                notificar_estado,
                notificar_progreso,
                indices_origen,
                controlador.pausa_event,
            )

    def confirmar() -> None:
        if proceso_iniciado:
            return
        caso = normalizar_identificador_caso(caso_var.get())
        detalles = registros_panel.detalles()
        errores = validar_lote(tipo.get(), caso_var.get(), detalles)
        if errores:
            mensaje = "\n".join(errores)
            actualizar_estado("Hay datos que debes corregir antes de continuar.", "danger")
            messagebox.showerror("Lote inválido", mensaje, parent=ventana)
            if normalizar_identificador_caso(caso_var.get()) is None:
                campo_caso.focus_set()
            return
        assert caso is not None
        if not confirmar_duplicados(detalles, "cancelar"):
            actualizar_estado("Revisa los registros duplicados antes de continuar.", "danger")
            return

        resultado["tipo"] = tipo.get()
        resultado["caso"] = caso
        resultado["detalles"] = detalles
        try:
            actualizar_preferencias(tipo=tipo.get())
        except OSError:
            pass

        if on_continuar is None:
            ventana.destroy()
            return
        pendientes = [
            indice
            for indice, fila in enumerate(filas)
            if fila["status"] != "completado"
        ]
        if not pendientes:
            messagebox.showinfo(
                "Lote completado",
                "Todos los registros de este lote ya están completados.",
                parent=ventana,
            )
            return
        if len(pendientes) == len(filas):
            iniciar_lote(detalles)
        else:
            iniciar_lote([detalles[i] for i in pendientes], pendientes)

    def reintentar_fallidos() -> None:
        indices = [
            indice
            for indice, fila in enumerate(filas)
            if fila["status"] in {"fallido", "pendiente"}
        ]
        if not indices:
            return
        capa_resumen.place_forget()
        filtro_estado.set("Todos")
        filtro_ci.set("")
        for indice in indices:
            fila = filas[indice]
            fila["status"] = "pendiente"
            fila["status_widget"].configure(text="•", fg=COLORS["muted"])
        aplicar_filtro()
        actualizar_panel_progreso()
        detalles = [
            (filas[indice]["ci"].get().strip(), filas[indice]["asunto"].get().strip())
            for indice in indices
        ]
        iniciar_lote(detalles, indices)

    def alternar_pausa() -> None:
        if not proceso_activo[0]:
            return
        if controlador.esta_pausado():
            controlador.reanudar()
            if boton_pausar is not None:
                boton_pausar.configure(text="Pausar")
            actualizar_estado("Reanudando el lote…", "success")
        else:
            controlador.solicitar_pausa()
            if boton_pausar is not None:
                boton_pausar.configure(text="Reanudar")
            actualizar_estado(
                "Pausa solicitada: el lote se detendrá al terminar el "
                "registro actual.",
                "success",
            )

    def cancelar() -> None:
        if proceso_activo[0]:
            if cierre_pendiente[0]:
                if messagebox.askyesno(
                    "Cerrar AutoCase",
                    "La automatización aún se está deteniendo y el navegador "
                    "terminará de cerrarse en segundo plano.\n\n"
                    "¿Cerrar la ventana de todos modos?",
                    parent=ventana,
                ):
                    ventana.destroy()
                return
            if not messagebox.askyesno(
                "Cancelar automatización",
                "La automatización se detendrá al terminar la operación actual "
                "y la ventana se cerrará automáticamente.\n\n"
                "¿Deseas cancelar?",
                parent=ventana,
            ):
                return
            cierre_pendiente[0] = True
            controlador.solicitar_cancelacion()
            actualizar_estado(
                "Cancelación solicitada. El navegador se detendrá al terminar "
                "la operación actual…",
                "danger",
            )
            if boton_cancelar is not None:
                boton_cancelar.configure(text="Cancelando…", state="disabled")
            _detener_animacion_paso_03(False)
            return
        ventana.destroy()

    # Layout base: barra lateral + área principal.
    ventana.grid_rowconfigure(0, weight=1)
    ventana.grid_columnconfigure(1, weight=1)

    _ANCHO_SIDEBAR = 265
    _ANCHO_SIDEBAR_MINI = 82
    _sidebar_abierta = [False]        # empieza colapsada
    _ultimo_estado_zoom = [False]

    barra_lateral = tk.Frame(ventana, bg=COLORS["sidebar"], width=_ANCHO_SIDEBAR_MINI)
    barra_lateral.grid(row=0, column=0, sticky="nsew")
    barra_lateral.grid_propagate(False)

    # ── Contenido MINI (visible cuando está colapsada) ──────────────────────
    _contenido_mini = tk.Frame(barra_lateral, bg=COLORS["sidebar"])
    _contenido_mini.pack(fill="both", expand=True)

    boton_mini = tk.Label(
        _contenido_mini, text="☰",
        bg=COLORS["sidebar"], fg=COLORS["sidebar_text"],
        font=(FONT, 19, "bold"), cursor="hand2",
        padx=12, pady=10,
    )
    boton_mini.pack(pady=(3, 0))

    tk.Label(
        _contenido_mini,
        image=_cargar_logo(42),
        bg=COLORS["sidebar"],
    ).pack(pady=(4, 12))

    tk.Frame(_contenido_mini, bg=COLORS["sidebar_line"], height=1).pack(fill="x", padx=12, pady=(0, 14))

    _mini_badge_01 = tk.Label(
        _contenido_mini, text="01",
        bg=COLORS["primary"], fg="white",
        font=(FONT, 8, "bold"), width=3, pady=5,
    )
    _mini_badge_01.pack(pady=(0, 10))
    _mini_badge_02 = tk.Label(
        _contenido_mini, text="02",
        bg=COLORS["primary"], fg="white",
        font=(FONT, 8, "bold"), width=3, pady=5,
    )
    _mini_badge_02.pack(pady=(0, 10))
    _mini_badge_03 = tk.Label(
        _contenido_mini, text="03",
        bg=COLORS["sidebar_inactive"], fg="white",
        font=(FONT, 8, "bold"), width=3, pady=5,
    )
    _mini_badge_03.pack(pady=(0, 10))

    # ── Contenido COMPLETO (visible cuando está expandida) ───────────────────
    _contenido_sidebar = tk.Frame(barra_lateral, bg=COLORS["sidebar"])
    # no se empaqueta al inicio; _toggle_sidebar lo mostrará cuando haga falta

    # Fila con el botón de cerrar (✕) en el modo expandido
    fila_top_sidebar = tk.Frame(_contenido_sidebar, bg=COLORS["sidebar"])
    fila_top_sidebar.pack(fill="x", anchor="w")
    _btn_cerrar = tk.Label(
        fila_top_sidebar, text="✕",
        bg=COLORS["sidebar"], fg=COLORS["sidebar_text"],
        font=(FONT, 18, "bold"), cursor="hand2",
        padx=13, pady=9,
    )
    _btn_cerrar.pack(side="left")

    tk.Label(
        _contenido_sidebar,
        image=_cargar_logo(220),
        bg=COLORS["sidebar"], fg="white",
    ).pack(fill="x", pady=(2, 10))

    tk.Frame(_contenido_sidebar, bg=COLORS["sidebar_line"], height=1).pack(fill="x", padx=28, pady=18)

    _crear_paso(_contenido_sidebar, "01", "Caso padre", "Selecciona el tipo de caso", activo=True)
    _crear_paso(_contenido_sidebar, "02", "Detalles", "Añade los activos y asuntos", activo=True)
    _widgets_paso_03 = _crear_paso(_contenido_sidebar, "03", "Confirmación", "Revisa antes de abrir el formulario", activo=False)

    # ── Toggle ───────────────────────────────────────────────────────────────
    def _toggle_sidebar(expandir: bool | None = None) -> None:
        objetivo = (not _sidebar_abierta[0]) if expandir is None else expandir
        if objetivo == _sidebar_abierta[0]:
            return
        if objetivo:
            _contenido_mini.pack_forget()
            barra_lateral.configure(width=_ANCHO_SIDEBAR)
            _contenido_sidebar.pack(fill="both", expand=True)
        else:
            _contenido_sidebar.pack_forget()
            barra_lateral.configure(width=_ANCHO_SIDEBAR_MINI)
            _contenido_mini.pack(fill="both", expand=True)
        _sidebar_abierta[0] = objetivo

    # La "A" y el botón ✕ sirven como palancas manuales
    boton_mini.bind("<Button-1>", lambda _e: _toggle_sidebar(True))
    _btn_cerrar.bind("<Button-1>", lambda _e: _toggle_sidebar(False))

    # ── Auto-detectar maximizado ─────────────────────────────────────────────
    def _check_zoom() -> None:
        if not ventana.winfo_exists():
            return
        zoomed = ventana.wm_state() == "zoomed"
        if zoomed != _ultimo_estado_zoom[0]:
            _ultimo_estado_zoom[0] = zoomed
            _toggle_sidebar(expandir=zoomed)
        try:
            ventana.after(300, _check_zoom)
        except tk.TclError:
            pass

    ventana.after(300, _check_zoom)

    # Cola y lógica de animación para el paso 03
    _spinner_frames = ["◌", "◎", "●", "◎"]
    _spinner_idx = [0]
    _spinner_job: list[str | None] = [None]
    _spinner_activo = [False]

    def _animar_paso_03() -> None:
        if not _spinner_activo[0] or not ventana.winfo_exists():
            _spinner_job[0] = None
            return
        frame = _spinner_frames[_spinner_idx[0] % len(_spinner_frames)]
        _widgets_paso_03["num"].configure(text=frame, bg=COLORS["warning"])
        _widgets_paso_03["titulo"].configure(text="En proceso…", fg=COLORS["sidebar_text"])
        _widgets_paso_03["desc"].configure(text="Creando caso hijo…")
        _mini_badge_03.configure(text=frame, bg=COLORS["warning"])
        _spinner_idx[0] += 1
        try:
            _spinner_job[0] = ventana.after(400, _animar_paso_03)
        except tk.TclError:
            _spinner_job[0] = None

    def _iniciar_animacion_paso_03() -> None:
        _spinner_activo[0] = True
        _animar_paso_03()

    def _detener_animacion_paso_03(exito: bool) -> None:
        _spinner_activo[0] = False
        if _spinner_job[0] is not None:
            try:
                ventana.after_cancel(_spinner_job[0])
            except tk.TclError:
                pass
            _spinner_job[0] = None
        if exito:
            _widgets_paso_03["num"].configure(text="✓", bg=COLORS["success"])
            _widgets_paso_03["titulo"].configure(text="Completado", fg=COLORS["sidebar_text"])
            _widgets_paso_03["desc"].configure(text="El caso hijo fue creado.")
            _mini_badge_03.configure(text="✓", bg=COLORS["success"])
        else:
            _widgets_paso_03["num"].configure(text="✗", bg=COLORS["danger"])
            _widgets_paso_03["titulo"].configure(text="Error", fg=COLORS["sidebar_text"])
            _widgets_paso_03["desc"].configure(text="Revisa el navegador.")
            _mini_badge_03.configure(text="✗", bg=COLORS["danger"])

    def _procesar_evento_ui(evento: tuple) -> bool:
        """Procesa un evento; devuelve False si la ventana debe cerrarse."""
        if evento[0] == "fin":
            _persistir_lote()
            lote_activo[0] = False
            proceso_activo[0] = False
            if barra_acciones is not None:
                barra_acciones.finalizar()
            if tarea_reloj[0] is not None:
                try:
                    ventana.after_cancel(tarea_reloj[0])
                except tk.TclError:
                    pass
                tarea_reloj[0] = None
            accion_actual[0] = "Proceso finalizado"
            actualizar_panel_progreso()
            exito_global = bool(filas) and all(
                fila["status"] == "completado" for fila in filas
            )
            _detener_animacion_paso_03(exito_global)
            if cierre_pendiente[0]:
                ventana.destroy()
                return False
            _avisar_fin_escritorio(ventana)
            resumen_fin = evento[2] if len(evento) > 2 else None
            if not os.getenv("AUTOCASE_SIN_NOTIFICACIONES"):
                try:
                    titulo, mensaje = texto_resumen_notificacion(
                        bool(evento[1]), resumen_fin
                    )
                    mostrar_notificacion(ventana, titulo, mensaje)
                except Exception:
                    pass
            mostrar_resumen_final(evento[1], resumen_fin)
        elif evento[0] == "estado":
            actualizar_estado_fila(evento[1], evento[2], evento[3])
            # Guardar solo al cerrar un estado: "procesando" equivale a
            # pendiente si la aplicación se interrumpe en ese instante.
            if evento[3] != "procesando":
                _persistir_lote()
        elif evento[0] == "progreso":
            accion_actual[0] = evento[1]
            actualizar_panel_progreso()
        elif evento[0] == "excel":
            terminar_carga_excel(
                evento[1], evento[2], evento[3] if len(evento) > 3 else ""
            )
        elif evento[0] == "actualizacion":
            info = evento[1]
            if info is not None:
                actualizacion_disponible[0] = info
                if boton_actualizar is not None:
                    boton_actualizar.configure(
                        text=f"Actualizar a v{info.version}"
                    )
                    boton_actualizar.state(["!disabled"])
                    if boton_acerca is not None:
                        boton_actualizar.pack(
                            side="left", padx=(0, 10), before=boton_acerca
                        )
                    else:
                        boton_actualizar.pack(side="left", padx=(0, 10))
        elif evento[0] == "actualizacion_progreso":
            descargado, total = evento[1], evento[2]
            if total and total > 0:
                porcentaje = min(100, int(descargado * 100 / total))
                actualizar_estado(
                    f"Descargando actualización… {porcentaje}%", "muted"
                )
            else:
                actualizar_estado("Descargando actualización…", "muted")
        elif evento[0] == "actualizacion_lista":
            descargando_actualizacion[0] = False
            ruta = evento[1]
            if messagebox.askyesno(
                "Instalar actualización",
                "La actualización se descargó correctamente.\n\n"
                "Se abrirá el instalador y AutoCase se cerrará para "
                "completarla. ¿Continuar?",
                parent=ventana,
            ):
                try:
                    lanzar_instalador(ruta)
                except Exception:
                    if boton_actualizar is not None:
                        boton_actualizar.state(["!disabled"])
                    messagebox.showerror(
                        "Actualización",
                        "No se pudo abrir el instalador descargado.",
                        parent=ventana,
                    )
                    actualizar_estado(
                        "No se pudo iniciar el instalador.", "danger"
                    )
                else:
                    actualizar_estado("Abriendo el instalador…", "success")
                    ventana.after(250, ventana.destroy)
                    return False
            else:
                if boton_actualizar is not None:
                    boton_actualizar.state(["!disabled"])
                actualizar_estado("Actualización cancelada.", "muted")
        elif evento[0] == "actualizacion_error":
            descargando_actualizacion[0] = False
            if boton_actualizar is not None:
                boton_actualizar.state(["!disabled"])
            messagebox.showerror(
                "Actualización",
                evento[1]
                if len(evento) > 1
                else "No se pudo descargar la actualización.",
                parent=ventana,
            )
            actualizar_estado("No se pudo descargar la actualización.", "danger")
        return True

    def _procesar_cola_ui() -> None:
        try:
            if not ventana.winfo_exists():
                return
        except tk.TclError:
            return
        try:
            while True:
                evento = next(controlador.extraer_eventos(), None)
                if evento is None:
                    break
                try:
                    if not _procesar_evento_ui(evento):
                        return
                except Exception:
                    # Un error en un evento no debe detener la cola: si se
                    # detuviera, los contadores y el resumen final quedarían
                    # congelados aunque el reloj siguiera avanzando.
                    print("No se pudo procesar un evento de la interfaz:")
                    traceback.print_exc()
        finally:
            try:
                if ventana.winfo_exists():
                    ventana.after(200, _procesar_cola_ui)
            except tk.TclError:
                pass

    ventana.after(200, _procesar_cola_ui)

    def notificar_fin(exito: bool, resumen: dict | None = None) -> None:
        controlador.notificar_fin(exito, resumen)

    def notificar_estado(indice: int, exito: bool, estado: str) -> None:
        controlador.notificar_estado(indice, exito, estado)

    def notificar_progreso(accion: str) -> None:
        controlador.notificar_progreso(accion)

    def _buscar_actualizacion_en_hilo() -> None:
        try:
            info = obtener_ultima_actualizacion()
        except ErrorActualizacion:
            return
        except Exception:
            return
        if info is not None:
            controlador.notificar_actualizacion(info)

    def iniciar_descarga_actualizacion() -> None:
        info = actualizacion_disponible[0]
        if info is None or descargando_actualizacion[0]:
            return
        if proceso_activo[0]:
            messagebox.showwarning(
                "Actualización",
                "Espera a que termine la automatización actual antes de actualizar.",
                parent=ventana,
            )
            return
        if not messagebox.askyesno(
            "Actualizar AutoCase",
            f"Hay una versión nueva disponible: v{info.version}.\n\n"
            "¿Descargarla e instalar la actualización ahora?",
            parent=ventana,
        ):
            return
        descargando_actualizacion[0] = True
        if boton_actualizar is not None:
            boton_actualizar.state(["disabled"])
        actualizar_estado("Descargando actualización…", "muted")

        def descargar() -> None:
            try:
                ruta = descargar_actualizacion(
                    info,
                    progreso=lambda descargado, total: (
                        controlador.notificar_actualizacion_progreso(
                            descargado, total
                        )
                    ),
                )
            except ErrorActualizacion as error:
                controlador.notificar_actualizacion_error(str(error))
            except Exception:
                controlador.notificar_actualizacion_error(
                    "No se pudo descargar la actualización."
                )
            else:
                controlador.notificar_actualizacion_lista(str(ruta))

        threading.Thread(
            target=descargar,
            name="descarga-actualizacion",
            daemon=True,
        ).start()

    area_principal = tk.Frame(ventana, bg=COLORS["app_bg"])
    area_principal.grid(row=0, column=1, sticky="nsew")
    area_principal.grid_rowconfigure(1, weight=1)
    area_principal.grid_columnconfigure(0, weight=1)

    encabezado = tk.Frame(area_principal, bg=COLORS["app_bg"])
    encabezado.grid(row=0, column=0, sticky="ew", padx=42, pady=(32, 22))

    acciones_excel = tk.Frame(encabezado, bg=COLORS["app_bg"])
    acciones_excel.pack(side="right", padx=(24, 0))

    boton_plantilla, habilitar_plantilla = _crear_boton_excel(
        acciones_excel, "xlsx.png", "Plantilla", descargar_plantilla
    )
    boton_plantilla.pack(side="left", padx=(0, 8))
    boton_cargar, habilitar_cargar = _crear_boton_excel(
        acciones_excel, "cargar.png", "Cargar Excel", cargar_excel
    )
    boton_cargar.pack(side="left")
    habilitadores_excel.extend((habilitar_plantilla, habilitar_cargar))

    titulos = tk.Frame(encabezado, bg=COLORS["app_bg"])
    titulos.pack(side="left")

    tk.Label(
        titulos,
        text="CREAR CASOS HIJOS",
        bg=COLORS["app_bg"],
        fg=COLORS["primary"],
        font=(FONT, 9, "bold"),
    ).pack(anchor="w")
    tk.Label(
        titulos,
        text="Completa la información del caso",
        bg=COLORS["app_bg"],
        fg=COLORS["ink"],
        font=(FONT, 24, "bold"),
    ).pack(anchor="w", pady=(4, 3))
    tk.Label(
        titulos,
        text="Relaciona uno o varios elementos con el caso padre de Aranda.",
        bg=COLORS["app_bg"],
        fg=COLORS["muted"],
        font=(FONT, 10),
    ).pack(anchor="w")

    contenido_principal = tk.Frame(area_principal, bg=COLORS["app_bg"])
    contenido_principal.grid(row=1, column=0, sticky="nsew", padx=42)
    contenido_principal.grid_columnconfigure(0, weight=1)
    # La tarjeta de detalles ocupa el espacio flexible y el pie queda estable.
    contenido_principal.grid_rowconfigure(1, weight=1)

    # Sección del caso padre.
    tarjeta_padre = tk.Frame(
        contenido_principal,
        bg=COLORS["surface"],
        highlightthickness=1,
        highlightbackground=COLORS["line"],
    )
    tarjeta_padre.grid(
        row=0,
        column=0,
        sticky="w",
        pady=(0, 14),
    )

    tarjeta_padre.grid_columnconfigure(0, weight=0)
    tarjeta_padre.grid_columnconfigure(1, weight=1)

    tk.Label(
        tarjeta_padre,
        text="01",
        bg=COLORS["primary"],
        fg="white",
        font=(FONT, 10, "bold"),
        width=4,
        pady=12,
    ).grid(
        row=0,
        column=0,
        sticky="ns",
        padx=(0, 18),
    )

    grupo_caso = tk.Frame(
        tarjeta_padre,
        bg=COLORS["surface"],
    )
    grupo_caso.grid(
        row=0,
        column=1,
        sticky="ew",
        padx=(0, 20),
        pady=12,
    )
    grupo_caso.grid_columnconfigure(3, weight=1)

    tk.Label(
        grupo_caso,
        text="El caso padre es:",
        bg=COLORS["surface"],
        fg=COLORS["ink"],
        font=(FONT, 11, "bold"),
    ).grid(row=0, column=0, sticky="w", padx=(0, 12))

    selector = tk.Frame(
        grupo_caso,
        bg=COLORS["surface"],
    )
    selector.grid(row=0, column=1, sticky="w", padx=(0, 8))

    for indice, (valor, etiqueta, nombre_imagen) in enumerate((
        ("Requerimiento", "Requerimiento", "requerimiento.png"),
        ("Incidente", "Incidente", "incidente.png"),
    )):
        if indice:
            tk.Label(
                selector,
                text="o",
                bg=COLORS["surface"],
                fg=COLORS["muted"],
                font=(FONT, 10, "bold"),
            ).pack(side="left", padx=(0, 8))
        opciones[valor] = _crear_opcion_tipo(
            selector,
            valor,
            etiqueta,
            nombre_imagen,
            lambda valor=valor: seleccionar_tipo(valor),
        )

    tk.Label(
        grupo_caso,
        text="#",
        bg=COLORS["surface"],
        fg=COLORS["muted"],
        font=(FONT, 12, "bold"),
    ).grid(row=0, column=2, sticky="w", padx=(2, 8))

    campo_caso = ttk.Entry(
        grupo_caso,
        textvariable=caso_var,
        style="Field.TEntry",
        width=26,
        validate="key",
        validatecommand=(
            ventana.register(lambda propuesta: limitar_longitud(propuesta, 18)),
            "%P",
        ),
    )
    campo_caso.grid(row=0, column=3, sticky="ew", padx=(0, 12))
    caso_padre_panel = CasoPadrePanel(
        tipo,
        caso_var,
        campo_caso,
        opciones,
        seleccionar_tipo,
    )
    caso_var.trace_add("write", lambda *_: (limpiar_estado(), actualizar_boton()))

    # Sección de detalles.
    tarjeta_detalles = tk.Frame(
        contenido_principal,
        bg=COLORS["surface"],
        highlightthickness=1,
        highlightbackground=COLORS["line"],
    )
    tarjeta_detalles.grid(row=1, column=0, sticky="nsew", pady=(0, 14))
    tarjeta_detalles.grid_rowconfigure(3, weight=1)
    tarjeta_detalles.grid_columnconfigure(0, weight=1)

    encabezado_detalles = tk.Frame(tarjeta_detalles, bg=COLORS["surface"])
    encabezado_detalles.grid(row=0, column=0, sticky="ew", padx=20, pady=(17, 12))
    tk.Label(
        encabezado_detalles,
        text="02",
        bg=COLORS["primary_soft"],
        fg=COLORS["primary_dark"],
        font=(FONT, 10, "bold"),
        width=4,
        pady=6,
    ).pack(side="left", padx=(0, 12))
    textos_detalles = tk.Frame(encabezado_detalles, bg=COLORS["surface"])
    textos_detalles.pack(side="left")
    tk.Label(
        textos_detalles,
        text="Detalles relacionados",
        bg=COLORS["surface"],
        fg=COLORS["ink"],
        font=(FONT, 11, "bold"),
    ).pack(anchor="w")
    tk.Label(
        textos_detalles,
        text="Añade los elementos que deben incluirse en el caso hijo.",
        bg=COLORS["surface"],
        fg=COLORS["muted"],
        font=(FONT, 9),
    ).pack(anchor="w", pady=(2, 0))
    filtro_ci_entry = ttk.Entry(
        encabezado_detalles,
        textvariable=filtro_ci,
        style="Field.TEntry",
        width=16,
    )
    filtro_ci_entry.pack(side="right", padx=(8, 0))
    ttk.Label(encabezado_detalles, text="CI:", style="Status.TLabel").pack(
        side="right",
    )
    filtro_estado_combo = ttk.Combobox(
        encabezado_detalles,
        textvariable=filtro_estado,
        values=("Todos", "Procesando", "Completados", "Fallidos", "Cancelados", "Pendientes"),
        state="readonly",
        width=13,
    )
    filtro_estado_combo.pack(side="right", padx=(8, 0))
    ttk.Label(encabezado_detalles, text="Filtrar:", style="Status.TLabel").pack(
        side="right",
    )
    filtro_ci.trace_add("write", aplicar_filtro)
    filtro_estado.trace_add("write", aplicar_filtro)

    panel_progreso = tk.Frame(
        tarjeta_detalles,
        bg=COLORS["surface_alt"],
        highlightthickness=1,
        highlightbackground=COLORS["line"],
    )
    panel_progreso.grid(row=4, column=0, sticky="ew", padx=20, pady=(0, 10))

    encabezado_progreso = tk.Frame(panel_progreso, bg=COLORS["surface_alt"])
    encabezado_progreso.pack(fill="x", padx=12, pady=(9, 6))
    etiqueta_progreso = tk.Label(
        encabezado_progreso,
        text="Progreso del lote",
        bg=COLORS["surface_alt"],
        fg=COLORS["ink"],
        font=(FONT, 9, "bold"),
        anchor="w",
    )
    etiqueta_progreso.pack(side="left")
    etiqueta_tiempo = tk.Label(
        encabezado_progreso,
        text="Tiempo: 00:00",
        bg=COLORS["surface_alt"],
        fg=COLORS["muted"],
        font=(FONT, 9, "bold"),
        anchor="e",
    )
    etiqueta_tiempo.pack(side="right")

    fila_estadisticas = tk.Frame(panel_progreso, bg=COLORS["surface_alt"])
    fila_estadisticas.pack(fill="x", padx=12)
    for clave, titulo, color_valor in (
        ("procesados", "Procesados", COLORS["primary_dark"]),
        ("completados", "Completados", COLORS["success"]),
        ("fallidos", "Fallidos", COLORS["danger"]),
        ("en_curso", "En curso", COLORS["warning"]),
        ("pendientes", "Pendientes", COLORS["muted"]),
        ("cancelados", "Cancelados", COLORS["muted"]),
    ):
        tarjeta_estadistica = tk.Frame(
            fila_estadisticas,
            bg=COLORS["surface"],
            highlightthickness=1,
            highlightbackground=COLORS["line"],
        )
        tarjeta_estadistica.pack(
            side="left", fill="x", expand=True, padx=(0, 6)
        )
        valor_estadistica = tk.Label(
            tarjeta_estadistica,
            text="0",
            bg=COLORS["surface"],
            fg=color_valor,
            font=(FONT, 12, "bold"),
            anchor="w",
        )
        valor_estadistica.pack(fill="x", padx=9, pady=(5, 0))
        tk.Label(
            tarjeta_estadistica,
            text=titulo,
            bg=COLORS["surface"],
            fg=COLORS["muted"],
            font=(FONT, 8),
            anchor="w",
        ).pack(fill="x", padx=9, pady=(0, 5))
        estadisticas_widgets[clave] = valor_estadistica

    barra_progreso = ttk.Progressbar(
        panel_progreso,
        mode="determinate",
        style="Progress.Horizontal.TProgressbar",
        maximum=1,
        value=0,
    )
    barra_progreso.pack(fill="x", padx=12, pady=(8, 4))
    etiqueta_ultima_accion = tk.Label(
        panel_progreso,
        text="Última acción: Esperando inicio",
        bg=COLORS["surface_alt"],
        fg=COLORS["muted"],
        font=(FONT, 9),
        anchor="w",
    )
    etiqueta_ultima_accion.pack(fill="x", padx=12, pady=(0, 8))
    actualizar_panel_progreso()

    cabecera_tabla = tk.Frame(tarjeta_detalles, bg=COLORS["surface_alt"], height=34)
    cabecera_tabla.grid(row=2, column=0, sticky="ew", padx=20)
    cabecera_tabla.grid_propagate(False)
    cabecera_tabla.grid_columnconfigure(0, minsize=30)
    cabecera_tabla.grid_columnconfigure(1, minsize=40)
    cabecera_tabla.grid_columnconfigure(2, minsize=180)
    cabecera_tabla.grid_columnconfigure(3, weight=3, minsize=180)
    cabecera_tabla.grid_columnconfigure(4, minsize=90)
    tk.Label(cabecera_tabla, text="", bg=COLORS["surface_alt"]).grid(row=0, column=0, sticky="nsew")
    tk.Label(cabecera_tabla, text="", bg=COLORS["surface_alt"]).grid(row=0, column=1, sticky="nsew")
    tk.Label(
        cabecera_tabla, text="CI / ACTIVO", bg=COLORS["surface_alt"],
        fg=COLORS["muted"], font=(FONT, 8, "bold"), anchor="center",
    ).grid(row=0, column=2, sticky="ew", pady=(6, 0))
    tk.Label(
        cabecera_tabla, text="ASUNTO", bg=COLORS["surface_alt"],
        fg=COLORS["muted"], font=(FONT, 8, "bold"), anchor="center",
    ).grid(row=0, column=3, sticky="ew", pady=(6, 0))

    lista_contenedor = tk.Frame(tarjeta_detalles, bg=COLORS["surface"])
    lista_contenedor.grid(row=3, column=0, sticky="nsew", padx=20)
    lista_contenedor.grid_rowconfigure(0, weight=1)
    lista_contenedor.grid_columnconfigure(0, weight=1)

    canvas = tk.Canvas(lista_contenedor, bg=COLORS["surface"], highlightthickness=0, bd=0)
    scrollbar = ttk.Scrollbar(
        lista_contenedor,
        orient="vertical",
        command=canvas.yview,
        style="Modern.Vertical.TScrollbar",
    )
    canvas.configure(yscrollcommand=scrollbar.set)
    canvas.grid(row=0, column=0, sticky="nsew")
    scrollbar.grid(row=0, column=1, sticky="ns")

    contenedor_filas = tk.Frame(canvas, bg=COLORS["surface"])
    ventana_canvas = canvas.create_window((0, 0), window=contenedor_filas, anchor="nw")
    contenedor_filas.pack_propagate(True)

    def ajustar_ancho(event: tk.Event) -> None:
        canvas.itemconfigure(ventana_canvas, width=event.width)

    contenedor_filas.bind("<Configure>", lambda _event: actualizar_scroll())
    canvas.bind("<Configure>", lambda event: (ajustar_ancho(event), actualizar_scroll()))
    canvas.bind_all("<MouseWheel>", activar_scroll, add="+")
    canvas.bind_all("<Button-4>", activar_scroll, add="+")
    canvas.bind_all("<Button-5>", activar_scroll, add="+")

    barra_agregar = tk.Frame(tarjeta_detalles, bg=COLORS["surface"])
    barra_agregar.grid(row=5, column=0, sticky="ew", padx=20, pady=(0, 17))
    boton_agregar = ttk.Button(
        barra_agregar,
        text="＋  Agregar registro",
        style="Add.TButton",
        command=agregar_fila,
    )
    boton_agregar.pack(side="left")
    etiqueta_contador = ttk.Label(
        barra_agregar,
        text="0 registros",
        style="Count.TLabel",
    )
    etiqueta_contador.pack(side="right")

    # Estado y acciones.
    pie = tk.Frame(area_principal, bg=COLORS["app_bg"])
    pie.grid(row=2, column=0, sticky="ew", padx=42, pady=(0, 28))
    pie.grid_columnconfigure(0, weight=1)
    etiqueta_estado = ttk.Label(pie, textvariable=estado_var, style="Status.TLabel")
    etiqueta_estado.grid(row=0, column=0, sticky="w")
    acciones = tk.Frame(pie, bg=COLORS["app_bg"])
    acciones.grid(row=0, column=1, sticky="e")
    boton_acerca = ttk.Button(
        acciones,
        text="Acerca de",
        style="Secondary.TButton",
        command=lambda: _mostrar_acerca_de(ventana),
    )
    boton_acerca.pack(side="left", padx=(0, 10))
    boton_actualizar = ttk.Button(
        acciones,
        text="Actualizar",
        style="Secondary.TButton",
        command=iniciar_descarga_actualizacion,
    )
    # Este botón solo aparece cuando hay una versión nueva disponible.
    boton_pausar = ttk.Button(
        acciones,
        text="Pausar",
        style="Secondary.TButton",
        command=alternar_pausa,
        state="disabled",
    )
    boton_pausar.pack(side="left", padx=(0, 10))
    boton_cancelar = ttk.Button(
        acciones,
        text="Cancelar",
        style="Secondary.TButton",
        command=cancelar,
    )
    boton_cancelar.pack(side="left", padx=(0, 10))
    boton_continuar = ttk.Button(acciones, text="Continuar  →", style="Primary.TButton", command=confirmar, state="disabled")
    boton_continuar.pack(side="left")
    barra_acciones = BarraAcciones(
        boton_continuar,
        boton_cancelar,
        boton_agregar,
        boton_pausar,
    )

    agregar_fila(desplazar_al_nuevo=False)
    _pintar_opciones(opciones, tipo.get())
    campo_caso.focus_set()
    ventana.bind("<Escape>", lambda _event: cancelar())
    ventana.bind("<Return>", lambda _event: confirmar())
    ventana.bind("<F1>", lambda _event: _mostrar_acerca_de(ventana))
    ventana.protocol("WM_DELETE_WINDOW", cancelar)
    ventana.after_idle(actualizar_scroll)

    # Si quedó un lote sin terminar, se ofrece retomarlo al abrir la ventana.
    ventana.after(350, _ofrecer_reanudar_lote)

    # Búsqueda automática de actualizaciones en segundo plano (solo Windows).
    if os.name == "nt" and not os.getenv("AUTOCASE_SIN_ACTUALIZACIONES"):
        def _lanzar_busqueda() -> None:
            threading.Thread(
                target=_buscar_actualizacion_en_hilo,
                name="buscar-actualizacion",
                daemon=True,
            ).start()

        ventana.after(900, _lanzar_busqueda)

    ventana.mainloop()

    if not resultado["tipo"] or not resultado["caso"] or not resultado["detalles"]:
        return None
    return resultado["tipo"], resultado["caso"], resultado["detalles"]


def _configurar_estilos(style: ttk.Style) -> None:
    style.configure(
        "Modern.Vertical.TScrollbar",
        troughcolor=COLORS["surface_alt"],
        background=COLORS["line_dark"],
        bordercolor=COLORS["surface_alt"],
        lightcolor=COLORS["surface_alt"],
        darkcolor=COLORS["surface_alt"],
        arrowcolor=COLORS["muted"],
        relief="flat",
        arrowsize=0,
        width=8,
    )
    style.map(
        "Modern.Vertical.TScrollbar",
        background=[("active", COLORS["primary"]), ("pressed", COLORS["primary_dark"])],
    )
    style.configure("Field.TEntry", fieldbackground=COLORS["surface"], foreground=COLORS["ink"], bordercolor=COLORS["line_dark"], lightcolor=COLORS["line_dark"], darkcolor=COLORS["line_dark"], padding=(11, 9), font=(FONT, 10))
    style.map("Field.TEntry", bordercolor=[("focus", COLORS["primary"])], lightcolor=[("focus", COLORS["primary"])], darkcolor=[("focus", COLORS["primary"])])
    style.configure(
        "Primary.TButton",
        background="#C56B45",
        foreground="white",
        borderwidth=0,
        padding=(19, 10),
        font=(FONT, 10, "bold"),
    )
    style.map("Primary.TButton", background=[("active", COLORS["primary_dark"]), ("disabled", "#D8C7BD")], foreground=[("disabled", "#FFF8F4")])
    style.configure("Secondary.TButton", background=COLORS["surface"], foreground=COLORS["muted"], bordercolor=COLORS["line_dark"], padding=(16, 9), font=(FONT, 10, "bold"))
    style.map("Secondary.TButton", background=[("active", COLORS["surface_alt"])], foreground=[("active", COLORS["ink"])])
    style.configure("Quiet.TButton", background=COLORS["surface"], foreground=COLORS["danger"], borderwidth=0, padding=(8, 6), font=(FONT, 9))
    style.map("Quiet.TButton", foreground=[("active", COLORS["primary_dark"])])
    style.configure("Add.TButton", background=COLORS["surface"], foreground=COLORS["primary"], bordercolor=COLORS["primary"], padding=(10, 7), font=(FONT, 9, "bold"))
    style.map("Add.TButton", background=[("active", COLORS["primary_soft"])])
    style.configure("Status.TLabel", background=COLORS["app_bg"], foreground=COLORS["muted"], font=(FONT, 9))
    style.configure("Count.TLabel", background=COLORS["primary_soft"], foreground=COLORS["primary_dark"], padding=(9, 5), font=(FONT, 9, "bold"))
    style.configure(
        "Progress.Horizontal.TProgressbar",
        troughcolor=COLORS["line"],
        background=COLORS["primary"],
        bordercolor=COLORS["line"],
        lightcolor=COLORS["primary"],
        darkcolor=COLORS["primary"],
        thickness=8,
    )


def _crear_paso(parent: tk.Widget, numero: str, titulo: str, descripcion: str, activo: bool) -> dict:
    color_bola = COLORS["primary"] if activo else COLORS["sidebar_inactive"]
    color_titulo = COLORS["sidebar_text"] if activo else COLORS["sidebar_muted"]
    fila = tk.Frame(parent, bg=COLORS["sidebar"])
    fila.pack(fill="x", padx=28, pady=(0, 21))
    lbl_num = tk.Label(fila, text=numero, bg=color_bola, fg="white", width=3, pady=5, font=(FONT, 9, "bold"))
    lbl_num.pack(side="left", anchor="n")
    texto = tk.Frame(fila, bg=COLORS["sidebar"])
    texto.pack(side="left", padx=11)
    lbl_titulo = tk.Label(texto, text=titulo, bg=COLORS["sidebar"], fg=color_titulo, font=(FONT, 10, "bold"))
    lbl_titulo.pack(anchor="w")
    lbl_desc = tk.Label(texto, text=descripcion, bg=COLORS["sidebar"], fg=COLORS["sidebar_muted"], wraplength=145, justify="left", font=(FONT, 8))
    lbl_desc.pack(anchor="w", pady=(3, 0))
    return {"num": lbl_num, "titulo": lbl_titulo, "desc": lbl_desc}


def _crear_opcion_tipo(
    parent: tk.Widget,
    valor: str,
    texto: str,
    nombre_imagen: str,
    comando,
) -> tk.Frame:
    opcion = tk.Frame(
        parent,
        bg=COLORS["surface"],
        highlightthickness=1,
        highlightbackground=COLORS["line_dark"],
        cursor="hand2",
        width=196,
        height=52,
    )
    opcion.pack(side="left", padx=(0, 8))
    opcion.pack_propagate(False)
    ruta_imagen = ruta_recurso("images", nombre_imagen)
    clave_imagen = str(ruta_imagen)
    imagen = _ICON_IMAGES.get(clave_imagen)
    if imagen is None:
        imagen = tk.PhotoImage(file=clave_imagen)
        escala = max(
            1,
            (max(imagen.width(), imagen.height()) + 29) // 30,
        )
        if escala > 1:
            imagen = imagen.subsample(escala, escala)
        _ICON_IMAGES[clave_imagen] = imagen
    icono = tk.Label(
        opcion,
        image=imagen,
        bg=COLORS["surface"],
        width=30,
        height=30,
    )
    icono.pack(side="left", padx=(10, 8), pady=10)
    etiqueta = tk.Label(
        opcion,
        text=texto,
        bg=COLORS["surface"],
        fg=COLORS["ink"],
        font=(FONT, 10, "bold"),
        padx=8,
        pady=10,
    )
    etiqueta.pack(side="left")
    for widget in (opcion, icono, etiqueta):
        widget.bind("<Button-1>", lambda _event: comando())
    return opcion


def _crear_boton_excel(
    parent: tk.Widget,
    nombre_imagen: str,
    texto: str,
    comando: Callable[[], None],
) -> tuple[tk.Frame, Callable[[bool], None]]:
    """Botón con ícono al estilo de las tarjetas de tipo de caso."""
    boton = tk.Frame(
        parent,
        bg=COLORS["surface"],
        highlightthickness=1,
        highlightbackground=COLORS["line_dark"],
        cursor="hand2",
    )
    marca = tk.Label(boton, image=_cargar_icono(nombre_imagen, 22), bg=COLORS["surface"])
    marca.pack(side="left", padx=(12, 8), pady=9)
    titulo = tk.Label(
        boton,
        text=texto,
        bg=COLORS["surface"],
        fg=COLORS["ink"],
        font=(FONT, 9, "bold"),
    )
    titulo.pack(side="left", padx=(0, 14))
    habilitado = [True]

    def pintar(fondo: str, borde: str, color_texto: str, cursor: str) -> None:
        boton.configure(bg=fondo, highlightbackground=borde, cursor=cursor)
        marca.configure(bg=fondo)
        titulo.configure(bg=fondo, fg=color_texto)

    def al_entrar(_event) -> None:
        if habilitado[0]:
            pintar(COLORS["primary_soft"], COLORS["primary"], COLORS["ink"], "hand2")

    def al_salir(_event) -> None:
        if habilitado[0]:
            pintar(COLORS["surface"], COLORS["line_dark"], COLORS["ink"], "hand2")

    def al_pulsar(_event) -> None:
        if habilitado[0]:
            comando()

    for parte in (boton, marca, titulo):
        parte.bind("<Enter>", al_entrar)
        parte.bind("<Leave>", al_salir)
        parte.bind("<Button-1>", al_pulsar)

    def habilitar(activo: bool) -> None:
        habilitado[0] = activo
        if activo:
            pintar(COLORS["surface"], COLORS["line_dark"], COLORS["ink"], "hand2")
        else:
            pintar(COLORS["surface_alt"], COLORS["line"], COLORS["muted"], "")

    return boton, habilitar


def _pintar_opciones(
    opciones: dict[str, tk.Frame],
    seleccionado: str,
    habilitado: bool = True,
) -> None:
    for valor, opcion in opciones.items():
        activo = valor == seleccionado
        if habilitado:
            fondo = COLORS["primary_soft"] if activo else COLORS["surface"]
            color_borde = COLORS["primary"] if activo else COLORS["line_dark"]
            color_texto = COLORS["ink"]
            cursor = "hand2"
        else:
            fondo = COLORS["surface_alt"]
            color_borde = COLORS["line"]
            color_texto = COLORS["muted"]
            cursor = ""
            for widget in (opcion, *opcion.winfo_children()):
                widget.unbind("<Button-1>")
        opcion.configure(
            bg=fondo,
            cursor=cursor,
            highlightbackground=color_borde,
            highlightthickness=2 if activo and habilitado else 1,
        )
        for widget in opcion.winfo_children():
            if isinstance(widget, tk.Label):
                widget.configure(background=fondo)
                if widget.cget("text"):
                    widget.configure(foreground=color_texto)
