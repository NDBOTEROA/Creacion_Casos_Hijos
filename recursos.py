"""Rutas de recursos y de datos, válidas en desarrollo y dentro del ejecutable.

PyInstaller descomprime los archivos empaquetados en una carpeta temporal
(`sys._MEIPASS`) y deja el ejecutable en otra ruta distinta. Por eso se separan
dos conceptos:

- Recursos de solo lectura (imágenes, selenium-manager): viajan dentro del
  ejecutable.
- Datos que la aplicación escribe (logs, capturas, resúmenes): deben quedar en
  una carpeta estable junto al ejecutable o, si esa carpeta no permite
  escritura, en la carpeta de datos del usuario:
  `%LOCALAPPDATA%\\AutoCase` en Windows y `~/.local/share/AutoCase` (o
  `$XDG_DATA_HOME/AutoCase`) en Linux.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

NOMBRE_APP = "AutoCase"
VERSION = "1.4.1"
AUTOR = "Nilson Daniel Botero Alzate"
DESCRIPCION_APP = (
    "AutoCase automatiza la creación de casos hijos en Aranda a partir de un "
    "caso padre y una lista de registros ingresada manualmente o desde Excel. "
    "Incluye validación de datos, control de progreso y reintentos de filas "
    "fallidas o pendientes."
)

_directorio_datos: Path | None = None


def esta_empaquetado() -> bool:
    """Indica si el código corre dentro del ejecutable generado."""
    return bool(getattr(sys, "frozen", False))


def ruta_recurso(*partes: str) -> Path:
    """Devuelve la ruta de un archivo de solo lectura que acompaña al programa."""
    base = getattr(sys, "_MEIPASS", None)
    raiz = Path(base) if base else Path(__file__).resolve().parent
    return raiz.joinpath(*partes)


def _carpeta_base_datos() -> Path:
    if esta_empaquetado():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def directorio_datos() -> Path:
    """Carpeta escribible para logs, capturas y resúmenes de ejecución."""
    global _directorio_datos
    if _directorio_datos is not None:
        return _directorio_datos

    candidatos = [_carpeta_base_datos()]
    local = os.getenv("LOCALAPPDATA")
    if local:
        candidatos.append(Path(local) / NOMBRE_APP)
    if os.name != "nt":
        xdg = os.getenv("XDG_DATA_HOME", "").strip()
        base_xdg = Path(xdg).expanduser() if xdg else Path.home() / ".local" / "share"
        candidatos.append(base_xdg / NOMBRE_APP)
    candidatos.append(Path.home() / NOMBRE_APP)

    for candidato in candidatos:
        try:
            candidato.mkdir(parents=True, exist_ok=True)
            prueba = candidato / ".escritura"
            prueba.write_text("", encoding="utf-8")
            prueba.unlink(missing_ok=True)
        except OSError:
            continue
        _directorio_datos = candidato
        return candidato

    # Último recurso: el directorio actual, aunque no se haya podido comprobar.
    _directorio_datos = Path.cwd()
    return _directorio_datos


def ruta_datos(*partes: str) -> Path:
    """Devuelve una ruta dentro de la carpeta escribible de la aplicación."""
    return directorio_datos().joinpath(*partes)


def configurar_salida_consola() -> None:
    """Evita perder `print` y trazas cuando el .exe corre sin consola.

    En modo ventana `sys.stdout` y `sys.stderr` son `None`; se redirigen a un
    archivo por lanzamiento para poder diagnosticar sin mostrar una consola.
    """
    if sys.stdout is not None and sys.stderr is not None:
        return
    try:
        destino = ruta_datos("logs")
        destino.mkdir(parents=True, exist_ok=True)
        salida = open(destino / "consola.log", "w", encoding="utf-8", buffering=1)
    except OSError:
        return
    if sys.stdout is None:
        sys.stdout = salida
    if sys.stderr is None:
        sys.stderr = salida
