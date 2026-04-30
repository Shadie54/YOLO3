import sys
from pathlib import Path

ROOT = Path(SPECPATH)

a = Analysis(
    [str(ROOT / 'main.py')],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[
        # assets
        (str(ROOT / 'assets'), 'assets'),
        # modely
        (str(ROOT / 'models'), 'models'),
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
    exclude_binaries=True,
    name='YoloCAT3',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    icon=str(ROOT / 'assets' / 'icons' / 'yolocat.ico'),

    # 🧾 VERSION INFO
    version=str(ROOT / 'version.txt'),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='YoloCAT3',
)