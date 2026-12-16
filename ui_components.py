"""Componentes internos y utilidades reutilizables de la interfaz Tkinter."""

from __future__ import annotations

import queue
import threading
from typing import Any, Callable, Iterator, Sequence


def limitar_longitud(propuesta: str, maximo: int) -> bool:
    return len(propuesta) <= maximo


def calcular_scroll_para_fila(
    y_fila: float,
    alto_fila: float,
    scroll_actual: float,
    alto_visible: float,
    alto_contenido: float,
    margen: float = 8.0,
) -> float | None:
    """Calcula la fracción `yview_moveto` para mostrar una fila completa.

    Devuelve `None` si la fila ya está completamente visible o si el contenido
    cabe entero en la ventana. Si está oculta, la centra en la vista.
    """
    if alto_visible <= 0 or alto_contenido <= alto_visible:
        return None
    inicio_visible = scroll_actual + margen
    fin_visible = scroll_actual + alto_visible - margen
    if y_fila >= inicio_visible and y_fila + alto_fila <= fin_visible:
        return None
    max_scroll = max(0.0, alto_contenido - alto_visible)
    objetivo = y_fila + alto_fila / 2 - alto_visible / 2
    objetivo = max(0.0, min(objetivo, max_scroll))
    return objetivo / alto_contenido


class CasoPadrePanel:
    """Agrupa el estado y los controles del caso padre."""

    def __init__(
        self,
        tipo: Any,
        caso: Any,
        campo_caso: Any,
        opciones: dict[str, Any],
        seleccionar_tipo: Callable[[str], None],
    ) -> None:
        self.tipo = tipo
        self.caso = caso
        self.campo_caso = campo_caso
        self.opciones = opciones
        self.seleccionar_tipo = seleccionar_tipo
        self.habilitado = True

    def bloquear(self, pintar_opciones: Callable[..., None]) -> None:
        self.habilitado = False
        self.campo_caso.configure(state="disabled")
        pintar_opciones(self.opciones, self.tipo.get(), habilitado=False)


class RegistrosPanel:
    """Mantiene filas, filtros y operaciones de estado de los registros."""

    _ESTADOS_FILTRO = {
        "Todos": None,
        "Procesando": "procesando",
        "Completados": "completado",
        "Fallidos": "fallido",
        "Cancelados": "cancelado",
        "Pendientes": "pendiente",
    }

    def __init__(self, filas: Sequence[Any], filtro_estado: Any, filtro_ci: Any):
        self.filas = filas
        self.filtro_estado = filtro_estado
        self.filtro_ci = filtro_ci

    def detalles(self) -> list[tuple[str, str]]:
        return [
            (fila["ci"].get().strip(), fila["asunto"].get().strip())
            for fila in self.filas
        ]

    def son_validos(self) -> bool:
        return bool(self.filas) and all(
            ci and asunto for ci, asunto in self.detalles()
        )

    def coincide_filtro(self, fila: Any) -> bool:
        estado = self.filtro_estado.get()
        if estado not in self._ESTADOS_FILTRO:
            return False
        estado_requerido = self._ESTADOS_FILTRO[estado]
        texto_ci = self.filtro_ci.get().strip().casefold()
        return (
            (estado_requerido is None or fila["status"] == estado_requerido)
            and (not texto_ci or texto_ci in fila["ci"].get().casefold())
        )

    def actualizar_estado(self, indice: int, estado: str) -> tuple[str, str]:
        if indice < 0 or indice >= len(self.filas):
            return "•", "#77736C"
        self.filas[indice]["status"] = estado
        return {
            "completado": ("✓", "#3C866A"),
            "fallido": ("✗", "#B84B43"),
            "procesando": ("●", "#B98539"),
            "cancelado": ("×", "#77736C"),
            "pendiente": ("•", "#77736C"),
        }.get(estado, ("•", "#77736C"))


class BarraAcciones:
    """Coordina el estado visual de las acciones principales."""

    def __init__(
        self,
        continuar: Any,
        cancelar: Any,
        agregar: Any,
        pausar: Any = None,
    ):
        self.continuar = continuar
        self.cancelar = cancelar
        self.agregar = agregar
        self.pausar = pausar

    def iniciar(self) -> None:
        self.continuar.state(["disabled"])
        self.cancelar.configure(state="normal")
        self.agregar.configure(state="disabled")
        if self.pausar is not None:
            self.pausar.configure(text="Pausar", state="normal")

    def finalizar(self) -> None:
        if self.pausar is not None:
            self.pausar.configure(text="Pausar", state="disabled")


class ControladorAutomatizacion:
    """Puente entre el hilo Selenium y el hilo principal de Tkinter."""

    def __init__(self) -> None:
        self.cancel_event = threading.Event()
        self.pausa_event = threading.Event()
        self.eventos: queue.Queue[tuple[Any, ...]] = queue.Queue()

    def solicitar_cancelacion(self) -> None:
        self.cancel_event.set()

    def solicitar_pausa(self) -> None:
        self.pausa_event.set()

    def reanudar(self) -> None:
        self.pausa_event.clear()

    def esta_pausado(self) -> bool:
        return self.pausa_event.is_set()

    def reiniciar(self) -> None:
        self.cancel_event.clear()
        self.pausa_event.clear()

    def notificar_fin(self, exito: bool, resumen: dict | None = None) -> None:
        self.eventos.put(("fin", exito, resumen))

    def notificar_estado(self, indice: int, exito: bool, estado: str) -> None:
        self.eventos.put(("estado", indice, exito, estado))

    def notificar_progreso(self, accion: str) -> None:
        self.eventos.put(("progreso", accion))

    def notificar_excel(
        self,
        casos: list[tuple[str, str]] | None,
        error: str | None,
        caso_padre: str = "",
    ) -> None:
        self.eventos.put(("excel", casos, error, caso_padre))

    def notificar_actualizacion(self, actualizacion: Any) -> None:
        self.eventos.put(("actualizacion", actualizacion))

    def notificar_actualizacion_progreso(self, descargado: int, total: int) -> None:
        self.eventos.put(("actualizacion_progreso", descargado, total))

    def notificar_actualizacion_lista(self, ruta: Any) -> None:
        self.eventos.put(("actualizacion_lista", ruta))

    def notificar_actualizacion_error(self, mensaje: str) -> None:
        self.eventos.put(("actualizacion_error", mensaje))

    def extraer_eventos(self) -> Iterator[tuple[Any, ...]]:
        while True:
            try:
                yield self.eventos.get_nowait()
            except queue.Empty:
                return
