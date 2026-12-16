"""Genera un inventario SBOM en formato CycloneDX de AutoCase.

Incluye los paquetes de Python instalados en el entorno de compilación y los
componentes nativos que acompanan al ejecutable (Python, OpenSSL, Tcl/Tk y
Selenium Manager). Se usa desde `build_installer.ps1`, pero también se puede
ejecutar a mano:

    python generar_sbom.py --salida dist/AutoCase-SBOM.cdx.json
"""

from __future__ import annotations

import argparse
import json
import platform
import re
import ssl
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from typing import Any

from recursos import VERSION

RAIZ = Path(__file__).resolve().parent

# Herramientas que solo se usan para compilar y que no se distribuyen dentro
# del programa congelado. Se listan igualmente, pero con alcance "optional".
HERRAMIENTAS_COMPILACION = {
    "altgraph",
    "packaging",
    "pefile",
    "pip",
    "pyinstaller",
    "pyinstaller-hooks-contrib",
    "pywin32-ctypes",
    "setuptools",
}


def _purl(nombre: str, version: str) -> str:
    normalizado = re.sub(r"[-_.]+", "-", nombre).lower()
    return f"pkg:pypi/{normalizado}@{version}"


def _componente(
    tipo: str,
    nombre: str,
    version: str,
    bom_ref: str,
    purl: str | None = None,
    alcance: str = "required",
    propiedades: dict[str, str] | None = None,
) -> dict[str, Any]:
    datos: dict[str, Any] = {
        "type": tipo,
        "bom-ref": bom_ref,
        "name": nombre,
        "version": version,
        "scope": alcance,
    }
    if purl:
        datos["purl"] = purl
    if propiedades:
        datos["properties"] = [
            {"name": clave, "value": valor}
            for clave, valor in propiedades.items()
        ]
    return datos


def _version_manager() -> str | None:
    try:
        from selenium.webdriver.common.selenium_manager import SeleniumManager

        salida = subprocess.run(
            [str(SeleniumManager._get_binary()), "--version"],
            capture_output=True,
            text=True,
            timeout=20,
        ).stdout.strip()
        coincidencia = re.search(r"([0-9]+(?:\.[0-9]+)+)", salida)
        return coincidencia.group(1) if coincidencia else None
    except Exception:
        return None


def construir_sbom() -> dict[str, Any]:
    componentes: list[dict[str, Any]] = []
    referencias: list[str] = []

    def agregar(componente: dict[str, Any]) -> None:
        componentes.append(componente)
        referencias.append(componente["bom-ref"])

    agregar(
        _componente(
            "library",
            "OpenSSL",
            (re.search(r"OpenSSL\s+([0-9.]+)", ssl.OPENSSL_VERSION) or [None, "desconocida"])[1],
            "openssl",
            f"pkg:generic/openssl@{ssl.OPENSSL_VERSION.split()[1] if ' ' in ssl.OPENSSL_VERSION else 'desconocida'}",
            propiedades={"detalle": ssl.OPENSSL_VERSION},
        )
    )
    agregar(
        _componente(
            "framework",
            "Python",
            platform.python_version(),
            "python",
            f"pkg:generic/python@{platform.python_version()}",
            propiedades={"implementacion": platform.python_implementation()},
        )
    )
    try:
        import tkinter

        tcl_version = str(tkinter.TclVersion)
        tk_version = str(tkinter.TkVersion)
    except Exception:
        tcl_version = tk_version = None
    if tcl_version:
        agregar(
            _componente(
                "library", "Tcl", tcl_version, "tcl", f"pkg:generic/tcl@{tcl_version}"
            )
        )
        agregar(
            _componente(
                "library", "Tk", tk_version, "tk", f"pkg:generic/tk@{tk_version}"
            )
        )

    manager_version = _version_manager()
    if manager_version:
        agregar(
            _componente(
                "application",
                "Selenium Manager",
                manager_version,
                "selenium-manager",
                f"pkg:generic/selenium-manager@{manager_version}",
            )
        )

    vistos: set[str] = set()
    for distribucion in metadata.distributions():
        nombre = distribucion.metadata.get("Name") or ""
        version = distribucion.version or ""
        if not nombre or not version:
            continue
        clave = nombre.lower()
        if clave in vistos:
            continue
        vistos.add(clave)
        es_compilacion = clave in HERRAMIENTAS_COMPILACION
        agregar(
            _componente(
                "library",
                nombre,
                version,
                f"pypi:{clave}",
                _purl(nombre, version),
                alcance="optional" if es_compilacion else "required",
            )
        )

    componentes.sort(key=lambda item: (item["name"].casefold(), item["version"]))
    referencias.sort()
    ahora = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": f"urn:uuid:{uuid.uuid4()}",
        "version": 1,
        "metadata": {
            "timestamp": ahora,
            "tools": [
                {
                    "vendor": "AutoCase",
                    "name": "generar_sbom.py",
                    "version": VERSION,
                }
            ],
            "component": {
                "type": "application",
                "bom-ref": f"autocase@{VERSION}",
                "name": "AutoCase",
                "version": VERSION,
                "purl": f"pkg:generic/autocase@{VERSION}",
            },
        },
        "components": componentes,
        "dependencies": [
            {
                "ref": f"autocase@{VERSION}",
                "dependsOn": referencias,
            }
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Genera el SBOM de AutoCase.")
    parser.add_argument(
        "--salida",
        default=str(RAIZ / "dist" / f"AutoCase-{VERSION}-SBOM.cdx.json"),
        help="Ruta del archivo CycloneDX JSON de salida.",
    )
    argumentos = parser.parse_args(argv)
    destino = Path(argumentos.salida)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(
        json.dumps(construir_sbom(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"SBOM generado: {destino}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
