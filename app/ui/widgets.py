from functools import lru_cache

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractButton, QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton,
    QSizePolicy, QVBoxLayout,
)

from app.config import ROOT

INK = "#171926"
INDIGO = "#4846ce"
MUTED = "#56596b"

# Line icons share a 24 x 24 view box.
PATHS = {
    "camera": "M4 5h11q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V7q0-2 2-2Z M17 10l6-4v12l-6-4",
    "stats": "M4 20v-5 M9 20v-9 M14 20V7 M19 20V3",
    "search": "M18 10a8 8 0 1 1-16 0 8 8 0 1 1 16 0 M16 16l6 6",
    "folder": "M2 6q0-2 2-2h5l3 3h8q2 0 2 2v10q0 1-2 1H4q-2 0-2-2Z",
    "calendar": "M5 4h14q2 0 2 2v14q0 1-2 1H5q-2 0-2-2V6q0-2 2-2 M7 2v4 M17 2v4 M3 9h18",
    "filter": "M2 7h10m6 0h4M2 17h5m6 0h9 M18 7a3 3 0 1 1-6 0 3 3 0 1 1 6 0 M13 17a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
    "volume": "M2 8h5l6-5v18l-6-5H2Z M16 8q4 4 0 8 M19 5q7 7 0 14",
    "mute": "M2 8h5l6-5v18l-6-5H2Z M16 9l6 6m0-6-6 6",
    "right": "M9 5l7 7-7 7", "left": "M15 5l-7 7 7 7", "down": "M5 9l7 7 7-7",
    "arrow": "M2 12h19m-7-7 7 7-7 7",
    "download": "M12 2v14m-5-5 5 5 5-5M3 15v6h18v-6",
    "full": "M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6",
    "exit": "M3 9h6V3m6 0v6h6m0 6h-6v6m-6 0v-6H3",
    "play": "M5 2l16 10L5 22Z", "pause": "M7 4v16M17 4v16",
    "sent": "M2 11 22 2l-8 20-3-8Z M11 14 22 2",
    "close": "M4 4l16 16M20 4 4 20",
    "external": "M13 3h8v8M21 3 10 14M9 4H4v16h16v-5",
    "settings": "M12 8.8a3.2 3.2 0 1 0 0 6.4 3.2 3.2 0 1 0 0-6.4 M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z",
}


@lru_cache(maxsize=128)
def icon(name, color=INK):
    if name == "logo":
        return QIcon(str(ROOT / "windows/app.ico"))
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        f'<path d="{PATHS[name]}" stroke="{color}" fill="none" stroke-width="1.55" '
        'stroke-linecap="round" stroke-linejoin="round"/></svg>'
    )
    pixmap = QPixmap(96, 96)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    return QIcon(pixmap)


def label(text, style=""):
    widget = QLabel(text)
    widget.setObjectName(style)
    widget.setTextFormat(Qt.PlainText)
    return widget


def symbol(name, size=19, color=INK):
    widget = QLabel()
    widget.setFixedSize(size, size)
    widget.setPixmap(icon(name, color).pixmap(size * 2))
    widget.setScaledContents(True)
    return widget


def button(text, style="", image=None, tip=None, size=20):
    widget = QPushButton(text)
    widget.setObjectName(style)
    widget.setCursor(Qt.PointingHandCursor)
    if image:
        color = {"primary": "white", "link": INDIGO, "video": "white"}.get(style, INK)
        widget.setIcon(icon(image, color))
        widget.setIconSize(QSize(size, size))
    if tip:
        widget.setAccessibleName(tip)
        widget.setToolTip(tip)
    return widget


def panel(style="card"):
    widget = QFrame()
    widget.setObjectName(style)
    return widget


def divider(vertical=False):
    line = panel("rule")
    if vertical:
        line.setFixedWidth(1)
    else:
        line.setFixedHeight(1)
    return line


class Switch(QAbstractButton):
    def __init__(self, name):
        super().__init__()
        self.setAccessibleName(name)
        self.setCursor(Qt.PointingHandCursor)
        self.setCheckable(True)
        self.setFixedSize(44, 26)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QColor(INK) if self.hasFocus() else Qt.NoPen)
        p.setBrush(QColor(INDIGO if self.isChecked() else "#a5a8b8"))
        p.drawRoundedRect(QRectF(1, 1, 42, 24), 12, 12)
        p.setPen(Qt.NoPen)
        p.setBrush(Qt.white)
        p.drawEllipse(22 if self.isChecked() else 4, 4, 18, 18)


class Combo(QComboBox):
    def __init__(self, title, values):
        super().__init__()
        self.setAccessibleName(title)
        self.setCursor(Qt.PointingHandCursor)
        self.addItem(title, None)
        for text, key in values:
            self.addItem(text, key)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.view().setMinimumWidth(max(self.sizeHint().width(), 195))
        self.currentTextChanged.connect(self.setToolTip)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        icon("down").paint(p, self.width() - 30, self.height() // 2 - 8, 16, 16)


class Metrics(QFrame):
    def __init__(self, captions, large=False):
        super().__init__()
        self.setObjectName("card" if large else "metrics")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 10, 0, 10)
        layout.setSpacing(0)
        self.values = []
        for caption in captions:
            if self.values:
                layout.addWidget(divider(True))
            column = QVBoxLayout()
            column.setContentsMargins(22, 0, 6, 0)
            column.setSpacing(1)
            column.addWidget(label(caption, "muted"))
            value = label("0" if large else "—", "total" if large else "metric")
            value.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            self.values.append(value)
            column.addWidget(value)
            layout.addLayout(column, 1)


def thumbnail(store, row, width, height):
    widget = label("—", "thumb")
    widget.setAlignment(Qt.AlignCenter)
    widget.setFixedSize(width, height)
    path = store.media_path(row["photo"])
    if path:
        photo = QPixmap(str(path))
        if not photo.isNull():
            pix = QPixmap(width * 2, height * 2)
            pix.fill(Qt.transparent)
            p = QPainter(pix)
            p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            mask = QPainterPath()
            mask.addRoundedRect(QRectF(pix.rect()), 12, 12)
            p.setClipPath(mask)
            size = photo.size().scaled(pix.size(), Qt.KeepAspectRatioByExpanding)
            p.drawPixmap((pix.width() - size.width()) // 2, (pix.height() - size.height()) // 2,
                         size.width(), size.height(), photo)
            p.end()
            pix.setDevicePixelRatio(2)
            widget.setPixmap(pix)
    return widget
