from math import ceil

from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from app.ui.event_widgets import EventFilters, EventTable
from app.ui.widgets import Combo, button, label, panel


class SearchPage(QWidget):
    PAGE_SIZE = 5

    def __init__(self, store, behaviors):
        super().__init__()
        self.store = store
        self.page = 1
        self.rows = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 29, 30, 26)
        layout.setSpacing(21)
        layout.addWidget(label("Tra cứu sự kiện", "title"))
        self.filters = EventFilters(behaviors)
        statuses = ("Đã gửi", "Chờ gửi", "Gửi lỗi", "Chưa cấu hình", "Tắt cho video")
        self.telegram = Combo("Telegram", [(s, s) for s in statuses])
        self.filters.addWidget(self.telegram, 10)
        search = button(" Tìm kiếm", "primary", "search")
        search.clicked.connect(self.search)
        reset = button("Đặt lại")
        reset.clicked.connect(lambda: self.reset())
        self.filters.addWidget(search)
        self.filters.addWidget(reset)
        layout.addLayout(self.filters)
        card = panel()
        content = QVBoxLayout(card)
        content.setContentsMargins(12, 1, 12, 6)
        self.table = EventTable(store, lookup=True)
        content.addWidget(self.table)
        layout.addWidget(card, 1)
        footer = QHBoxLayout()
        self.caption = label("", "secondary")
        footer.addWidget(self.caption)
        footer.addStretch()
        self.pages = QHBoxLayout()
        self.pages.setSpacing(9)
        footer.addLayout(self.pages)
        layout.addLayout(footer)
        self.filters.period.preset(None)
        self.criteria = self.filters.values()
        self.status = None

    def reset(self, kind=None):
        self.filters.period.preset(None)
        self.filters.behavior.setCurrentIndex(max(0, self.filters.behavior.findData(kind)))
        self.filters.source.setCurrentIndex(0)
        self.telegram.setCurrentIndex(0)
        self.search()

    def search(self):
        self.criteria = self.filters.values()
        self.status = self.telegram.currentData()
        self.page = 1
        self.rows = None
        self.refresh()

    def refresh(self):
        rows = self.store.query(*self.criteria)
        if self.status:
            rows = [row for row in rows if row["telegram"] == self.status]
        if self.rows != rows:
            self.rows = rows
            self.show_page(self.page)

    def show_page(self, page):
        count = len(self.rows)
        total = max(1, ceil(count / self.PAGE_SIZE))
        self.page = max(1, min(page, total))
        start = (self.page - 1) * self.PAGE_SIZE
        stop = min(count, start + self.PAGE_SIZE)
        self.table.populate(self.rows[start:stop])
        self.caption.setText(
            f"Hiển thị {start + 1} – {stop} trong tổng số {count} sự kiện" if count else "0 sự kiện"
        )
        while self.pages.count():
            self.pages.takeAt(0).widget().deleteLater()
        self.add_page(self.page - 1, "left", self.page > 1)
        first = max(2, min(self.page - 1, total - 4))
        visible = sorted({1, total, *range(first, min(first + 4, total))})
        last = 0
        for number in visible:
            if number > last + 1:
                self.pages.addWidget(label(" … "))
            self.add_page(number)
            last = number
        self.add_page(self.page + 1, "right", self.page < total)

    def add_page(self, number, arrow=None, enabled=True):
        item = button("" if arrow else str(number), "page", arrow, size=17)
        item.setEnabled(enabled)
        item.setCheckable(not arrow)
        item.setChecked(not arrow and number == self.page)
        if arrow:
            item.setAccessibleName("Trang trước" if arrow == "left" else "Trang sau")
        item.clicked.connect(lambda: self.show_page(number))
        self.pages.addWidget(item)
