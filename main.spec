# -*- mode: python ; coding: utf-8 -*-
"""Empaquetado en un único ejecutable sin consola (Windows, Linux y macOS).

Se incluyen las imágenes de la interfaz y selenium-manager de la plataforma
actual, que descarga y actualiza el controlador del navegador automáticamente.
"""

import platform
import sys
from pathlib import Path

import selenium

RAIZ = Path(SPECPATH)

if sys.platform.startswith("win"):
    _CANDIDATOS_SM = [("windows", "selenium-manager.exe")]
elif sys.platform == "darwin":
    _CANDIDATOS_SM = [("macos", "selenium-manager"), ("mac", "selenium-manager")]
else:
    _MAQUINA = platform.machine().lower()
    _MODERNA = "linux-arm64" if _MAQUINA in ("aarch64", "arm64") else "linux-x86_64"
    _CANDIDATOS_SM = [
        (_MODERNA, "selenium-manager"),
        ("linux", "selenium-manager"),
    ]

_BASE_SM = Path(selenium.__file__).parent / "webdriver" / "common"
CARPETA_SM, NOMBRE_SM = next(
    (c for c in _CANDIDATOS_SM if (_BASE_SM / c[0] / c[1]).exists()),
    _CANDIDATOS_SM[0],
)
_SM = _BASE_SM / CARPETA_SM / NOMBRE_SM
_ES_WINDOWS = sys.platform.startswith("win")

a = Analysis(
    ['main.py'],
    pathex=[str(RAIZ)],
    binaries=[
        (str(_SM), f'selenium/webdriver/common/{CARPETA_SM}'),
    ],
    datas=[
        (str(RAIZ / 'images'), 'images'),
    ],
    hiddenimports=[
        'credenciales',
        'linux_credentials',
        'windows_credentials',
        'selenium.webdriver.chrome.webdriver',
        'selenium.webdriver.chrome.service',
        'selenium.webdriver.chrome.options',
        'selenium.webdriver.chrome.remote_connection',
        'selenium.webdriver.support.wait',
        'selenium.webdriver.support.expected_conditions',
        'selenium.common.exceptions',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='AutoCase',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[str(RAIZ / 'images' / 'icon.ico')] if _ES_WINDOWS else None,
    version=str(RAIZ / 'version_info.txt') if _ES_WINDOWS else None,
)
