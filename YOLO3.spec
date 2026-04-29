# YOLO3.spec
# Spustenie: pyinstaller YOLO3.spec

import sys
from pathlib import Path

ROOT = Path(SPECPATH)

a = Analysis(
    [str(ROOT / 'main.py')],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[
        # Ikonky a assets
        (str(ROOT / 'assets'), 'assets'),
        # YOLO model
        (str(ROOT / 'models'), 'models'),
        # ultralytics konfigurácia (potrebná za behu)
        (str(ROOT / '.venv' / 'Lib' / 'site-packages' / 'ultralytics'), 'ultralytics'),
    ],
    hiddenimports=[
        'ultralytics',
        'ultralytics.models',
        'ultralytics.models.yolo',
        'ultralytics.models.yolo.detect',
        'ultralytics.engine',
        'ultralytics.engine.predictor',
        'ultralytics.engine.results',
        'ultralytics.utils',
        'ultralytics.utils.torch_utils',
        'ultralytics.data',
        'ultralytics.nn',
        'ultralytics.nn.tasks',
        'torch',
        'torchvision',
        'cv2',
        'numpy',
        'PIL',
        'PyQt6',
        'PyQt6.QtWidgets',
        'PyQt6.QtGui',
        'PyQt6.QtCore',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # Vynechaj čo nepotrebujeme — zmenší výsledok
        'matplotlib',
        'notebook',
        'ipython',
        'scipy',
        'pandas',
        'tkinter',
        'wx',
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,      # onedir
    name='YOLO3',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,                   # kompresia — zmenší výsledok
    console=False,              # bez čierneho okna
    icon=str(ROOT / 'assets' / 'icons' / 'yolocat.ico'),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='YOLO3',               # názov výstupného priečinka v dist/
)
