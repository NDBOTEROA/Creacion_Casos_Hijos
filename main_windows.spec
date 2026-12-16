# -*- mode: python ; coding: utf-8 -*-
"""Empaquetado en carpeta (onedir) para Windows.

A diferencia del ejecutable de archivo único, esta variante deja Python y las
dependencias en la carpeta `_internal` junto a `AutoCase.exe`. Así el programa
no tiene que descomprimir cientos de archivos en %TEMP% en cada inicio, evita
fallos de carga de `python314.dll` causados por antivirus/EDR y arranca mucho
más rápido.
"""

from pathlib import Path

import selenium

RAIZ = Path(SPECPATH)
_BASE_SM = Path(selenium.__file__).parent / "webdriver" / "common"
_SM = _BASE_SM / "windows" / "selenium-manager.exe"

a = Analysis(
    ['main.py'],
    pathex=[str(RAIZ)],
    binaries=[
        (str(_SM), 'selenium/webdriver/common/windows'),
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
    [],
    exclude_binaries=True,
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
    icon=[str(RAIZ / 'images' / 'icon.ico')],
    version=str(RAIZ / 'version_info.txt'),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='AutoCase',
)
