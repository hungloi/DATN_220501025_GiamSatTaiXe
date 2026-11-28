import logging

import cv2
from PySide6.QtCore import QSize, Qt, QUrl, Signal
from PySide6.QtGui import QIcon, QImage, QPixmap
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.config import LABELS, ROOT
from app.ui.event_detail_dialog import EventDetailDialog

LOGGER = logging.getLogger(__name__)

MONITORING_STYLE = """
QWidget#monitoringPage {
    background: #10161d;
}

QLabel#monitorTitle {
    color: #f1f5f9;
    font-size: 26px;
    font-weight: 600;
}

QFrame#cameraPanel, QFrame#eventPanel {
    background: #18212b;
    border: 1px solid #293746;
    border-radius: 12px;
}

QFrame#cameraPanel QLabel, QFrame#eventPanel QLabel {
    background: transparent;
}

QFrame#cameraPanel QLabel#cameraPreview {
    background: #090e14;
    color: #9fb1c2;
    border-radius: 8px;
}

QLabel#cameraStatus {
    color: #8edbc4;
    font-weight: 600;
}

QLabel#eventHeading {
    color: #e7edf4;
    font-size: 16px;
    font-weight: 600;
}

QLabel#emptyEvents {
    color: #9fb1c2;
    padding: 16px 4px;
}

QListWidget#recentEvents {
    background: transparent;
    border: none;
    outline: none;
}

QListWidget#recentEvents::item {
    padding: 9px 8px;
    border-bottom: 1px solid #293746;
}

QListWidget#recentEvents::item:hover {
    background: #243241;
}

QListWidget#recentEvents::item:selected {
    background: #30465d;
    color: #ffffff;
}
"""


