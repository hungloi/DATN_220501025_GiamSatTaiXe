import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FROZEN = getattr(sys, "frozen", False)
MODEL_FILE = ROOT / "models" / "yolo11n" / ("best.onnx" if FROZEN else "best.pt")
# A one-file build unpacks to a temporary directory. Only read resources there.
APP_DIR = (Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "GiamSatTaiXe_TrinhHungLoi"
           if FROZEN else ROOT)
RUNTIME = APP_DIR / "runtime"

LABELS = {
    "PhoneUse": "Dùng điện thoại",
    "Smoking": "Hút thuốc",
    "Eating": "Ăn uống",
    "Drinking": "Uống nước",
    "Distracted": "Dấu hiệu không chú ý",
    "Drowsy": "Dấu hiệu nhắm mắt",
    "Seatbelt": "Dây an toàn",
    "SafeDriving": "Lái xe bình thường",
    "EyesClosed": "Nhắm mắt kéo dài",
    "Yawning": "Ngáp",
    "HeadTurn": "Quay hoặc cúi đầu kéo dài",
    "RepeatedHeadTurns": "Quay đầu qua lại",
}


def initialize_user_config():
    if not FROZEN:
        return
    directory = APP_DIR / "config"
    directory.mkdir(parents=True, exist_ok=True)
    for name in ("monitoring.json", "telegram.env.example"):
        source = ROOT / "config" / name
        try:
            with (directory / name).open("xb") as output:
                output.write(source.read_bytes())
        except FileExistsError:
            pass


def load_settings(directory=APP_DIR):
    path = directory / "config" / "monitoring.json"
    settings = json.loads(path.read_text(encoding="utf-8-sig"))

    if not isinstance(settings, dict):
        raise ValueError("Cấu hình giám sát phải là một đối tượng JSON.")
    if FROZEN:
        defaults = json.loads((ROOT / "config/monitoring.json").read_text(encoding="utf-8-sig"))
        settings = {**defaults, **settings}
    if not isinstance(settings["image_size"], int) or settings["image_size"] <= 0 or settings["image_size"] % 32:
        raise ValueError("image_size phải là số dương chia hết cho 32.")
    for key in ("confidence", "iou"):
        if not 0 < settings[key] <= 1:
            raise ValueError(f"{key} phải nằm trong khoảng (0, 1].")

    return settings


def telegram_credentials():
    path = APP_DIR / "config" / "telegram.env"
    values = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, separator, value = line.partition("=")
            if separator:
                values[key.strip()] = value.strip()
    return (
        os.getenv("TELEGRAM_BOT_TOKEN") or values.get("TELEGRAM_BOT_TOKEN"),
        os.getenv("TELEGRAM_CHAT_ID") or values.get("TELEGRAM_CHAT_ID"),
    )
