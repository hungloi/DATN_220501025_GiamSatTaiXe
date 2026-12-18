from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath
from PySide6.QtWidgets import QDialog, QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

from app.ui.widgets import button, icon


class MediaView(QWidget):
    """Paint BGR camera frames, photos and decoded clip frames with the same controls."""

    clicked = Signal()
    resized = Signal()

    def __init__(self, message=""):
        super().__init__()
        self.image = QImage()
        self.message = message
        self.fullscreen = None
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(18, 12, 14, 10)
        self.body.setSpacing(1)
        self.body.addStretch()
        self.controls = QHBoxLayout()
        self.controls.setSpacing(10)
        self.expand = button("", "video", "full", "Toàn màn hình", 24)
        self.expand.setFixedWidth(34)
        self.expand.clicked.connect(self.toggle_fullscreen)
        self.controls.addStretch()
        self.controls.addWidget(self.expand)
        self.body.addLayout(self.controls)

    def set_image(self, image):
        self.image = image
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.resized.emit()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        clip = QPainterPath()
        radius = 0 if self.fullscreen else 12
        clip.addRoundedRect(QRectF(self.rect()), radius, radius)
        p.setClipPath(clip)
        p.fillRect(self.rect(), QColor("#171925"))
        if self.image.isNull():
            p.setPen(Qt.white)
            p.drawText(self.rect().adjusted(25, 25, -25, -25),
                       Qt.AlignCenter | Qt.TextWordWrap, self.message)
            return
        size = self.image.size().scaled(self.size(), Qt.KeepAspectRatio)
        # Fill tiny gaps from window rounding, but keep non-widescreen footage intact.
        if size.width() >= self.width() * .96 and size.height() >= self.height() * .96:
            size = self.image.size().scaled(self.size(), Qt.KeepAspectRatioByExpanding)
        x, y = (self.width() - size.width()) // 2, (self.height() - size.height()) // 2
        target = QRectF(x, y, size.width(), size.height())
        p.drawImage(target, self.image)
        if not self.expand.isHidden():
            gradient = QLinearGradient(0, self.height() - 85, 0, self.height())
            gradient.setColorAt(0, QColor(0, 0, 0, 0))
            gradient.setColorAt(1, QColor(0, 0, 0, 155))
            p.fillRect(self.rect(), gradient)

    def mouseDoubleClickEvent(self, event):
        self.toggle_fullscreen()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()

    def toggle_fullscreen(self):
        if self.fullscreen:
            self.fullscreen.reject()
            return
        parent = self.parentWidget()
        layout = parent.layout()
        index = layout.indexOf(self)
        stretch = layout.stretch(index)
        dialog = QDialog(parent, Qt.FramelessWindowHint)
        self.fullscreen = dialog
        body = QVBoxLayout(dialog)
        body.setContentsMargins(0, 0, 0, 0)
        body.addWidget(self)
        self.expand.setIcon(icon("exit", "white"))
        self.expand.setToolTip("Thoát toàn màn hình (Esc)")
        dialog.showFullScreen()
        dialog.exec()
        layout.insertWidget(index, self, stretch)
        self.fullscreen = None
        self.expand.setIcon(icon("full", "white"))
        self.expand.setToolTip("Toàn màn hình")
        self.show()
        dialog.deleteLater()
