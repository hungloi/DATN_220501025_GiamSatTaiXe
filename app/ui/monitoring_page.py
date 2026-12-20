import logging
from collections import deque
from datetime import date, datetime
from html import escape
from time import monotonic

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QImage
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QMenu, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from app.config import LABELS, ROOT
from app.monitoring.face_analysis import FaceAnalysis
from app.ui.event_detail_dialog import EventDetailDialog
from app.ui.media_view import MediaView
from app.ui.widgets import MUTED, Metrics, Switch, button, label, panel, symbol, thumbnail

LOGGER = logging.getLogger(__name__)


class MonitoringPage(QWidget):
    search_requested = Signal(object)

    def __init__(self, worker, store, camera):
        super().__init__()
        self.worker = worker
        self.store = store
        self.camera = camera
        self.source = "Webcam"
        self.kind = None
        self.recent_key = None
        self.frame_times = deque(maxlen=25)
        self.started = None
        self.last_status = None
        self.alert_audio = QAudioOutput(self)
        self.alert_audio.setVolume(0.25)
        self.alert_player = QMediaPlayer(self)
        self.alert_player.setAudioOutput(self.alert_audio)

        layout = QVBoxLayout(self)
        layout.addLayout(self.build_header())
        body = QHBoxLayout()
        body.setSpacing(17)
        body.addWidget(self.build_camera_panel(), 67)
        body.addWidget(self.build_event_panel(), 33)
        layout.addLayout(body, 1)
        self.configure_alert_audio()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        pad = max(18, min(44, round(self.height() * .043)))
        self.layout().setContentsMargins(pad, pad, pad, pad + 3)
        self.layout().setSpacing(pad)

    def build_header(self):
        header = QHBoxLayout()
        header.setSpacing(13)
        self.camera_heading = label("Camera tài xế", "title")
        header.addWidget(self.camera_heading)
        header.addSpacing(7)
        self.status = label("Đang nạp mô hình…", "secondary")
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.status.setWordWrap(True)
        header.addWidget(self.status, 1)
        self.session_button = button("Dừng", tip="Dừng giám sát và giải phóng nguồn")
        self.session_button.clicked.connect(self.toggle_session)
        self.stopped = False
        self.stop_pending = False
        header.addWidget(self.session_button)
        self.return_camera = button("Về camera")
        self.return_camera.clicked.connect(self.open_camera)
        self.return_camera.hide()
        header.addWidget(self.return_camera)
        header.addWidget(symbol("volume", 23, MUTED))
        header.addWidget(label("Âm báo", "secondary"))
        self.sound_toggle = Switch("Âm báo")
        self.sound_toggle.toggled.connect(self.on_sound_toggled)
        header.addWidget(self.sound_toggle)
        header.addSpacing(14)
        upload = button("  Mở video hoặc ảnh", "primary", "folder", size=23)
        upload.clicked.connect(self.choose_file)
        header.addWidget(upload)
        return header

    def build_camera_panel(self):
        card = panel()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.preview = MediaView("Đang mở nguồn hình ảnh…")
        self.stamp = label("", "overlay")
        self.fps = label("", "overlay")
        self.belt = label("", "belt")
        self.belt.hide()
        self.preview.controls.insertWidget(0, self.stamp)
        self.preview.controls.insertWidget(2, self.fps)
        self.info = label("", "belt")
        self.info.hide()
        self.technical = button("Thông số", "video", tip="Hiện EAR, MAR, Yaw và Pitch")
        self.technical.setCheckable(True)
        self.technical.toggled.connect(self.refresh_details)
        self.preview.controls.insertWidget(3, self.technical)
        reports = button("", "video", "folder", "Mở báo cáo FPS và sự kiện của các phiên đã kết thúc")
        reports.clicked.connect(self.open_reports)
        self.preview.controls.insertWidget(4, reports)
        self.preview.body.insertWidget(self.preview.body.count() - 1, self.info, 0, Qt.AlignLeft)
        self.preview.body.insertWidget(0, self.belt, 0, Qt.AlignRight)
        layout.addWidget(self.preview, 1)
        metrics = Metrics(("Trạng thái tài xế", "Nguồn hình ảnh", "Thời gian giám sát"))
        self.attention, self.source_label, self.duration = metrics.values
        self.attention.setTextFormat(Qt.RichText)
        self.source_label.setText(self.source)
        self.duration.setText("00:00:00")
        layout.addWidget(metrics)
        return card

    def build_event_panel(self):
        card = panel()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 13, 18, 20)
        layout.setSpacing(12)
        heading = QHBoxLayout()
        heading.addWidget(label("Sự kiện gần đây", "recentTitle"))
        heading.addStretch()
        self.filter_button = button("", "plain", "filter", "Lọc sự kiện gần đây", 25)
        self.filter_button.setFixedWidth(32)
        menu = QMenu(self.filter_button)
        for kind, name in [(None, "Tất cả hành vi"), *LABELS.items()]:
            action = menu.addAction(name)
            action.setData(kind)
            action.setCheckable(True)
        menu.actions()[0].setChecked(True)
        menu.triggered.connect(self.select_filter)
        self.filter_button.setMenu(menu)
        heading.addWidget(self.filter_button)
        layout.addLayout(heading)
        self.recent = QScrollArea()
        self.recent.setWidgetResizable(True)
        self.recent.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.recent.setAccessibleName("Danh sách sự kiện gần đây")
        layout.addWidget(self.recent, 1)
        link = button("Xem tất cả sự kiện  ", "link", "arrow")
        link.setLayoutDirection(Qt.RightToLeft)
        link.clicked.connect(lambda: self.search_requested.emit(self.kind))
        footer = QHBoxLayout()
        footer.addWidget(link)
        footer.addStretch()
        layout.addLayout(footer)
        return card

    def select_filter(self, action):
        for item in self.filter_button.menu().actions():
            item.setChecked(item == action)
        self.kind = action.data()
        self.filter_button.setToolTip(action.text())
        self.refresh()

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

    def open_reports(self):
        root = self.store.root / "metrics"
        root.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(root)))

    def refresh_details(self):
        text = getattr(self.worker, "details", "")
        visible = self.technical.isChecked() and bool(text) and isinstance(text, str)
        self.info.setVisible(visible and not self.preview.image.isNull())
        if visible:
            self.info.setText(text)

    def toggle_session(self):
        if self.stopped:
            self.open_camera()
            return
        self.alert_player.stop()
        self.stop_pending = True
        self.session_button.setEnabled(False)
        self.status.setText("Đang dừng…")
        self.worker.choose_source(None)

    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Mở video hoặc ảnh", "",
            "Video và ảnh (*.mp4 *.avi *.mkv *.mov *.jpg *.jpeg *.png *.bmp *.webp)",
        )
        if path:
            self.alert_player.stop()
            self.stop_pending = False
            self.worker.choose_source(path)
            self.source = "Tệp"
            self.camera_heading.setText("Phân tích tệp")
            self.return_camera.show()

    def open_camera(self):
        self.stop_pending = False
        self.worker.choose_source(self.camera)
        self.source = "Webcam"
        self.camera_heading.setText("Camera tài xế")
        self.return_camera.hide()

    def refresh_frame(self):
        if (self.worker.take_sound_alert() and self.session_button.isEnabled() and self.sound_toggle.isChecked()
                and self.alert_player.playbackState() != QMediaPlayer.PlayingState):
            self.alert_player.setPosition(0)
            self.alert_player.play()

        frame, status, clear, (attention, belt) = self.worker.read_preview()
        if self.stop_pending:
            if status != "Đã dừng" and not status.startswith("Không nạp được mô hình"):
                return
            self.stop_pending = False
        if clear or status != self.last_status:
            self.last_status = status
            self.set_status(status)
        if clear:
            self.started = None
            self.frame_times.clear()
            self.fps.clear()
            self.stamp.clear()
            self.duration.setText("00:00:00")
            self.preview.message = status
            self.preview.set_image(QImage())
        if status.startswith("Đã phân tích xong"):
            self.fps.clear()
        if frame is None and not clear:
            return

        if clear:
            self.info.hide()
        text = FaceAnalysis.STATUS_STYLES[attention][0] if attention else "Chưa có dữ liệu"
        color = "#35ce85" if attention == "Alert" else "#ed9528"
        if attention in (None, "Unknown"):
            color = "#9da0ae"
        if self.attention.toolTip() != text:
            self.attention.setText(f'<span style="color:{color}">●</span>  {text}')
            self.attention.setToolTip(text)
        self.belt.setText(FaceAnalysis.BELT_STYLES.get(belt, ("",))[0])
        self.belt.setVisible(bool(self.belt.text()))
        self.source_label.setText(self.source)
        if frame is None:
            return
        now = monotonic()
        self.started = self.started or now
        elapsed = int(now - self.started)
        self.duration.setText(f"{elapsed // 3600:02}:{elapsed // 60 % 60:02}:{elapsed % 60:02}")
        self.stamp.setText(datetime.now().strftime("%d/%m/%Y     %H:%M:%S" if self.preview.width() > 720 else "%H:%M:%S"))
        self.frame_times.append(now)
        if now > self.frame_times[0] and not status.startswith("Đã phân tích xong"):
            rate = (len(self.frame_times) - 1) / (now - self.frame_times[0])
            yolo = getattr(self.worker, "yolo_fps", 0.0)
            detail = f"  ·  YOLO {yolo:.0f}/s" if isinstance(yolo, float) and yolo > 0 else ""
            self.fps.setText(f"{rate:.0f} FPS{detail}")
        height, width = frame.shape[:2]
        self.preview.set_image(QImage(
            frame.data, width, height, frame.strides[0], QImage.Format_BGR888,
        ).copy())
        self.refresh_details()

    def set_status(self, status):
        live = status.startswith("●")
        error = status.startswith(("Lỗi", "Không", "Camera đã ngắt"))
        self.stopped = error or status.startswith(("Đã dừng", "Ảnh", "Đã phân tích xong"))
        self.session_button.setEnabled(not status.startswith("Không nạp được mô hình"))
        self.session_button.setText("Bắt đầu" if self.stopped else "Dừng")
        self.session_button.setToolTip("Bắt đầu giám sát bằng camera" if self.stopped else "Dừng giám sát")
        if self.stopped:
            self.return_camera.hide()
        if status == "Đã dừng":
            self.source = "—"
            self.camera_heading.setText("Camera tài xế")
        elif live:
            self.source = "Webcam"
            self.return_camera.hide()
        elif status.startswith("Ảnh"):
            self.source = "Ảnh"
            self.return_camera.hide()
        elif status.startswith(("Video", "Đã phân tích xong")):
            self.source = "Video"
            self.return_camera.setVisible(not self.stopped)
        color = "#35ce85" if live else "#787b90"
        if error:
            color = "#e04d4d"
            self.return_camera.hide()
        elif "Thiếu sáng" in status or "Chưa bật" in status:
            color = "#ed9528"
        self.status.setToolTip(status)
        self.status.setTextFormat(Qt.RichText)
        text = escape(status.lstrip("● ")) if not error else "Nguồn không khả dụng"
        self.status.setText(f'<span style="color:{color}">●</span>  {text}')

    def refresh(self):
        rows = self.store.query(kind=self.kind, limit=5)
        key = (rows, self.kind, date.today(), self.width() // 100, self.height() // 50)
        if key == self.recent_key:
            return
        self.recent_key = key
        content = panel("events")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        day = None
        if not rows:
            empty = label("Chưa có sự kiện nào." if not self.kind else "Chưa có sự kiện phù hợp.", "muted")
            layout.addWidget(empty)
        for row in rows:
            moment = datetime.fromisoformat(row["occurred_at"])
            if moment.date() != day:
                if day:
                    layout.addSpacing(10)
                day = moment.date()
                caption = "Hôm nay" if day == date.today() else moment.strftime("%d/%m/%Y")
                layout.addWidget(label(caption, "secondary"))
                layout.addSpacing(5)
            layout.addWidget(self.recent_item(row, moment))
        layout.addStretch()
        self.recent.setWidget(content)

    def recent_item(self, row, moment):
        name = LABELS.get(row["kind"], row["kind"])
        item = button("", "row", tip=f"{name} · {moment:%H:%M:%S}")
        item.clicked.connect(lambda: self.open_event(row["id"]))
        line = QHBoxLayout(item)
        line.setContentsMargins(1, 4, 0, 4)
        line.setSpacing(12)
        width = max(70, min(130, int(self.width() * .072)))
        line.addWidget(thumbnail(self.store, row, width, round(width * .55)))
        info = QVBoxLayout()
        info.setSpacing(1)
        title = label(name, "eventName")
        title.setWordWrap(True)
        info.addWidget(title)
        info.addWidget(label(moment.strftime("%H:%M:%S"), "muted"))
        line.addLayout(info, 1)
        line.addWidget(symbol("right", 16, MUTED))
        for child in item.findChildren(QWidget):
            child.setAttribute(Qt.WA_TransparentForMouseEvents)
        height = max(round(width * .75), 63)
        item.setStyleSheet(f"QPushButton#row {{ min-height: {height}px; max-height: {height}px; }}")
        return item

    def open_event(self, event_id):
        row = self.store.get(event_id)
        if row:
            EventDetailDialog.open_for(row, self.store, self)
