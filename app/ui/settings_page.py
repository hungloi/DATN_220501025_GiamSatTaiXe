import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox, QDoubleSpinBox, QGridLayout, QHBoxLayout, QLineEdit,
    QScrollArea, QSizePolicy, QSpinBox, QVBoxLayout, QWidget,
)

from app.config import (
    APP_DIR, LABELS, default_settings, save_settings, save_telegram_credentials,
    telegram_credentials,
)
from app.ui.widgets import Switch, button, divider, label, panel


IMAGE_SIZES = (320, 480, 640, 800, 960, 1280)
CONFIDENCE_KEYS = ("PhoneUse", "Smoking", "Drinking", "Eating", "Distracted")
CONFIRM_KEYS = (
    "PhoneUse", "Smoking", "Drinking", "Eating",
    "EyesClosed", "Yawning", "HeadTurn", "RepeatedHeadTurns", "Distracted",
)


def _int_box(low, high):
    box = QSpinBox()
    box.setRange(low, high)
    return box


def _float_box(low, high, step=0.05, decimals=2):
    box = QDoubleSpinBox()
    box.setRange(low, high)
    box.setSingleStep(step)
    box.setDecimals(decimals)
    return box


class SettingsPage(QWidget):
    settings_saved = Signal(dict)

    def __init__(self, settings, worker, directory=None):
        super().__init__()
        self.worker = worker
        self.directory = directory or APP_DIR
        self.base_settings = settings
        self.confirm_boxes = {}
        self.conf_boxes = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setObjectName("pageScroll")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        outer.addWidget(scroll, 1)

        container = QWidget()
        container.setObjectName("settingsContent")
        self.content = QVBoxLayout(container)
        self.content.setSpacing(18)
        scroll.setWidget(container)

        self.content.addLayout(self._build_header())
        self.content.addWidget(self._build_telegram_card())

        middle = QHBoxLayout()
        middle.setSpacing(18)
        middle.addWidget(self._build_detection_card(), 1)
        middle.addWidget(self._build_face_card(), 1)
        self.content.addLayout(middle)

        self.content.addWidget(self._build_behavior_card())
        self.content.addLayout(self._build_footer())
        self.content.addStretch(1)

        token, chat_id = telegram_credentials(self.directory)
        self.apply_values(settings, token or "", chat_id or "")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        pad = max(18, min(40, round(self.height() * .038)))
        self.content.setContentsMargins(pad, pad, pad, pad + 6)

    def _build_header(self):
        bar = QHBoxLayout()
        bar.setSpacing(14)
        bar.addWidget(label("Cài đặt hệ thống", "title"))
        self.feedback = label("", "hint")
        self.feedback.setWordWrap(True)
        self.feedback.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        bar.addWidget(self.feedback, 1)
        reset_btn = button("Khôi phục mặc định")
        reset_btn.clicked.connect(self.restore_defaults)
        bar.addWidget(reset_btn)
        save_btn = button("Lưu cài đặt", "primary")
        save_btn.clicked.connect(self.save)
        bar.addWidget(save_btn)
        return bar

    def _build_telegram_card(self):
        card = panel()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 18, 22, 20)
        layout.setSpacing(12)

        top = QHBoxLayout()
        top.addWidget(label("Thông báo Telegram API", "section"))
        top.addStretch(1)
        self.telegram_state = label("", "hint")
        top.addWidget(self.telegram_state)
        layout.addLayout(top)
        layout.addWidget(divider())

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)

        grid.addWidget(label("Bot Token", "secondary"), 0, 0)
        token_row = QHBoxLayout()
        token_row.setSpacing(8)
        self.token_input = QLineEdit()
        self.token_input.setPlaceholderText("Ví dụ: 123456789:AA...")
        self.token_input.setEchoMode(QLineEdit.Password)
        self.token_input.setAccessibleName("Telegram Bot Token")
        token_row.addWidget(self.token_input, 1)
        self.reveal_button = button("Hiện")
        self.reveal_button.setFixedWidth(78)
        self.reveal_button.clicked.connect(self.toggle_token)
        token_row.addWidget(self.reveal_button)
        grid.addLayout(token_row, 0, 1)

        grid.addWidget(label("Chat ID", "secondary"), 1, 0)
        self.chat_input = QLineEdit()
        self.chat_input.setPlaceholderText("Ví dụ: 123456789 hoặc -100...")
        self.chat_input.setAccessibleName("Telegram Chat ID")
        grid.addWidget(self.chat_input, 1, 1)

        grid.addWidget(label("Gửi cho video", "secondary"), 2, 0)
        video_row = QHBoxLayout()
        video_row.setSpacing(10)
        self.video_switch = Switch("Gửi thông báo khi phân tích video")
        video_row.addWidget(self.video_switch)
        video_row.addWidget(label("Tự động gửi Telegram khi xác nhận sự kiện từ tệp video", "hint"))
        video_row.addStretch(1)
        grid.addLayout(video_row, 2, 1)

        grid.setColumnStretch(1, 1)
        layout.addLayout(grid)

        env_note = "Tệp cấu hình lưu tại " + str(self.directory / "config") + " (không chia sẻ tệp telegram.env)."
        if os.getenv("TELEGRAM_BOT_TOKEN") or os.getenv("TELEGRAM_CHAT_ID"):
            env_note += " Biến môi trường hệ thống đang ghi đè giá trị tệp."
        hint = label(env_note, "hint")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        return card

    def _build_detection_card(self):
        card = panel()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 18, 22, 20)
        layout.setSpacing(12)
        layout.addWidget(label("Nguồn & nhận diện", "section"))
        layout.addWidget(divider())

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)

        self.camera_box = _int_box(0, 10)
        self.device_box = QComboBox()
        self.device_box.addItem("GPU (0)", "0")
        self.device_box.addItem("CPU", "cpu")
        self.size_box = QComboBox()
        for size in IMAGE_SIZES:
            self.size_box.addItem(f"{size} px" + (" · Xem trước tối đa 960 px" if size <= 480 else ""), size)
        self.confidence_box = _float_box(0.01, 1.0)
        self.iou_box = _float_box(0.01, 1.0)
        self.face_conf_box = _float_box(0.01, 1.0)
        self.brightness_box = _int_box(0, 255)

        rows = (
            ("Chỉ số camera", self.camera_box),
            ("Thiết bị xử lý", self.device_box),
            ("Kích thước ảnh YOLO", self.size_box),
            ("Độ tin cậy chung", self.confidence_box),
            ("Ngưỡng chồng lặp (IoU)", self.iou_box),
            ("Độ tin cậy khuôn mặt", self.face_conf_box),
            ("Độ sáng tối thiểu", self.brightness_box),
        )
        for index, (caption, widget) in enumerate(rows):
            grid.addWidget(label(caption, "secondary"), index, 0)
            grid.addWidget(widget, index, 1)
        grid.setColumnStretch(1, 1)
        layout.addLayout(grid)
        layout.addStretch(1)
        return card

    def _build_face_card(self):
        card = panel()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 18, 22, 20)
        layout.setSpacing(12)
        layout.addWidget(label("Ngưỡng khuôn mặt & thời gian", "section"))
        layout.addWidget(divider())

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)

        self.ear_box = _float_box(0.05, 1.0, 0.01, 2)
        self.mar_box = _float_box(0.1, 1.5, 0.01, 2)
        self.yaw_box = _float_box(1, 90, 1, 0)
        self.pitch_box = _float_box(1, 90, 1, 0)
        self.att_yaw_box = _float_box(1, 90, 1, 0)
        self.att_pitch_box = _float_box(1, 90, 1, 0)
        self.turn_window_box = _float_box(1, 60, 0.5, 1)
        self.turn_count_box = _int_box(2, 20)
        self.release_box = _float_box(0.0, 10.0, 0.1, 1)
        self.clip_before_box = _float_box(0.0, 30.0, 0.5, 1)
        self.clip_after_box = _float_box(0.0, 30.0, 0.5, 1)

        rows = (
            ("EAR nhắm mắt", self.ear_box),
            ("MAR ngáp", self.mar_box),
            ("Góc quay đầu (yaw °)", self.yaw_box),
            ("Góc cúi đầu (pitch °)", self.pitch_box),
            ("Yaw mất chú ý (°)", self.att_yaw_box),
            ("Pitch mất chú ý (°)", self.att_pitch_box),
            ("Cửa sổ quay đầu (giây)", self.turn_window_box),
            ("Số lần quay đầu", self.turn_count_box),
            ("Giữ trạng thái (giây)", self.release_box),
            ("Clip trước sự kiện (giây)", self.clip_before_box),
            ("Clip sau sự kiện (giây)", self.clip_after_box),
        )
        for index, (caption, widget) in enumerate(rows):
            grid.addWidget(label(caption, "secondary"), index, 0)
            grid.addWidget(widget, index, 1)
        grid.setColumnStretch(1, 1)
        layout.addLayout(grid)
        return card

    def _build_behavior_card(self):
        card = panel()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 18, 22, 20)
        layout.setSpacing(12)
        layout.addWidget(label("Ngưỡng từng hành vi", "section"))
        layout.addWidget(divider())

        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(10)
        grid.addWidget(label("Hành vi", "muted"), 0, 0)
        grid.addWidget(label("Xác nhận (giây)", "muted"), 0, 1)
        grid.addWidget(label("Độ tin cậy", "muted"), 0, 2)

        for row, key in enumerate(CONFIRM_KEYS, start=1):
            grid.addWidget(label(LABELS.get(key, key), "secondary"), row, 0)
            confirm = _float_box(0.0, 30.0, 0.1, 1)
            self.confirm_boxes[key] = confirm
            grid.addWidget(confirm, row, 1)
            if key in CONFIDENCE_KEYS:
                conf = _float_box(0.01, 1.0, 0.05, 2)
                self.conf_boxes[key] = conf
                grid.addWidget(conf, row, 2)
            else:
                grid.addWidget(label("Theo khuôn mặt", "hint"), row, 2)
        grid.setColumnStretch(0, 1)
        layout.addLayout(grid)
        return card

    def _build_footer(self):
        row = QHBoxLayout()
        row.setSpacing(12)
        hint = label(
            "Thay đổi Telegram có hiệu lực ngay. Thông số nhận diện áp dụng khi mở lại nguồn hoặc khởi động lại ứng dụng.",
            "hint",
        )
        hint.setWordWrap(True)
        row.addWidget(hint, 1)
        save_btn = button("Lưu cài đặt", "primary")
        save_btn.clicked.connect(self.save)
        row.addWidget(save_btn)
        return row

    def _update_telegram_state(self, token, chat_id):
        if token.strip() and chat_id.strip():
            self.telegram_state.setText("● Đã cấu hình")
            self.telegram_state.setObjectName("statusOk")
        else:
            self.telegram_state.setText("○ Chưa cấu hình")
            self.telegram_state.setObjectName("hint")
        self.telegram_state.style().unpolish(self.telegram_state)
        self.telegram_state.style().polish(self.telegram_state)

    def _set_feedback(self, text, ok=True):
        self.feedback.setText(text)
        self.feedback.setObjectName("statusOk" if ok else "statusErr")
        self.feedback.style().unpolish(self.feedback)
        self.feedback.style().polish(self.feedback)

    def apply_values(self, settings, token=None, chat_id=None):
        if token is not None:
            self.token_input.setText(token)
        if chat_id is not None:
            self.chat_input.setText(chat_id)
        self._update_telegram_state(self.token_input.text(), self.chat_input.text())
        self.video_switch.setChecked(bool(settings.get("telegram_for_videos", False)))
        self.camera_box.setValue(int(settings.get("camera", 0)))

        device = str(settings.get("device", "0"))
        idx = self.device_box.findData(device)
        if idx < 0:
            self.device_box.addItem(device, device)
            idx = self.device_box.count() - 1
        self.device_box.setCurrentIndex(idx)

        size = int(settings.get("image_size", 640))
        size_idx = self.size_box.findData(size)
        if size_idx < 0:
            self.size_box.addItem(f"{size} px" + (" · Xem trước tối đa 960 px" if size <= 480 else ""), size)
            size_idx = self.size_box.count() - 1
        self.size_box.setCurrentIndex(size_idx)

        self.confidence_box.setValue(float(settings.get("confidence", 0.25)))
        self.iou_box.setValue(float(settings.get("iou", 0.45)))
        self.face_conf_box.setValue(float(settings.get("face_confidence", 0.5)))
        self.brightness_box.setValue(int(settings.get("minimum_center_brightness", 32)))

        self.ear_box.setValue(float(settings.get("ear", 0.19)))
        self.mar_box.setValue(float(settings.get("mar", 0.36)))
        self.yaw_box.setValue(float(settings.get("yaw", 30)))
        self.pitch_box.setValue(float(settings.get("pitch", 25)))
        self.att_yaw_box.setValue(float(settings.get("attention_yaw", 20)))
        self.att_pitch_box.setValue(float(settings.get("attention_pitch", 16)))
        self.turn_window_box.setValue(float(settings.get("head_turn_window", 10)))
        self.turn_count_box.setValue(int(settings.get("head_turn_count", 3)))
        self.release_box.setValue(float(settings.get("release_seconds", 1.2)))
        self.clip_before_box.setValue(float(settings.get("clip_before", 5)))
        self.clip_after_box.setValue(float(settings.get("clip_after", 5)))

        confirm = settings.get("confirm_seconds", {})
        for key, box in self.confirm_boxes.items():
            box.setValue(float(confirm.get(key, 0.0)))
        event_conf = settings.get("event_confidence", {})
        for key, box in self.conf_boxes.items():
            box.setValue(float(event_conf.get(key, 0.5)))

    def collect_settings(self):
        settings = dict(self.base_settings)
        settings.update({
            "camera": int(self.camera_box.value()),
            "device": str(self.device_box.currentData()),
            "image_size": int(self.size_box.currentData()),
            "confidence": round(float(self.confidence_box.value()), 3),
            "iou": round(float(self.iou_box.value()), 3),
            "minimum_center_brightness": int(self.brightness_box.value()),
            "face_confidence": round(float(self.face_conf_box.value()), 3),
            "ear": round(float(self.ear_box.value()), 3),
            "mar": round(float(self.mar_box.value()), 3),
            "yaw": round(float(self.yaw_box.value()), 1),
            "pitch": round(float(self.pitch_box.value()), 1),
            "attention_yaw": round(float(self.att_yaw_box.value()), 1),
            "attention_pitch": round(float(self.att_pitch_box.value()), 1),
            "head_turn_window": round(float(self.turn_window_box.value()), 1),
            "head_turn_count": int(self.turn_count_box.value()),
            "release_seconds": round(float(self.release_box.value()), 2),
            "clip_before": round(float(self.clip_before_box.value()), 1),
            "clip_after": round(float(self.clip_after_box.value()), 1),
            "telegram_for_videos": self.video_switch.isChecked(),
            "event_confidence": {
                **settings.get("event_confidence", {}),
                **{key: round(float(box.value()), 3) for key, box in self.conf_boxes.items()},
            },
            "confirm_seconds": {
                **settings.get("confirm_seconds", {}),
                **{key: round(float(box.value()), 2) for key, box in self.confirm_boxes.items()},
            },
        })
        return settings

    def toggle_token(self):
        hidden = self.token_input.echoMode() == QLineEdit.Password
        self.token_input.setEchoMode(QLineEdit.Normal if hidden else QLineEdit.Password)
        self.reveal_button.setText("Ẩn" if hidden else "Hiện")

    def restore_defaults(self):
        self.apply_values(default_settings())
        self._set_feedback("Đã nạp thông số mặc định. Nhấn Lưu cài đặt để áp dụng.")

    def save(self):
        token = self.token_input.text().strip()
        chat_id = self.chat_input.text().strip()
        try:
            settings = self.collect_settings()
            save_settings(settings, self.directory)
            save_telegram_credentials(token, chat_id, self.directory)
        except (OSError, ValueError) as error:
            self._set_feedback(f"Không lưu được: {error}", ok=False)
            return

        self.base_settings = settings
        self._update_telegram_state(token, chat_id)
        if self.worker is not None and hasattr(self.worker, "update_settings"):
            self.worker.update_settings(settings, token, chat_id)
        self.settings_saved.emit(settings)
        self._set_feedback("Đã lưu cài đặt thành công.", ok=True)

    def refresh(self):
        pass
