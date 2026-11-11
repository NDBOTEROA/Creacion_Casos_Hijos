"""Creación de logs y resúmenes separados para cada ejecución."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from recursos import ruta_datos


@dataclass
class RegistroEjecucion:
    logger: logging.Logger
    ruta_log: Path
    ruta_resumen: Path
    _handler: logging.FileHandler

    def guardar_resumen(
        self,
        resumen: dict[str, Any],
        caso_padre: str,
        tipo: str,
    ) -> None:
        """Guarda solo metadatos de ejecución, sin credenciales ni filas."""
        datos = {
            "total": resumen.get("total", 0),
            "completados": resumen.get("completados", 0),
            "fallidos": resumen.get("fallidos", 0),
            "cancelados": resumen.get("cancelados", 0),
            "pendientes": resumen.get("pendientes", 0),
            "cancelada_por_usuario": resumen.get("cancelada_por_usuario", False),
            "caso_padre": caso_padre,
            "tipo": tipo,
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
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    return RegistroEjecucion(
        logger=logger,
        ruta_log=Path(f"{prefijo}.log"),
        ruta_resumen=Path(f"{prefijo}.json"),
        _handler=handler,
    )