class MonitoringPage(QWidget):
    dashboard_requested = Signal()

    def __init__(self, worker, store, camera):
        super().__init__()
        self.worker = worker
        self.store = store
        self.camera = camera
        self.rows = []
        self.frame = None

        self.setObjectName("monitoringPage")
        self.setStyleSheet(MONITORING_STYLE)

        self.alert_audio = QAudioOutput(self)
        self.alert_audio.setVolume(0.25)
        self.alert_player = QMediaPlayer(self)
        self.alert_player.setAudioOutput(self.alert_audio)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 18)
        layout.setSpacing(14)
        layout.addLayout(self.build_header())

        body = QHBoxLayout()
        body.setSpacing(14)
        body.addWidget(self.build_camera_panel(), 1)
        body.addWidget(self.build_event_panel())
        layout.addLayout(body, 1)

        self.configure_alert_audio()

    def build_header(self):
        header = QHBoxLayout()
        header.setSpacing(10)

        title = QLabel("Giám sát tài xế")
        title.setObjectName("monitorTitle")
        header.addWidget(title)
        header.addStretch()

        self.sound_toggle = QCheckBox("Âm thanh")
        self.sound_toggle.toggled.connect(self.on_sound_toggled)
        header.addWidget(self.sound_toggle)

        dashboard = QPushButton("Thống kê")
        dashboard.clicked.connect(self.dashboard_requested.emit)
        header.addWidget(dashboard)

        upload = QPushButton("Tải video / ảnh")
        upload.setObjectName("primary")
        upload.clicked.connect(self.choose_file)
        header.addWidget(upload)

        return header

    def build_camera_panel(self):
        panel = QFrame()
        panel.setObjectName("cameraPanel")

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 10, 12, 12)
        layout.setSpacing(10)

        status_line = QHBoxLayout()
        self.status = QLabel("Đang nạp mô hình…")
        self.status.setObjectName("cameraStatus")
        self.status.setWordWrap(True)
        status_line.addWidget(self.status, 1)

        self.return_camera = QPushButton("Về trực tiếp")
        self.return_camera.clicked.connect(self.open_camera)
        self.return_camera.hide()
        status_line.addWidget(self.return_camera)
        layout.addLayout(status_line)

        self.preview = QLabel("Đang mở nguồn hình ảnh…")
        self.preview.setObjectName("cameraPreview")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setSizePolicy(
            QSizePolicy.Policy.Ignored,
            QSizePolicy.Policy.Ignored,
        )
        layout.addWidget(self.preview, 1)

        return panel

    def build_event_panel(self):
        panel = QFrame()
        panel.setObjectName("eventPanel")
        panel.setMinimumWidth(250)
        panel.setMaximumWidth(320)
        panel.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Expanding,
        )

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        heading = QLabel("Sự kiện gần đây")
        heading.setObjectName("eventHeading")
        layout.addWidget(heading)

        self.empty_events = QLabel("Chưa có sự kiện nào được ghi nhận.")
        self.empty_events.setObjectName("emptyEvents")
        self.empty_events.setWordWrap(True)
        layout.addWidget(self.empty_events)

        self.recent = QListWidget()
        self.recent.setObjectName("recentEvents")
        self.recent.setIconSize(QSize(72, 48))
        self.recent.setToolTip("Nhấp đúp vào sự kiện để xem minh chứng")
        self.recent.itemActivated.connect(self.open_event)
        layout.addWidget(self.recent, 1)

        return panel

    def configure_alert_audio(self):
        sound_file = ROOT / "assets" / "alert.mp3"
        if not sound_file.is_file():
            self.sound_toggle.setEnabled(False)
            self.sound_toggle.setToolTip("Thiếu tệp assets/alert.mp3")
            return

        self.sound_toggle.setChecked(True)
        self.sound_toggle.setToolTip("Phát còi khi webcam xác nhận sự kiện mới")
        self.alert_player.errorOccurred.connect(self.on_alert_error)
        self.alert_player.setSource(QUrl.fromLocalFile(str(sound_file)))

    def on_sound_toggled(self, enabled):
        if not enabled:
            self.alert_player.stop()
            self.worker.take_sound_alert()

    def on_alert_error(self, _error, message):
        LOGGER.warning("Không phát được âm thanh cảnh báo: %s", message)
        self.sound_toggle.setChecked(False)
        self.sound_toggle.setEnabled(False)
        self.sound_toggle.setToolTip(f"Không phát được assets/alert.mp3: {message}")

    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Tải video / ảnh",
            "",
            "Video và ảnh (*.mp4 *.avi *.mkv *.mov *.jpg *.jpeg *.png *.bmp *.webp)",
        )
        if path:
            self.alert_player.stop()
            self.worker.choose_source(path)
            self.return_camera.show()

    def open_camera(self):
        self.worker.choose_source(self.camera)
        self.return_camera.hide()

    def refresh_frame(self):
        sound_pending = self.worker.take_sound_alert()
        if (
            sound_pending
            and self.sound_toggle.isChecked()
            and self.alert_player.playbackState()
            != QMediaPlayer.PlaybackState.PlayingState
        ):
            self.alert_player.setPosition(0)
            self.alert_player.play()

        frame, status, clear = self.worker.read_preview()
        if self.status.text() != status:
            self.status.setText(status)

        if clear:
            self.frame = None
            self.preview.setText(status)

        if frame is not None:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            height, width = rgb.shape[:2]
            image = QImage(
                rgb.data,
                width,
                height,
                rgb.strides[0],
                QImage.Format.Format_RGB888,
            )
            self.frame = QPixmap.fromImage(image)
            self.fit_frame()

    def fit_frame(self):
        if self.frame is None or self.preview.size().isEmpty():
            return

        self.preview.setPixmap(self.frame.scaled(
            self.preview.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        ))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit_frame()

    def refresh_events(self):
        rows = self.store.query(limit=6)
        if [row["id"] for row in rows] == [row["id"] for row in self.rows]:
            return

        self.rows = rows
        self.empty_events.setVisible(not rows)
        self.recent.clear()

        for row in rows:
            name = LABELS.get(row["kind"], row["kind"])
            time = row["occurred_at"][11:19]
            item = QListWidgetItem(f'{name}\n{time} · {row["source"]}')
            item.setSizeHint(QSize(0, 68))

            photo = self.store.media_path(row["photo"])
            if photo:
                item.setIcon(QIcon(str(photo)))

            self.recent.addItem(item)

    def open_event(self, item):
        index = self.recent.row(item)
        if not 0 <= index < len(self.rows):
            return

        row = self.store.get(self.rows[index]["id"])
        if row:
            EventDetailDialog(row, self.store, self).exec()