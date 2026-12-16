import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import main
from generar_sbom import construir_sbom
from recursos import VERSION

RAIZ = Path(__file__).resolve().parents[1]


def _leer(nombre: str) -> str:
    return (RAIZ / nombre).read_text(encoding="utf-8")


class DependenciasFijadasTests(unittest.TestCase):
    def test_requirements_fija_versiones_actualizadas(self):
        lineas = [
            linea.strip()
            for linea in _leer("requirements.txt").splitlines()
            if linea.strip() and not linea.strip().startswith("#")
        ]
        self.assertEqual(
            lineas,
            [
                "openpyxl==3.1.5",
                "Pillow==13.0.0",
                "selenium==4.55.0",
            ],
        )
        proyecto = _leer("pyproject.toml")
        self.assertIn('"Pillow>=13.0,<14"', proyecto)
        self.assertIn('"selenium>=4.55,<5"', proyecto)

    def test_no_descarga_navegador_automaticamente(self):
        creador = main.webdriver.Chrome
        with tempfile.TemporaryDirectory() as carpeta:
            perfil = Path(carpeta) / "perfil"
            with (
                patch.object(main.webdriver, "Chrome", return_value=Mock()) as chrome,
                patch.object(main, "ubicar_driver_en_zona"),
                patch.object(main.tempfile, "mkdtemp", return_value=str(perfil)),
                patch.dict(os.environ, {}, clear=False),
            ):
                os.environ.pop("SE_AVOID_BROWSER_DOWNLOAD", None)
                os.environ.pop("SE_AVOID_STATS", None)
                main.crear_driver()
                self.assertEqual(
                    os.environ.get("SE_AVOID_BROWSER_DOWNLOAD"), "true"
                )
                self.assertEqual(os.environ.get("SE_AVOID_STATS"), "true")
                chrome.assert_called_once()
        self.assertIs(main.webdriver.Chrome, creador)


class SbomTests(unittest.TestCase):
    def test_genera_cyclonedx_con_componentes_clave(self):
        sbom = construir_sbom()
        self.assertEqual(sbom["bomFormat"], "CycloneDX")
        self.assertEqual(sbom["specVersion"], "1.5")
        self.assertEqual(sbom["metadata"]["component"]["version"], VERSION)
        nombres = {c["name"].casefold() for c in sbom["components"]}
        self.assertIn("python", nombres)
        self.assertIn("openssl", nombres)
        self.assertIn("pillow", nombres)
        self.assertIn("selenium", nombres)
        self.assertIn("openpyxl", nombres)
        self.assertTrue(
            any("openssl" in c.get("purl", "") for c in sbom["components"])
        )

    def test_cli_escribe_json_valido(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "sbom.json"
            codigo = __import__("generar_sbom").main(["--salida", str(ruta)])
            self.assertEqual(codigo, 0)
            datos = json.loads(ruta.read_text(encoding="utf-8"))
            self.assertEqual(datos["bomFormat"], "CycloneDX")


class BuildScriptSeguridadTests(unittest.TestCase):
    def test_script_verifica_openssl_y_publica_hash(self):
        script = _leer("build_installer.ps1")
        self.assertRegex(script, r'sslVersion -lt \[version\]"3\.5\.10"')
        self.assertIn("libssl-3.dll", script)
        self.assertIn("Get-FileHash", script)
        self.assertIn("SHA256SUMS-$version.txt", script)
        self.assertIn("generar_sbom.py", script)
        self.assertIn("AUTOCASE_PYTHON", script)


if __name__ == "__main__":
    unittest.main()
