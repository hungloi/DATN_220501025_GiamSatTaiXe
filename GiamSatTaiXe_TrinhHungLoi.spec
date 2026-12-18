from pathlib import Path
from shutil import copy2

from PyInstaller.utils.hooks import collect_data_files, copy_metadata

name = "GiamSatTaiXe_TrinhHungLoi"
root = Path(SPECPATH)
data = [
    ("assets/alert.mp3", "assets"),
    ("app/ui/theme.qss", "app/ui"),
    ("app/storage/schema.sql", "app/storage"),
    ("models/yolo11n/best.pt", "models/yolo11n"),
]
data += collect_data_files("mediapipe", includes=[
    "modules/face_landmark/*.binarypb", "modules/face_landmark/*.tflite",
    "modules/face_detection/*.tflite",
])
for package in ("torch", "torchvision", "ultralytics"):
    data += copy_metadata(package)

analysis = Analysis(
    ["windows/launcher.py"], pathex=[str(root)], datas=data,
    hiddenimports=["ultralytics.models", "ultralytics.nn.tasks", "ultralytics.models.yolo.detect",
                   "ultralytics.models.yolo.detect.predict", "mediapipe.python.solutions.face_mesh"],
    excludes=["jax", "jaxlib", "tkinter", "IPython", "pytest", "PySide6.QtWebEngineCore",
              "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick"],
    hooksconfig={"matplotlib": {"backends": ["Agg"]}},
)
pyz = PYZ(analysis.pure)
exe = EXE(pyz, analysis.scripts, [], exclude_binaries=True, name=name, console=False,
          icon=str(root / "windows/app.ico"), version=str(root / "windows/version.txt"), upx=False)
bundle = COLLECT(exe, analysis.binaries, analysis.datas, name=name, upx=False)

config = Path(DISTPATH) / name / "config"
config.mkdir(exist_ok=True)
copy2(root / "config/monitoring.json", config)
copy2(root / "config/telegram.env.example", config)
