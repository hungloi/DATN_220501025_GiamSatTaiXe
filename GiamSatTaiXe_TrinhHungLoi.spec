from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files

name = "GiamSatTaiXe_TrinhHungLoi"
root = Path(SPECPATH)
if not (root / "build/onnx/best.onnx").is_file():
    raise FileNotFoundError("Run windows/package_release.py to export the YOLO model first.")
data = [
    ("windows/app.ico", "windows"),
    ("assets/GiamSatTaiXe.png", "assets"),
    ("assets/alert.mp3", "assets"),
    ("config/monitoring.json", "config"),
    ("config/telegram.env.example", "config"),
    ("app/ui/theme.qss", "app/ui"),
    ("app/storage/schema.sql", "app/storage"),
    ("build/onnx/best.onnx", "models/yolo11n"),
]
data += collect_data_files("onnxruntime", includes=["LICENSE", "ThirdPartyNotices.txt"])
data += collect_data_files("mediapipe", includes=[
    "modules/face_landmark/*.binarypb", "modules/face_landmark/*.tflite",
    "modules/face_detection/*.tflite",
])
analysis = Analysis(
    ["windows/launcher.py"], pathex=[str(root)], datas=data,
    hiddenimports=["mediapipe.python.solutions.face_mesh"],
    excludes=["torch", "torchvision", "ultralytics", "onnx", "jax", "jaxlib",
              "tkinter", "IPython", "pytest", "PySide6.QtWebEngineCore",
              "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick"],
    hooksconfig={"matplotlib": {"backends": ["Agg"]}},
)
pyz = PYZ(analysis.pure)
exe = EXE(pyz, analysis.scripts, analysis.binaries, analysis.datas, [],
          name=name, console=False,
          icon=str(root / "windows/app.ico"), version=str(root / "windows/version.txt"), upx=False)
