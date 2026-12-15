"""Preferencias del usuario guardadas entre ejecuciones."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from recursos import ruta_datos

PREFERENCIAS_POR_DEFECTO: dict[str, Any] = {
    "tipo": "Requerimiento",
    "ultima_carpeta": "",
}


def cargar_preferencias() -> dict[str, Any]:
    """Devuelve las preferencias guardadas, completando valores por defecto."""
    datos = dict(PREFERENCIAS_POR_DEFECTO)
    try:
        contenido = json.loads(
            ruta_datos("preferencias.json").read_text(encoding="utf-8")
        )
    except (OSError, ValueError, TypeError):
        return datos
    if isinstance(contenido, dict):
        for clave, valor in contenido.items():
            if clave in datos and isinstance(valor, str):
                datos[clave] = valor
    if datos["tipo"] not in {"Requerimiento", "Incidente"}:
        datos["tipo"] = PREFERENCIAS_POR_DEFECTO["tipo"]
    return datos


def guardar_preferencias(preferencias: dict[str, Any]) -> bool:
    """Guarda las preferencias; si no se puede escribir, no interrumpe la app."""
    datos = dict(PREFERENCIAS_POR_DEFECTO)
    for clave in datos:
        valor = preferencias.get(clave)
        if isinstance(valor, str):
            datos[clave] = valor
    try:
        destino = ruta_datos("preferencias.json")
        destino.parent.mkdir(parents=True, exist_ok=True)
        temporal = destino.with_suffix(".tmp")
        temporal.write_text(
            json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        os.replace(temporal, destino)
        return True
    except OSError:
        return False


def actualizar_preferencias(**cambios: Any) -> dict[str, Any]:
    """Actualiza una o varias claves y devuelve las preferencias resultantes."""
    actuales = cargar_preferencias()
    actuales.update(cambios)
    guardar_preferencias(actuales)
    return actuales


def carpeta_inicial() -> str:
    """Devuelve la última carpeta usada si todavía existe."""
    carpeta = cargar_preferencias().get("ultima_carpeta", "")
    if carpeta and Path(carpeta).is_dir():
        return carpeta
    return ""
