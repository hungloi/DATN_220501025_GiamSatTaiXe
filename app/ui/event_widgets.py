from datetime import date, datetime, timedelta

from PySide6.QtCore import QDate, QRect, Qt, Signal
from PySide6.QtGui import QFontMetrics, QPainter
from PySide6.QtWidgets import (
    QDateEdit, QDialog, QFormLayout, QHBoxLayout, QHeaderView, QMenu,
    QPushButton, QSizePolicy, QTableWidget, QTableWidgetItem, QWidget,
)

from app.config import LABELS
from app.ui.event_detail_dialog import EventDetailDialog
from app.ui.widgets import Combo, MUTED, button, icon, label, symbol, thumbnail


class DateRange(QPushButton):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("period")
        self.setAccessibleName("Khoảng thời gian")
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        menu = QMenu(self)
        for name, days in (("Hôm nay", 1), ("7 ngày qua", 7), ("30 ngày qua", 30),
                           ("Tất cả thời gian", None)):
            menu.addAction(name, lambda checked=False, d=days: self.preset(d))
        menu.addSeparator()
        menu.addAction("Chọn khoảng ngày…", self.custom)
        self.setMenu(menu)
        self.preset(7)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        mid = self.height() // 2
        icon("calendar").paint(p, 12, mid - 9, 18, 18)
        left = 40
        available = self.width() - left - 32
        font = self.font()
        if p.fontMetrics().horizontalAdvance(self.caption) > available:
            available += 22
        else:
            icon("down").paint(p, self.width() - 28, mid - 8, 16, 16)
        while font.pixelSize() > 11 and QFontMetrics(font).horizontalAdvance(self.caption) > available:
            font.setPixelSize(font.pixelSize() - 1)
        p.setFont(font)
        p.drawText(QRect(left, 0, available, self.height()), Qt.AlignVCenter, self.caption)

    def preset(self, days):
        self.days = days
        today = date.today()
        self.set_range(today - timedelta(days=days - 1) if days else None, today if days else None)

    def set_range(self, start, end):
        self.start, self.end = start, end
        text = f"{start:%d/%m/%Y} – {end:%d/%m/%Y}" if start else "Tất cả thời gian"
        self.caption = text
        self.setAccessibleDescription(text)
        self.setToolTip(text)
        self.update()
        self.changed.emit()

    def custom(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Chọn khoảng ngày")
        form = QFormLayout(dialog)
        start = QDateEdit(self.start or date.today())
        end = QDateEdit(self.end or date.today())
        for title, editor in (("Từ ngày", start), ("Đến ngày", end)):
            editor.setCalendarPopup(True)
            editor.setDisplayFormat("dd/MM/yyyy")
            editor.setMinimumWidth(195)
            editor.setMaximumDate(QDate(9999, 12, 30))
            form.addRow(title, editor)
        start.dateChanged.connect(end.setMinimumDate)
        end.setMinimumDate(start.date())
        cancel = button("Hủy")
        apply = button("Áp dụng", "primary")
        apply.setDefault(True)
        form.addRow(cancel, apply)
        cancel.clicked.connect(dialog.reject)
        apply.clicked.connect(dialog.accept)
        if dialog.exec():
            self.days = None
            self.set_range(start.date().toPython(), end.date().toPython())
        dialog.deleteLater()

    def bounds(self):
        if not self.start:
            return None, None
        return self.start.isoformat(), (self.end + timedelta(days=1)).isoformat()


class EventFilters(QHBoxLayout):
    def __init__(self, behaviors):
        super().__init__()
        self.setSpacing(15)
        self.period = DateRange()
        self.behavior = Combo("Tất cả hành vi", [(LABELS.get(k, k), k) for k in behaviors])
        self.source = Combo("Tất cả nguồn", [("Webcam", "Camera"), ("Video", "Video")])
        self.addWidget(self.period, 15)
        self.addWidget(self.behavior, 13)
        self.addWidget(self.source, 11)

    def values(self):
        return (*self.period.bounds(), self.behavior.currentData(), self.source.currentData())

    def description(self):
        return " · ".join((self.period.caption, self.behavior.currentText(), self.source.currentText()))


class EventTable(QTableWidget):
    def __init__(self, store, lookup=False):
        super().__init__()
        self.store = store
        self.lookup = lookup
        self.rows = []
        if lookup:
            headers = ("Minh chứng", "Thời gian", "Hành vi", "Nguồn", "Duy trì", "Clip", "Telegram")
            self.weights = (14, 21, 24, 12, 10, 8, 11)
        else:
            self.setObjectName("history")
            headers = ("Thời gian", "Hành vi", "Nguồn", "Có clip", "Telegram", "")
            self.weights = (22, 29, 18, 13, 15, 3)
        self.setColumnCount(len(headers))
        self.setHorizontalHeaderLabels(headers)
        self.verticalHeader().hide()
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Fixed)
        self.horizontalHeader().setMinimumSectionSize(14)
        self.verticalHeader().setMinimumSectionSize(16)
        self.setEditTriggers(QTableWidget.NoEditTriggers)
        self.setSelectionBehavior(QTableWidget.SelectRows)
        self.setSelectionMode(QTableWidget.SingleSelection)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setShowGrid(False)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(60)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
        for col in range(len(headers)):
            self.horizontalHeaderItem(col).setTextAlignment(self.alignment(col))
        self.cellClicked.connect(self.open_event)
        self.empty = label("Không có sự kiện trong khoảng đã chọn.", "muted")
        self.empty.setParent(self.viewport())
        self.empty.setAlignment(Qt.AlignCenter)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.open_event(self.currentRow(), self.currentColumn())
        else:
            super().keyPressEvent(event)

    def alignment(self, col):
        if (self.lookup and col in (0, 4, 5, 6)) or (not self.lookup and col == 5):
            return Qt.AlignCenter
        return Qt.AlignVCenter | Qt.AlignLeft

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit()

    def fit(self):
        width = self.viewport().width()
        for col, weight in enumerate(self.weights):
            self.setColumnWidth(col, width * weight // 100)
        height = self.viewport().height()
        self.empty.setGeometry(self.viewport().rect())
        if self.lookup:
            self.verticalHeader().setDefaultSectionSize(max(52, height // 5))
            w = max(50, min(self.columnWidth(0) - 18, (height // 5 - 14) * 2))
            for index, row in enumerate(self.rows):
                container = self.cellWidget(index, 0)
                if container and container.property("thumbWidth") == w:
                    continue
                holder = self.center(index, 0, thumbnail(self.store, row, w, w // 2))
                holder.setProperty("thumbWidth", w)
        else:
            self.verticalHeader().setDefaultSectionSize(max(24, min(38, height // 5)))

    def center(self, index, col, widget):
        holder = QWidget()
        holder.setAttribute(Qt.WA_TransparentForMouseEvents)
        layout = QHBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(widget, 0, Qt.AlignCenter)
        self.setCellWidget(index, col, holder)
        return holder

    def populate(self, rows):
        self.setRowCount(0)
        self.rows = rows
        self.empty.setVisible(not rows)
        self.setRowCount(len(rows))
        for index, row in enumerate(rows):
            time = datetime.fromisoformat(row["occurred_at"]).strftime("%d/%m/%Y %H:%M:%S")
            name = LABELS.get(row["kind"], row["kind"])
            source = "Webcam" if row["source"] == "Camera" else row["source"]
            telegram = row["telegram"]
            if self.lookup:
                duration = f'{row["duration"]:.1f} s'.replace(".", ",")
                values = ("", time, name, source, duration, "" if row["clip"] else "—",
                          "" if telegram == "Đã gửi" else telegram)
                if row["clip"]:
                    self.center(index, 5, symbol("play", 23))
                if telegram == "Đã gửi":
                    self.center(index, 6, symbol("sent", 23))
            else:
                values = (time, name, source, "Có" if row["clip"] else "Không", telegram, "")
                self.center(index, 5, symbol("right", 14, MUTED))
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setTextAlignment(self.alignment(col))
                tip = value or name
                if self.lookup and col == 6:
                    tip = telegram
                if self.lookup and col == 5 and row["clip"]:
                    tip = "Phát clip minh chứng"
                item.setToolTip(tip)
                self.setItem(index, col, item)
        self.fit()

    def open_event(self, index, col):
        if 0 <= index < len(self.rows):
            row = self.store.get(self.rows[index]["id"])
            if row:
                EventDetailDialog.open_for(row, self.store, self, clip=self.lookup and col == 5)
