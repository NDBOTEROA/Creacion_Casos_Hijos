"""Persistencia del lote en curso para reanudarlo tras un cierre o un fallo.

El archivo guarda únicamente los datos del formulario (tipo, caso padre, CI,
asunto y estado de cada fila). Nunca incluye credenciales ni el contenido de
los logs. Se actualiza después de cada cambio de estado, de modo que si la
aplicación se cierra de forma inesperada todavía sea posible retomar el lote.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from recursos import ruta_datos

NOMBRE_ARCHIVO = "lote_pendiente.json"
TIPOS_VALIDOS = {"Requerimiento", "Incidente"}
ESTADOS_VALIDOS = {"pendiente", "completado", "fallido"}


def ruta_lote_pendiente() -> Path:
    """Devuelve la ruta estable del archivo de lote pendiente."""
    return ruta_datos(NOMBRE_ARCHIVO)


def _normalizar_estado(estado: Any) -> str:
    """Convierte estados transitorios en algo reanudable.

    `procesando` y `cancelado` describen una fila que no llegó a completarse,
    así que al reabrir la aplicación deben volver a quedar pendientes.
    """
    valor = str(estado or "").strip().lower()
    if valor == "completado":
        return "completado"
    if valor == "fallido":
        return "fallido"
    return "pendiente"


def construir_lote(
    tipo: str,
    caso_padre: str,
    filas: Iterable[Any],
) -> dict[str, Any]:
    """Construye la estructura JSON del lote a partir de las filas de la UI."""
    registros: list[dict[str, str]] = []
    for fila in filas:
        if isinstance(fila, dict):
            ci = fila.get("ci", "")
            asunto = fila.get("asunto", "")
            estado = fila.get("estado", fila.get("status", "pendiente"))
        else:
            valores = list(fila) if not isinstance(fila, str) else [fila]
            ci = valores[0] if valores else ""
            asunto = valores[1] if len(valores) > 1 else ""
            estado = valores[2] if len(valores) > 2 else "pendiente"
        ci_limpio = str(ci or "").strip()
        asunto_limpio = str(asunto or "").strip()
        if not ci_limpio and not asunto_limpio:
            continue
        registros.append(
            {
                "ci": ci_limpio,
                "asunto": asunto_limpio,
                "estado": _normalizar_estado(estado),
            }
        )
    return {
        "version": 1,
        "tipo": str(tipo or "").strip(),
        "caso_padre": str(caso_padre or "").strip(),
        "fecha": datetime.now().astimezone().isoformat(timespec="seconds"),
        "filas": registros,
    }


def guardar_lote(
    lote: dict[str, Any],
    ruta: str | Path | None = None,
) -> bool:
    """Escribe el lote de forma atómica; si no se puede, devuelve False."""
    destino = Path(ruta) if ruta is not None else ruta_lote_pendiente()
    temporal = destino.with_name(destino.name + ".tmp")
    try:
        destino.parent.mkdir(parents=True, exist_ok=True)
        temporal.write_text(
            json.dumps(lote, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        os.replace(temporal, destino)
        return True
    except (OSError, TypeError, ValueError):
        try:
            temporal.unlink(missing_ok=True)
        except OSError:
            pass
        return False


def cargar_lote(ruta: str | Path | None = None) -> dict[str, Any] | None:
    """Lee y valida el lote pendiente; devuelve None si no existe o está dañado."""
    origen = Path(ruta) if ruta is not None else ruta_lote_pendiente()
    try:
        contenido = json.loads(origen.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(contenido, dict):
        return None

    tipo = str(contenido.get("tipo", "")).strip()
    caso_padre = str(contenido.get("caso_padre", "")).strip()
    filas = contenido.get("filas")
    if tipo not in TIPOS_VALIDOS or not caso_padre or not isinstance(filas, list):
        return None

    lote = construir_lote(tipo, caso_padre, filas)
    if not lote["filas"]:
        return None
    fecha = contenido.get("fecha")
    if isinstance(fecha, str) and fecha.strip():
        lote["fecha"] = fecha.strip()
    return lote


def descartar_lote(ruta: str | Path | None = None) -> None:
    """Elimina el archivo de lote pendiente si existe."""
    destino = Path(ruta) if ruta is not None else ruta_lote_pendiente()
    try:
        destino.unlink(missing_ok=True)
    except OSError:
        pass


def hay_trabajo_pendiente(lote: dict[str, Any] | None) -> bool:
    """Indica si al lote le queda alguna fila por completar."""
    if not lote:
        return False
    filas = lote.get("filas") or []
    return any(
        str(fila.get("estado", "pendiente")) != "completado" for fila in filas
    )


def indices_reanudables(lote: dict[str, Any] | None) -> list[int]:
    """Índices de las filas que deben volver a procesarse."""
    if not lote:
        return []
    return [
        indice
        for indice, fila in enumerate(lote.get("filas") or [])
        if str(fila.get("estado", "pendiente")) != "completado"
    ]


def resumen_lote(lote: dict[str, Any] | None) -> dict[str, int]:
    """Cuenta los estados del lote para mostrarlos en la interfaz."""
    filas = (lote or {}).get("filas") or []
    estados = [str(fila.get("estado", "pendiente")) for fila in filas]
    return {
        "total": len(estados),
        "completados": estados.count("completado"),
        "fallidos": estados.count("fallido"),
        "pendientes": estados.count("pendiente"),
    }


def describir_lote(lote: dict[str, Any] | None) -> str:
    """Texto breve y legible para ofrecer la reanudación."""
    if not lote:
        return ""
    conteo = resumen_lote(lote)
    fecha = _fecha_legible(lote.get("fecha"))
    lineas = [
        f"Tipo: {lote.get('tipo', '')}",
        f"Caso padre: #{lote.get('caso_padre', '')}",
        (
            f"Registros: {conteo['total']} · Completados: "
            f"{conteo['completados']} · Pendientes: "
            f"{conteo['pendientes'] + conteo['fallidos']}"
        ),
    ]
    if fecha:
        lineas.append(f"Guardado: {fecha}")
    return "\n".join(lineas)


def _fecha_legible(valor: Any) -> str:
    texto = str(valor or "").strip()
    if not texto:
        return ""
    try:
        momento = datetime.fromisoformat(texto)
    except ValueError:
        return texto
    return momento.strftime("%d/%m/%Y %H:%M")
