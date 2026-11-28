import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL_FILE = ROOT / "models" / "yolo11n" / "best.pt"
RUNTIME = ROOT / "runtime"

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
    path = ROOT / "config" / "monitoring.json"
    settings = json.loads(path.read_text(encoding="utf-8-sig"))

    if settings["image_size"] <= 0 or settings["image_size"] % 32:
        raise ValueError("image_size phải là số dương chia hết cho 32.")
    for key in ("confidence", "iou"):
        if not 0 < settings[key] <= 1:
            raise ValueError(f"{key} phải nằm trong khoảng (0, 1].")

    return settings


def telegram_credentials():
    path = ROOT / "config" / "telegram.env"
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