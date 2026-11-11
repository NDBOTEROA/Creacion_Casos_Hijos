# -*- mode: python ; coding: utf-8 -*-
"""Empaquetado en un único .exe sin consola.

Se incluyen las imágenes de la interfaz y el chromedriver, que en tiempo de
ejecución se resuelven con `recursos.ruta_recurso`.
"""

from pathlib import Path

RAIZ = Path(SPECPATH)

a = Analysis(
    ['main.py'],
    pathex=[str(RAIZ)],
    binaries=[],
    datas=[
        (str(RAIZ / 'images'), 'images'),
        (str(RAIZ / 'chromedriver.exe'), '.'),
    ],
    hiddenimports=[],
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
    name='CreacionCasosHijos',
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
