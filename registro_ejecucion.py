"""Creación de logs y resúmenes separados para cada ejecución."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from recursos import VERSION, ruta_datos


@dataclass
class RegistroEjecucion:
    logger: logging.Logger
    ruta_log: Path
    ruta_resumen: Path
    _handler: logging.FileHandler
    fecha_inicio: str = ""

    def guardar_resumen(
        self,
        resumen: dict[str, Any],
        caso_padre: str,
        tipo: str,
    ) -> None:
        """Guarda solo metadatos de ejecución, sin credenciales ni filas."""
        total = int(resumen.get("total", 0) or 0)
        completados = int(resumen.get("completados", 0) or 0)
        fallidos = int(resumen.get("fallidos", 0) or 0)
        cancelados = int(resumen.get("cancelados", 0) or 0)
        pendientes = int(resumen.get("pendientes", 0) or 0)
        cancelada = bool(resumen.get("cancelada_por_usuario", False))
        error = resumen.get("error")
        error_texto: str | None = None
        if error:
            error_texto = str(error).strip()
            if len(error_texto) > 500:
                error_texto = error_texto[:497] + "..."
        if cancelada:
            estado_final = "cancelado"
        elif total > 0 and completados == total and not (fallidos or cancelados or pendientes) and not error:
            estado_final = "exitoso"
        elif error:
            estado_final = "error"
        else:
            estado_final = "con_novedades"
        datos = {
            "version": VERSION,
            "total": total,
            "completados": completados,
            "fallidos": fallidos,
            "cancelados": cancelados,
            "pendientes": pendientes,
            "cancelada_por_usuario": cancelada,
            "resultado": estado_final,
            "error": error_texto,
            "duracion_segundos": resumen.get("duracion_segundos"),
            "caso_padre": caso_padre,
            "tipo": tipo,
            "fecha_inicio": self.fecha_inicio,
            "fecha_fin": datetime.now().astimezone().isoformat(timespec="seconds"),
        }
        self.ruta_resumen.write_text(
            json.dumps(datos, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def cerrar(self) -> None:
        self.logger.removeHandler(self._handler)
        self._handler.close()


def iniciar_registro_ejecucion() -> RegistroEjecucion:
    """Crea un logger y un archivo JSON únicos para el lote actual."""
    directorio = ruta_datos("logs", "ejecuciones")
    directorio.mkdir(parents=True, exist_ok=True)
    marca_tiempo = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    prefijo = directorio / f"ejecucion_{marca_tiempo}"
    logger = logging.getLogger(f"automatizacion.ejecucion.{marca_tiempo}")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    handler = logging.FileHandler(f"{prefijo}.log", encoding="utf-8")
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)s %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )
    logger.addHandler(handler)
    return RegistroEjecucion(
        logger=logger,
        ruta_log=Path(f"{prefijo}.log"),
        ruta_resumen=Path(f"{prefijo}.json"),
        _handler=handler,
        fecha_inicio=datetime.now().astimezone().isoformat(timespec="seconds"),
    )