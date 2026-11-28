from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QMainWindow, QStackedWidget

from app.config import ROOT
from app.ui.dashboard_page import DashboardPage
from app.ui.monitoring_page import MonitoringPage


class MainWindow(QMainWindow):
    def __init__(self, worker, store, settings):
        super().__init__()
        self.worker = worker
        self.setWindowTitle("Giám sát tài xế")
        self.resize(1250, 780)
        self.setMinimumSize(960, 620)
        self.setStyleSheet(PathTheme.read())

        self.pages = QStackedWidget()
        self.monitor = MonitoringPage(worker, store, settings["camera"])
        self.dashboard = DashboardPage(store, settings["confirm_seconds"])
        self.pages.addWidget(self.monitor)
        self.pages.addWidget(self.dashboard)
        self.setCentralWidget(self.pages)

        self.monitor.dashboard_requested.connect(self.open_dashboard)
        self.dashboard.monitor_requested.connect(self.open_monitor)

        self.preview_timer = QTimer(self)
        self.preview_timer.timeout.connect(self.monitor.refresh_frame)
        self.preview_timer.start(40)

        self.data_timer = QTimer(self)
        self.data_timer.timeout.connect(self.refresh_data)
        self.data_timer.start(1200)
        self.refresh_data()

    def open_dashboard(self):
        self.pages.setCurrentWidget(self.dashboard)
        self.refresh_data()

    def open_monitor(self):
        self.pages.setCurrentWidget(self.monitor)
        self.refresh_data()

    def refresh_data(self):
        if self.pages.currentWidget() is self.monitor:
            self.monitor.refresh_events()
        else:
            self.dashboard.refresh()

    def closeEvent(self, event):
        self.worker.request_stop()
        if self.worker.is_alive():
            self.monitor.status.setText("Đang đóng nguồn và lưu minh chứng…")
            event.ignore()
            QTimer.singleShot(150, self.close)
            return
        event.accept()


class PathTheme:
    @staticmethod
    def read():
        path = ROOT / "app" / "ui" / "theme.qss"
        return path.read_text(encoding="utf-8-sig")