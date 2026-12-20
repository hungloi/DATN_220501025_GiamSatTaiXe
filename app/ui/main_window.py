import re
from datetime import datetime

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QButtonGroup, QHBoxLayout, QMainWindow, QStackedWidget, QVBoxLayout, QWidget,
)

from app.config import ROOT
from app.ui.dashboard_page import DashboardPage
from app.ui.monitoring_page import MonitoringPage
from app.ui.search_page import SearchPage
from app.ui.settings_page import SettingsPage
from app.ui.widgets import button, divider, icon, label, panel, symbol


class MainWindow(QMainWindow):
    def __init__(self, worker, store, settings):
        super().__init__()
        self.worker = worker
        self.setWindowTitle("Giám sát tài xế — Trịnh Hưng Lợi")
        self.setWindowIcon(icon("logo"))
        self.setMinimumSize(960, 600)
        screen = self.screen().availableGeometry()
        self.resize(min(1360, screen.width() - 36), min(780, screen.height() - 55))
        self.theme = (ROOT / "app/ui/theme.qss").read_text(encoding="utf-8-sig")
        self.scale = None
        self.apply_theme()

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.build_navigation())
        self.pages = QStackedWidget()
        layout.addWidget(self.pages, 1)
        self.monitor = MonitoringPage(worker, store, settings["camera"])
        self.dashboard = DashboardPage(store, settings["confirm_seconds"])
        self.search = SearchPage(store, settings["confirm_seconds"])
        self.settings_page = SettingsPage(settings, worker)
        for page in (self.monitor, self.dashboard, self.search, self.settings_page):
            self.pages.addWidget(page)
        self.tabs.idClicked.connect(self.navigate)
        self.monitor.search_requested.connect(self.open_search)
        self.settings_page.settings_saved.connect(self.on_settings_saved)

        self.preview_timer = QTimer(self)
        self.preview_timer.timeout.connect(self.monitor.refresh_frame)
        self.preview_timer.setTimerType(Qt.PreciseTimer)
        self.preview_timer.start(10)
        self.data_timer = QTimer(self)
        self.data_timer.timeout.connect(self.refresh_data)
        self.data_timer.start(1000)
        self.refresh_data()

    def build_navigation(self):
        bar = panel("topbar")
        nav = QHBoxLayout(bar)
        nav.setContentsMargins(30, 0, 30, 0)
        nav.setSpacing(12)
        nav.addWidget(symbol("logo", 34))
        nav.addWidget(label("Giám sát tài xế", "brand"))
        nav.addStretch(3)
        nav.addWidget(divider(True), 0, Qt.AlignVCenter)
        nav.addStretch(2)
        self.tabs = QButtonGroup(self)
        for index, (title, image) in enumerate((
            ("Giám sát", "camera"), ("Thống kê", "stats"),
            ("Tra cứu", "search"), ("Cài đặt", "settings"),
        )):
            tab = button(" " + title, "nav", image, size=22)
            tab.setCheckable(True)
            tab.setChecked(index == 0)
            self.tabs.addButton(tab, index)
            nav.addWidget(tab)
        nav.addStretch(3)
        nav.addWidget(divider(True), 0, Qt.AlignVCenter)
        nav.addStretch(2)
        self.clock = label("", "clock")
        self.date = label("", "date")
        nav.addWidget(self.clock)
        nav.addWidget(divider(True), 0, Qt.AlignVCenter)
        nav.addWidget(self.date)
        return bar

    def apply_theme(self):
        scale = round(min(1.35, max(0.88, min(self.width() / 1280, self.height() / 720))), 1)
        if self.scale != scale:
            self.scale = scale
            self.setStyleSheet(re.sub(
                r"(\d+)px", lambda m: f"{round(int(m[1]) * scale)}px", self.theme,
            ))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.apply_theme()

    def navigate(self, index):
        self.tabs.button(index).setChecked(True)
        self.pages.setCurrentIndex(index)
        self.refresh_data()

    def open_search(self, kind):
        self.search.reset(kind)
        self.navigate(2)

    def on_settings_saved(self, settings):
        self.monitor.camera = settings["camera"]

    def refresh_data(self):
        now = datetime.now()
        weekday = ("Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật")
        self.clock.setText(now.strftime("%H:%M:%S"))
        self.date.setText(f"{weekday[now.weekday()]}, {now:%d/%m/%Y}")
        self.pages.currentWidget().refresh()

    def closeEvent(self, event):
        self.worker.request_stop()
        if self.worker.is_alive():
            self.preview_timer.stop()
            self.monitor.status.setText("Đang đóng nguồn và lưu minh chứng…")
            event.ignore()
            QTimer.singleShot(150, self.close)
            return
        event.accept()
