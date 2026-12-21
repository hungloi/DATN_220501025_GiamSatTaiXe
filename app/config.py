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


def validate_settings(settings):
    if not isinstance(settings, dict):
        raise ValueError("Cấu hình giám sát phải là một đối tượng JSON.")
    image_size = settings["image_size"]
    if isinstance(image_size, bool) or not isinstance(image_size, int) or image_size <= 0 or image_size % 32:
        raise ValueError("image_size phải là số dương chia hết cho 32.")
    for key in ("confidence", "iou"):
        if not 0 < settings[key] <= 1:
            raise ValueError(f"{key} phải nằm trong khoảng (0, 1].")
    if "face_confidence" in settings and not 0 < settings["face_confidence"] <= 1:
        raise ValueError("face_confidence phải nằm trong khoảng (0, 1].")
    if "camera" in settings and (isinstance(settings["camera"], bool) or not isinstance(settings["camera"], int) or settings["camera"] < 0):
        raise ValueError("camera phải là số nguyên không âm.")
    if "head_turn_count" in settings and (isinstance(settings["head_turn_count"], bool) or not isinstance(settings["head_turn_count"], int) or settings["head_turn_count"] < 2):
        raise ValueError("head_turn_count phải là số nguyên từ 2 trở lên.")
    for key in ("ear", "mar"):
        if key in settings and not 0 < settings[key] < 2:
            raise ValueError(f"{key} phải nằm trong khoảng (0, 2).")
    for key in ("yaw", "pitch", "attention_yaw", "attention_pitch", "head_turn_window"):
        if key in settings and settings[key] <= 0:
            raise ValueError(f"{key} phải lớn hơn 0.")
    for key in ("release_seconds", "clip_before", "clip_after", "minimum_center_brightness"):
        if key in settings and settings[key] < 0:
            raise ValueError(f"{key} không được âm.")
    if "event_confidence" in settings:
        for kind, value in settings["event_confidence"].items():
            if not 0 < value <= 1:
                raise ValueError(f"Ngưỡng tin cậy của {LABELS.get(kind, kind)} phải nằm trong (0, 1].")
    if "confirm_seconds" in settings:
        for kind, value in settings["confirm_seconds"].items():
            if value < 0:
                raise ValueError(f"Thời gian xác nhận của {LABELS.get(kind, kind)} không được âm.")
    return settings


def default_settings():
    return json.loads((ROOT / "config" / "monitoring.json").read_text(encoding="utf-8-sig"))


def load_settings(directory=APP_DIR):
    path = directory / "config" / "monitoring.json"
    settings = json.loads(path.read_text(encoding="utf-8-sig"))
    if settings.get("profile_version", 1) == 1:
        defaults = default_settings()
        if settings.get("mar") == .55:
            settings["mar"] = defaults["mar"]
        scores = settings.get("event_confidence", {})
        for kind, old in (("PhoneUse", .50), ("Smoking", .45)):
            if scores.get(kind) == old:
                scores[kind] = defaults["event_confidence"][kind]
        settings["profile_version"] = 3
    elif settings.get("profile_version") == 2:
        if settings.get("mar") == .40:
            settings["mar"] = default_settings()["mar"]
        settings["profile_version"] = 3
    if FROZEN:
        settings = {**default_settings(), **settings}
    return validate_settings(settings)


def save_settings(settings, directory=APP_DIR):
    validated = validate_settings(settings)
    path = Path(directory) / "config" / "monitoring.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(validated, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def telegram_credentials(directory=APP_DIR):
    path = Path(directory) / "config" / "telegram.env"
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


def save_telegram_credentials(token, chat_id, directory=APP_DIR):
    path = Path(directory) / "config" / "telegram.env"
    path.parent.mkdir(parents=True, exist_ok=True)
    clean_token = (token or "").strip()
    clean_chat = (chat_id or "").strip()
    path.write_text(
        f"TELEGRAM_BOT_TOKEN={clean_token}\nTELEGRAM_CHAT_ID={clean_chat}\n",
        encoding="utf-8",
    )
    return path
