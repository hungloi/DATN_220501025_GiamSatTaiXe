import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL_FILE = ROOT / "models" / "yolo11n" / "best.pt"
APP_DIR = Path(sys.executable).parent if getattr(sys, "frozen", False) else ROOT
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


def load_settings():
    path = APP_DIR / "config" / "monitoring.json"
    settings = json.loads(path.read_text(encoding="utf-8-sig"))

    if getattr(sys, "frozen", False) and str(settings["device"]) == "0":
        import torch

        if not torch.cuda.is_available():
            settings["device"] = "cpu"

    if settings["image_size"] <= 0 or settings["image_size"] % 32:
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
