# -*- mode: python ; coding: utf-8 -*-
"""Empaquetado en un único .exe sin consola.

Se incluyen las imágenes de la interfaz y selenium-manager, que descarga y
actualiza chromedriver automáticamente según la versión de Chrome instalada.
"""

import selenium
from pathlib import Path

RAIZ = Path(SPECPATH)
_SM = (
    Path(selenium.__file__).parent
    / "webdriver" / "common" / "windows" / "selenium-manager.exe"
)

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
    icon=[str(RAIZ / 'images' / 'icon.ico')],
    version=str(RAIZ / 'version_info.txt'),
)
