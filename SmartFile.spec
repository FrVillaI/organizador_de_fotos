# -*- mode: python ; coding: utf-8 -*-
# Configuración de empaquetado de SmartFile con PyInstaller.
# Genera un único ejecutable (onefile) sin consola para Windows.
#   Construir con:  python -m PyInstaller SmartFile.spec --noconfirm --clean

block_cipher = None

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    # Recursos empaquetados (accesibles en runtime vía sys._MEIPASS).
    datas=[('icono.ico', '.'), ('logo.png', '.')],
    # PyMuPDF (fitz) y python-docx (docx) se importan de forma diferida,
    # por eso se declaran explícitamente como imports ocultos.
    hiddenimports=['fitz', 'docx'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # Módulos Qt que la app no usa: excluirlos reduce el tamaño del .exe.
    excludes=[
        'tkinter',
        'PySide6.QtWebEngineCore',
        'PySide6.QtWebEngineWidgets',
        'PySide6.QtQuick',
        'PySide6.QtQuick3D',
        'PySide6.QtQml',
        'PySide6.Qt3DCore',
        'PySide6.QtMultimedia',
        'PySide6.QtMultimediaWidgets',
        'PySide6.QtCharts',
        'PySide6.QtDataVisualization',
        'PySide6.QtBluetooth',
        'PySide6.QtPositioning',
        'PySide6.QtSensors',
    ],
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='SmartFile',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,          # aplicación GUI: sin ventana de consola
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='icono.ico',       # ícono del ejecutable
)
