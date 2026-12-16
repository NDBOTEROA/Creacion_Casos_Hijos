import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def _leer(nombre: str) -> str:
    return (RAIZ / nombre).read_text(encoding="utf-8")


class EmpaquetadoWindowsTests(unittest.TestCase):
    def test_windows_usa_modo_carpeta_onedir(self):
        spec = _leer("main_windows.spec")
        self.assertIn("exclude_binaries=True", spec)
        self.assertIn("COLLECT(", spec)
        self.assertIn("name='AutoCase'", spec)

        script = _leer("build_installer.ps1")
        self.assertIn("main_windows.spec", script)
        self.assertIn("Compress-Archive", script)
        self.assertIn("dist\\AutoCase\\AutoCase.exe", script)
        self.assertIn("OpenSSL", script)
        self.assertIn("3.5.10", script)
        self.assertIn("generar_sbom.py", script)
        self.assertIn("SHA256SUMS", script)
        self.assertNotIn("--onefile", script)

        # El spec de Linux sigue siendo de archivo único y no se modificó.
        self.assertNotIn("COLLECT(", _leer("main.spec"))

    def test_instalador_copia_la_carpeta_onedir(self):
        nsi = _leer("installer/AutoCase.nsi")
        self.assertIn('!define APP_SOURCE "..\\dist\\AutoCase"', nsi)
        self.assertIn('RMDir /r "$INSTDIR\\_internal"', nsi)
        self.assertIn('File /r "${APP_SOURCE}\\*.*"', nsi)
        self.assertNotIn('File "${APP_SOURCE}"', nsi)

    def test_versiones_coinciden(self):
        version = re.search(
            r'^VERSION = "([^"]+)"', _leer("recursos.py"), re.MULTILINE
        ).group(1)
        self.assertEqual(version, "1.4.2")
        numero = tuple(int(p) for p in version.split(".")) + (0,)
        info = _leer("version_info.txt")
        self.assertIn(
            f"filevers=({numero[0]}, {numero[1]}, {numero[2]}, {numero[3]})",
            info,
        )
        self.assertIn(f'StringStruct("FileVersion", "{version}")', info)
        self.assertIn(f'StringStruct("ProductVersion", "{version}")', info)
        self.assertIn(f'version = "{version}"', _leer("pyproject.toml"))
        self.assertIn(
            f'!define APP_VERSION "{version}"', _leer("installer/AutoCase.nsi")
        )
        readme = _leer("README.md")
        self.assertIn(f"AutoCase-Setup-{version}.exe", readme)
        self.assertIn(f"AutoCase-{version}-portable.zip", readme)


if __name__ == "__main__":
    unittest.main()
