"""Validación centralizada de los lotes de casos hijos."""

from __future__ import annotations

import re
from collections.abc import Sequence

from excel_io import MAX_ASUNTO, MAX_CI

TIPOS_CASO = ("Requerimiento", "Incidente")


def normalizar_identificador_caso(valor: str) -> str | None:
    """Normaliza y valida el identificador de caso padre."""
    identificador = re.sub(r"\s+", "", str(valor)).upper()
    if re.fullmatch(r"\d+", identificador):
        return identificador
    if re.fullmatch(r"(?:RF|IM)-\d+-\d+-\d+", identificador):
        return identificador
    return None


def validar_lote(
    tipo: str,
    caso_padre: str,
    detalles: Sequence[tuple[str, str]],
) -> list[str]:
    """Devuelve todos los problemas que impedirían iniciar un lote."""
    errores: list[str] = []
    if tipo not in TIPOS_CASO:
        errores.append("El tipo debe ser Requerimiento o Incidente.")
    if normalizar_identificador_caso(caso_padre) is None:
        errores.append("El identificador del caso padre no es válido.")
    if not detalles:
        errores.append("Agrega al menos un registro al lote.")

    for indice, detalle in enumerate(detalles, start=1):
        if len(detalle) != 2:
            errores.append(f"La fila {indice} debe tener CI y asunto.")
            continue
        ci, asunto = (str(valor).strip() for valor in detalle)
        if not ci:
            errores.append(f"La fila {indice} no tiene CI.")
        elif len(ci) > MAX_CI:
            errores.append(f"El CI de la fila {indice} excede {MAX_CI} caracteres.")
        if not asunto:
            errores.append(f"La fila {indice} no tiene asunto.")
        elif len(asunto) > MAX_ASUNTO:
            errores.append(
                f"El asunto de la fila {indice} excede {MAX_ASUNTO} caracteres."
            )
    return errores


def _clave_duplicado(ci: str, asunto: str) -> tuple[str, str]:
    """Normaliza espacios y mayúsculas para comparar registros del lote."""
    return (
        " ".join(str(ci).split()).casefold(),
        " ".join(str(asunto).split()).casefold(),
    )


def buscar_duplicados(detalles: Sequence[tuple[str, str]]) -> list[tuple[int, int]]:
    """Encuentra filas con el mismo CI y asunto (sin distinguir mayúsculas)."""
    primeras: dict[tuple[str, str], int] = {}
    duplicados: list[tuple[int, int]] = []
    for indice, (ci, asunto) in enumerate(detalles, start=1):
        clave = _clave_duplicado(ci, asunto)
        if clave in primeras:
            duplicados.append((primeras[clave], indice))
        else:
            primeras[clave] = indice
    return duplicados


def describir_duplicados(detalles: Sequence[tuple[str, str]]) -> str:
    """Describe los registros repetidos usando los números de fila del lote."""
    duplicados = buscar_duplicados(detalles)
    if not duplicados:
        return ""
    lineas = [f"Se encontraron {len(duplicados)} registros duplicados:"]
    for primera, repetida in duplicados:
        ci, asunto = detalles[primera - 1]
        lineas.append(
            f"Fila {primera} y fila {repetida}: CI {ci.strip()}, asunto «{asunto.strip()}»"
        )
    return "\n".join(lineas)