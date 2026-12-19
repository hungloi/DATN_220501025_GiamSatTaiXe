from datetime import datetime

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QImage
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer, QVideoSink
from PySide6.QtWidgets import (
    QButtonGroup, QDialog, QFrame, QHBoxLayout, QPushButton, QSlider, QVBoxLayout,
)

from app.config import LABELS
from app.ui.media_view import MediaView
from app.ui.widgets import button, divider, icon, label, panel


def time_code(ms):
    seconds = ms // 1000
    return f"{seconds // 60:02}:{seconds % 60:02}"


class EventDetailDialog(QDialog):
    @classmethod
    def open_for(cls, row, store, parent, clip=False):
        window = parent.window()
        shade = QFrame(getattr(window, "pages", window))
        shade.setGeometry(shade.parentWidget().rect())
        shade.setStyleSheet("background: rgba(20, 22, 32, 60);")
        shade.show()
        dialog = cls(row, store, parent)
        if clip and dialog.clip:
            dialog.play_video()
        dialog.move(window.geometry().center() - dialog.rect().center())
        dialog.exec()
        shade.hide()
        shade.deleteLater()
        dialog.deleteLater()

    def __init__(self, row, store, parent=None):
        super().__init__(parent, Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("Chi tiết sự kiện")
        size = parent.window().size() if parent else self.screen().availableSize()
        width = min(size.width() - 42, max(875, round(size.width() * .72)))
        pad = round(width / 40)
        self.photo = store.media_path(row["photo"])
        self.clip = store.media_path(row["clip"])
        self.image = QImage(str(self.photo)) if self.photo else QImage()
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.sink = QVideoSink(self)
        self.player.setVideoSink(self.sink)
        self.sink.videoFrameChanged.connect(self.on_frame)
        self.player.errorOccurred.connect(self.on_error)
        self.finished.connect(self.stop)
        self.video_active = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        card = panel("dialogCard")
        outer.addWidget(card)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(pad, pad - 5, pad, pad - 2)
        layout.setSpacing(round(width / 50))
        heading = QHBoxLayout()
        heading.addWidget(label("Chi tiết sự kiện", "title"))
        heading.addStretch()
        close = button("", "plain", "close", "Đóng", 25)
        close.setFixedWidth(32)
        close.clicked.connect(self.reject)
        heading.addWidget(close)
        layout.addLayout(heading)
        tabs = QHBoxLayout()
        tabs.setSpacing(0)
        self.group = QButtonGroup(self)
        self.photo_tab = button("Ảnh minh chứng", "tab")
        self.clip_tab = button("Clip minh chứng", "tab")
        self.photo_tab.clicked.connect(self.show_photo)
        self.clip_tab.clicked.connect(self.play_video)
        self.clip_tab.setEnabled(bool(self.clip))
        if not self.clip:
            self.clip_tab.setToolTip("Chưa có clip minh chứng")
        for tab in (self.photo_tab, self.clip_tab):
            tab.setCheckable(True)
            self.group.addButton(tab)
            tabs.addWidget(tab)
        tabs.addStretch()
        lines = QVBoxLayout()
        lines.setSpacing(0)
        lines.addLayout(tabs)
        lines.addWidget(divider())
        layout.addLayout(lines)

        body = QHBoxLayout()
        body.setSpacing(16)
        media = QFrame()
        video_layout = QVBoxLayout(media)
        video_layout.setContentsMargins(0, 0, 0, 0)
        self.view = MediaView()
        self.add_controls()
        video_layout.addWidget(self.view)
        body.addWidget(media, 64)
        body.addWidget(divider(True))
        body.addLayout(self.metadata(row), 36)
        layout.addLayout(body, 1)
        layout.addWidget(divider())

        actions = QHBoxLayout()
        actions.setSpacing(12)
        self.external = button("", "plain", "external", "Mở bằng trình phát ngoài")
        self.external.setFixedWidth(36)
        self.external.clicked.connect(lambda: QDesktopServices.openUrl(self.player.source()))
        actions.addWidget(self.external)
        actions.addStretch()
        folder = button("  Mở thư mục", "", "folder")
        evidence = self.photo or self.clip
        folder.setEnabled(bool(evidence))
        if evidence:
            folder.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(evidence.parent))))
        actions.addWidget(folder)
        done = button("   Đóng   ", "primary")
        done.clicked.connect(self.accept)
        actions.addWidget(done)
        layout.addLayout(actions)
        for child in self.findChildren(QPushButton):
            child.setAutoDefault(False)
        self.resize(width, min(size.height() - 36, round(width * .60)))
        self.show_photo()
        if self.clip:
            self.player.setSource(QUrl.fromLocalFile(str(self.clip)))
            if self.image.isNull():
                self.play_video()

    def metadata(self, row):
        layout = QVBoxLayout()
        layout.setSpacing(0)
        heading = label(LABELS.get(row["kind"], row["kind"]), "title")
        heading.setWordWrap(True)
        layout.addWidget(heading)
        layout.addSpacing(14)
        moment = datetime.fromisoformat(row["occurred_at"])
        entries = [
            ("Thời gian", moment.strftime("%H:%M:%S · %d/%m/%Y")),
            ("Nguồn", row["source"]),
            ("Duy trì", f'{row["duration"]:.1f} giây'.replace(".", ",")),
            ("Telegram", row["telegram"]),
        ]
        if row["position"] is not None:
            entries.append(("Mốc video", f'{row["position"]:.1f} giây'.replace(".", ",")))
        if row["confidence"] is not None:
            entries.append(("Độ tin cậy", f'{row["confidence"]:.0%}'))
        for i, (caption, value) in enumerate(entries):
            if i:
                layout.addWidget(divider())
            line = QHBoxLayout()
            line.setContentsMargins(2, 9, 0, 9)
            line.addWidget(label(caption, "secondary"), 3)
            text = label(value)
            text.setWordWrap(True)
            line.addWidget(text, 5)
            layout.addLayout(line)
        layout.addStretch()
        return layout

    def add_controls(self):
        self.seek = QSlider(Qt.Horizontal)
        self.seek.setAccessibleName("Tua clip")
        self.seek.setRange(0, 0)
        self.seek.sliderMoved.connect(self.player.setPosition)
        self.seek.sliderReleased.connect(lambda: self.player.setPosition(self.seek.value()))
        self.seek.actionTriggered.connect(self.seek_action)
        self.player.durationChanged.connect(self.seek.setMaximum)
        self.player.positionChanged.connect(self.update_time)
        self.view.body.insertWidget(1, self.seek)
        self.play = button("", "video", "play", "Phát / Tạm dừng")
        self.play.clicked.connect(self.toggle_play)
        self.center_play = button("", "playOverlay", "play", "Phát / Tạm dừng", 26)
        self.center_play.setParent(self.view)
        self.center_play.setFixedSize(50, 50)
        self.center_play.clicked.connect(self.toggle_play)
        self.hide_play = QTimer(self, singleShot=True, interval=700)
        self.hide_play.timeout.connect(self.center_play.hide)
        self.view.resized.connect(self.position_play)
        self.view.clicked.connect(self.toggle_play)
        self.player.playbackStateChanged.connect(self.update_play)
        self.time = label("", "overlay")
        self.speed = button("1,0×", "video")
        self.speed.setToolTip("Tốc độ phát")
        self.speed.clicked.connect(self.cycle_speed)
        self.mute = button("", "video", "volume", "Bật / Tắt âm thanh")
        self.mute.clicked.connect(self.toggle_audio)
        self.player.hasAudioChanged.connect(self.mute.setEnabled)
        self.mute.setEnabled(False)
        self.view.controls.insertWidget(0, self.play)
        self.view.controls.insertWidget(1, self.time)
        self.view.controls.insertWidget(3, self.speed)
        self.view.controls.insertWidget(4, self.mute)

    def show_photo(self):
        self.video_active = False
        self.player.pause()
        self.center_play.hide()
        self.photo_tab.setChecked(True)
        self.view.message = "Chưa có ảnh minh chứng"
        self.view.set_image(self.image)
        self.set_controls(False)

    def play_video(self):
        if not self.clip or self.video_active:
            return
        self.video_active = True
        self.clip_tab.setChecked(True)
        self.set_controls(True)
        self.view.message = "Đang mở clip…"
        self.view.set_image(QImage())
        self.player.setPosition(0)
        self.player.play()

    def set_controls(self, visible):
        for widget in (self.play, self.time, self.seek, self.speed, self.mute, self.external):
            widget.setVisible(visible)

    def toggle_play(self):
        if not self.video_active:
            return
        if self.player.isPlaying():
            self.player.pause()
        else:
            self.player.play()

    def cycle_speed(self):
        rates = (1.0, 1.5, 2.0, 0.5)
        rate = rates[(rates.index(self.player.playbackRate()) + 1) % len(rates)]
        self.player.setPlaybackRate(rate)
        self.speed.setText(f"{rate:.1f}×".replace(".", ","))

    def toggle_audio(self):
        self.audio.setMuted(not self.audio.isMuted())
        self.mute.setIcon(icon("mute" if self.audio.isMuted() else "volume", "white"))

    def update_play(self, state):
        playing = state == QMediaPlayer.PlayingState
        image = icon("pause" if playing else "play", "white")
        self.play.setIcon(image)
        self.center_play.setIcon(image)
        self.hide_play.stop()
        if self.video_active:
            self.position_play()
            self.center_play.show()
            if playing:
                self.hide_play.start()

    def position_play(self):
        self.center_play.move(self.view.rect().center() - self.center_play.rect().center())

    def update_time(self, ms):
        if not self.seek.isSliderDown():
            self.seek.setValue(ms)
        self.time.setText(f"{time_code(ms)} / {time_code(self.player.duration())}")

    def seek_action(self, _action):
        if not self.seek.isSliderDown():
            self.player.setPosition(self.seek.sliderPosition())

    def on_frame(self, frame):
        if self.video_active and frame.isValid():
            self.view.set_image(frame.toImage())

    def on_error(self, error, message):
        if self.video_active:
            self.view.message = "Không thể phát clip. Hãy mở bằng trình phát ngoài."
            self.view.set_image(QImage())

    def stop(self):
        self.video_active = False
        self.player.stop()
