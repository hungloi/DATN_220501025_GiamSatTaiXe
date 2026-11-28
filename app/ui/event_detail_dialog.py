from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QPushButton, QStackedWidget, QVBoxLayout,
)

from app.config import LABELS


class EventDetailDialog(QDialog):
    def __init__(self, row, store, parent=None):
        super().__init__(parent)
        self.setWindowTitle(LABELS.get(row["kind"], row["kind"]))
        self.resize(760, 550)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(
            f'{row["occurred_at"][:19].replace("T", " ")}'
            f' · {row["source"]} · Telegram: {row["telegram"]}'
        ))

        self.stack = QStackedWidget()
        self.image = QLabel("Chưa có ảnh minh chứng")
        self.image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        photo = store.media_path(row["photo"])
        if photo:
            pixmap = QPixmap(str(photo))
            if not pixmap.isNull():
                self.image.setPixmap(pixmap.scaled(
                    710, 420, Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                ))
        self.stack.addWidget(self.image)

        video = QVideoWidget()
        self.stack.addWidget(video)
        layout.addWidget(self.stack, 1)

        self.player = QMediaPlayer(self)
        self.player.setVideoOutput(video)

        buttons = QHBoxLayout()
        photo_button = QPushButton("Xem ảnh")
        photo_button.clicked.connect(self.show_photo)
        buttons.addWidget(photo_button)

        clip = store.media_path(row["clip"])
        if clip:
            url = QUrl.fromLocalFile(str(clip))
            self.player.setSource(url)
            play = QPushButton("Phát clip")
            play.clicked.connect(self.play_video)
            buttons.addWidget(play)
            external = QPushButton("Mở bằng trình phát ngoài")
            external.clicked.connect(lambda: QDesktopServices.openUrl(url))
            buttons.addWidget(external)

        layout.addLayout(buttons)
        self.finished.connect(lambda _result: self.player.stop())

    def show_photo(self):
        self.player.pause()
        self.stack.setCurrentIndex(0)

    def play_video(self):
        self.stack.setCurrentIndex(1)
        self.player.setPosition(0)
        self.player.play()