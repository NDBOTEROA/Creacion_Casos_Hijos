"""Búsqueda y descarga de actualizaciones desde GitHub Releases."""

from __future__ import annotations

import json
import os
import re
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from recursos import VERSION

URL_ACTUALIZACIONES = (
    "https://api.github.com/repos/NDBOTEROA/Creacion_Casos_Hijos/releases/latest"
)


class ErrorActualizacion(Exception):
    """No se pudo consultar o descargar la actualización."""


@dataclass
class Actualizacion:
    version: str
    url_instalador: str
    url_release: str
    notas: str = ""


def parsear_version(texto: str) -> tuple[int, ...]:
    """Convierte 'v1.3.0' o '1.3.0' en una tupla comparable."""
    limpio = (texto or "").strip().lstrip("vV")
    partes = []
    for parte in limpio.split("."):
        coincidencia = re.match(r"\d+", parte)
        if not coincidencia:
            break
        partes.append(int(coincidencia.group(0)))
    return tuple(partes)


def hay_version_nueva(actual: str, ultima: str) -> bool:
    """Indica si `ultima` es más reciente que `actual`."""
    version_actual = parsear_version(actual)
    version_ultima = parsear_version(ultima)
    if not version_ultima:
        return False
    while len(version_actual) < len(version_ultima):
        version_actual += (0,)
    while len(version_ultima) < len(version_actual):
        version_ultima += (0,)
    return version_ultima > version_actual


def _url_actualizaciones() -> str:
    return os.getenv("AUTOCASE_UPDATE_URL", "").strip() or URL_ACTUALIZACIONES


def _token_github() -> str:
    return (
        os.getenv("AUTOCASE_GITHUB_TOKEN", "").strip()
        or os.getenv("GITHUB_TOKEN", "").strip()
    )


def _elegir_instalador(assets: list[dict], version: str) -> str:
    nombres = [str(asset.get("name", "")) for asset in assets]
    candidatos = []
    for asset in assets:
        nombre = str(asset.get("name", ""))
        url = str(asset.get("browser_download_url", ""))
        if not nombre or not url:
            continue
        if nombre.lower().endswith(".exe") and "setup" in nombre.lower():
            candidatos.append((nombre, url))
    if not candidatos:
        return ""
    for nombre, url in candidatos:
        if version in nombre:
            return url
    return candidatos[0][1]


def obtener_ultima_actualizacion(
    url: str | None = None,
    timeout: float = 10.0,
) -> Actualizacion | None:
    """Consulta el último release y devuelve la actualización si es más nueva.

    Lanza `ErrorActualizacion` si falla la consulta. Devuelve `None` si ya se
    tiene la última versión o si el release no publica un instalador de Windows.
    """
    destino = url or _url_actualizaciones()
    token = _token_github()
    cabeceras = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"AutoCase/{VERSION}",
    }
    if token:
        cabeceras["Authorization"] = f"Bearer {token}"
    solicitud = urllib.request.Request(destino, headers=cabeceras)
    try:
        with urllib.request.urlopen(solicitud, timeout=timeout) as respuesta:
            datos = json.loads(respuesta.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError, TimeoutError) as error:
        raise ErrorActualizacion(
            "No se pudo consultar si hay una versión nueva."
        ) from error
    if not isinstance(datos, dict):
        raise ErrorActualizacion("La respuesta de actualizaciones no es válida.")
    etiqueta = str(datos.get("tag_name", "")).strip()
    if not hay_version_nueva(VERSION, etiqueta):
        return None
    version = etiqueta.lstrip("vV")
    url_instalador = _elegir_instalador(datos.get("assets") or [], version)
    if not url_instalador:
        return None
    return Actualizacion(
        version=version,
        url_instalador=url_instalador,
        url_release=str(datos.get("html_url", "") or ""),
        notas=str(datos.get("body", "") or ""),
    )


def descargar_actualizacion(
    actualizacion: Actualizacion,
    progreso: Callable[[int, int], None] | None = None,
    destino: str | Path | None = None,
) -> Path:
    """Descarga el instalador a un archivo temporal y devuelve su ruta."""
    if destino is None:
        carpeta = Path(tempfile.mkdtemp(prefix="autocase_update_"))
        nombre = f"AutoCase-Setup-{actualizacion.version}.exe"
        destino = carpeta / nombre
    ruta = Path(destino)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    parcial = ruta.with_suffix(ruta.suffix + ".part")
    token = _token_github()
    cabeceras = {"User-Agent": f"AutoCase/{VERSION}"}
    if token:
        cabeceras["Authorization"] = f"Bearer {token}"
    solicitud = urllib.request.Request(actualizacion.url_instalador, headers=cabeceras)
    try:
        with urllib.request.urlopen(solicitud, timeout=60) as respuesta, open(
            parcial, "wb"
        ) as archivo:
            total = int(respuesta.headers.get("Content-Length", 0) or 0)
            descargado = 0
            while True:
                bloque = respuesta.read(1024 * 64)
                if not bloque:
                    break
                archivo.write(bloque)
                descargado += len(bloque)
                if progreso:
                    progreso(descargado, total)
        parcial.replace(ruta)
        return ruta
    except (urllib.error.URLError, OSError, TimeoutError) as error:
        try:
            parcial.unlink(missing_ok=True)
        except OSError:
            pass
        raise ErrorActualizacion(
            "No se pudo descargar la actualización."
        ) from error


def lanzar_instalador(ruta: str | Path) -> None:
    """Abre el instalador descargado; la aplicación debe cerrarse después."""
    import subprocess

    archivo = str(Path(ruta))
    if os.name == "nt":
        os.startfile(archivo)  # type: ignore[attr-defined]
    else:
        subprocess.Popen([archivo])
