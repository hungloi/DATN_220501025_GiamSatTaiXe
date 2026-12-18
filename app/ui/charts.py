from collections import Counter
from datetime import date, timedelta
from math import ceil

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QSizePolicy, QVBoxLayout, QWidget

from app.ui.widgets import INDIGO, INK, MUTED, label, panel


def day_counts(rows, start, end):
    counts = Counter(date.fromisoformat(row["occurred_at"][:10]) for row in rows)
    if not counts:
        return []
    first = start or min(counts)
    last = end or max(counts)
    if (last - first).days < 62:
        days = [first + timedelta(days=i) for i in range((last - first).days + 1)]
    else:
        days = sorted(counts)
    fmt = "%d/%m" if first.year == last.year else "%d/%m/%y"
    return [(day.strftime(fmt), counts[day]) for day in days]


class EventChart(QWidget):
    def __init__(self, horizontal=False):
        super().__init__()
        self.horizontal = horizontal
        self.data = []
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
        self.setMinimumHeight(95)

    def card(self, title):
        frame = panel()
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(17, 6, 14, 9)
        layout.setSpacing(4)
        layout.addWidget(label(title, "section"))
        layout.addWidget(self, 1)
        return frame

    def set_data(self, pairs):
        self.data = pairs
        self.setToolTip("\n".join(f"{key}  ·  {count}" for key, count in pairs))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setPen(QColor(MUTED))
        if not self.data:
            p.drawText(self.rect(), Qt.AlignCenter, "Chưa có dữ liệu")
        elif self.horizontal:
            self.draw_kinds(p)
        else:
            self.draw_days(p)

    def draw_kinds(self, p):
        n = len(self.data)
        step = self.height() / n
        font = self.font()
        font.setPixelSize(max(10, min(round(step * 0.76), round(self.width() / 38), 18)))
        p.setFont(font)
        metrics = p.fontMetrics()
        left = min(int(self.width() * .48), max(metrics.horizontalAdvance(k) for k, _ in self.data) + 32)
        maximum = max(count for _, count in self.data)
        span = self.width() - left - metrics.horizontalAdvance(str(maximum)) - 18
        p.setPen(QColor("#b9bdce"))
        p.drawLine(left, 0, left, self.height())
        p.setPen(QColor(INK))
        for i, (name, count) in enumerate(self.data):
            y, height = round(i * step), round(step)
            text = metrics.elidedText(name, Qt.ElideRight, left - 10)
            p.drawText(QRect(5, y, left - 10, height), Qt.AlignVCenter, text)
            width = max(1, round(span * count / maximum))
            p.fillRect(left + 1, y + round(height * .21), width, round(height * .58), QColor(INDIGO))
            p.drawText(QRect(left + width + 10, y, self.width(), height), Qt.AlignVCenter, str(count))

    def draw_days(self, p):
        font = self.font()
        font.setPixelSize(max(11, min(round(self.width() / 43), 17)))
        p.setFont(font)
        metrics = p.fontMetrics()
        maximum = max(count for _, count in self.data)
        ticks = min(5, max(2, self.height() // (metrics.height() + 3)))
        step = maximum // ticks + 1
        left = metrics.horizontalAdvance(str(step * ticks)) + 16
        top = metrics.height()
        bottom = self.height() - metrics.height() - 5
        pitch = (bottom - top) / ticks
        right = self.width() - 7
        for i in range(ticks + 1):
            y = bottom - round(pitch * i)
            p.setPen(QColor("#e4e5ef" if i else "#b9bdce"))
            p.drawLine(left, y, right, y)
            p.setPen(QColor(MUTED))
            p.drawText(QRect(0, y - 12, left - 10, 24), Qt.AlignVCenter | Qt.AlignRight, str(step * i))
        p.setPen(QColor("#b9bdce"))
        p.drawLine(left, top, left, bottom)
        spacing = (right - left) / len(self.data)
        bar = max(1, min(82, round(spacing * .74)))
        date_width = metrics.horizontalAdvance(self.data[0][0]) + 8
        stride = ceil(date_width / spacing)
        for i, (key, count) in enumerate(self.data):
            x = round(left + (i + .5) * spacing)
            if i % stride == 0:
                p.setPen(QColor(MUTED))
                center = max(date_width // 2, min(x, self.width() - date_width // 2))
                p.drawText(QRect(center - date_width // 2, bottom + 2, date_width, metrics.height()),
                           Qt.AlignCenter, key)
            if count:
                height = max(1, round(pitch * count / step))
                p.fillRect(x - bar // 2, bottom - height, bar, height, QColor(INDIGO))
                if metrics.horizontalAdvance(str(count)) < spacing:
                    p.setPen(QColor(INK))
                    p.drawText(QRect(x - 30, bottom - height - metrics.height() - 2, 60, metrics.height()),
                               Qt.AlignCenter, str(count))
