"""Export the trained YOLO model, build one portable EXE, and smoke-test it."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
NAME = "GiamSatTaiXe_TrinhHungLoi"
EXPORT = ROOT / "build" / "onnx"


def export_model():
    os.environ["YOLO_AUTOINSTALL"] = "false"
    os.environ["YOLO_CONFIG_DIR"] = str(ROOT / "build" / "ultralytics")
    import onnx
    from ultralytics import YOLO

    EXPORT.mkdir(parents=True, exist_ok=True)
    weights = shutil.copy2(ROOT / "models/yolo11n/best.pt", EXPORT)
    detector = YOLO(str(weights))
    path = detector.export(format="onnx", imgsz=640, batch=1, device="cpu", opset=17,
                           dynamic=True, simplify=False, nms=False)
    model = onnx.load(path)
    # Only the ordered label names are needed to interpret the raw YOLO output.
    names = [detector.names[i] for i in range(len(detector.names))]
    del model.metadata_props[:]
    onnx.helper.set_model_props(model, {"labels": json.dumps(names)})
    onnx.checker.check_model(model)
    onnx.save(model, path)
    print(f"Exported {path}: {names}", flush=True)


def build():
    subprocess.run([sys.executable, "windows/build_icon.py"], cwd=ROOT, check=True)
    subprocess.run([sys.executable, "-m", "PyInstaller", f"{NAME}.spec"], cwd=ROOT, check=True)
    exe = ROOT / "dist" / f"{NAME}.exe"
    if exe.stat().st_size >= 2**31:
        raise ValueError(f"Release asset too large: {exe}")
    with TemporaryDirectory() as temp:
        result = subprocess.run([str(exe), "--self-test"], cwd=temp, timeout=180)
        log = Path(temp) / "self-test.log"
        if log.exists():
            print(log.read_text(encoding="utf-8"))
        result.check_returncode()
    print(f"Ready: {exe} ({exe.stat().st_size:,} bytes)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    steps = parser.add_mutually_exclusive_group()
    steps.add_argument("--export-only", action="store_true")
    steps.add_argument("--build-only", action="store_true")
    args = parser.parse_args()
    if not args.build_only:
        export_model()
    if not args.export_only:
        build()
