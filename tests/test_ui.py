import os
import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication

from app.__main__ import show_splash
from app.config import load_settings
from app.storage.event_store import EventStore
from app.ui.event_detail_dialog import EventDetailDialog
from app.ui.main_window import MainWindow


class InterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = EventStore(temp.name)
        self.today = date.today()
        for i in range(12):
            day = self.today - timedelta(days=i // 6)
            self.store.add({
                "id": str(i), "occurred_at": f"{day}T10:00:{i:02}+07:00",
                "kind": "Yawning" if i % 2 == 0 else "PhoneUse",
                "source": "Camera" if i < 6 else "Video",
                "position": None if i < 6 else 23.5, "duration": 2.0,
                "confidence": None, "photo": None, "clip": None,
                "telegram": "Đã gửi" if i < 3 else "Chưa cấu hình",
            })
        worker = Mock()
        worker.is_alive.return_value = False
        worker.take_sound_alert.return_value = False
        worker.read_preview.return_value = (None, "Đang mở nguồn…", False, (None, None))
        self.window = MainWindow(worker, self.store, load_settings())
        self.window.show()
        self.addCleanup(self.window.deleteLater)
        self.addCleanup(self.window.close)
        self.addCleanup(self.window.data_timer.stop)
        self.addCleanup(self.window.preview_timer.stop)
        self.app.processEvents()

    def test_stop_restart_and_live_metrics(self):
        page = self.window.monitor
        page.worker.details = "EAR 0.24   MAR 0.10"
        page.technical.click()
        self.assertEqual(page.info.text(), page.worker.details)
        page.session_button.click()
        page.worker.choose_source.assert_called_once_with(None)
        page.worker.read_preview.return_value = (None, "Đã dừng", True, (None, None))
        page.refresh_frame()
        self.assertTrue(page.preview.image.isNull())
        self.assertEqual(page.session_button.text(), "Bắt đầu")
        page.session_button.click()
        page.worker.choose_source.assert_called_with(page.camera)

    def test_window_icon_has_small_and_large_sizes(self):
        sizes = {s.width() for s in self.window.windowIcon().availableSizes()}
        self.assertTrue({16, 32, 48, 256}.issubset(sizes))

    def test_optional_splash_preserves_aspect_ratio(self):
        with TemporaryDirectory() as folder, patch("app.__main__.APP_DIR", Path(folder)), \
                patch("app.__main__.ROOT", Path(folder)):
            self.assertIsNone(show_splash(self.app))
            assets = Path(folder) / "assets"
            assets.mkdir()
            sample = QPixmap(900, 450)
            sample.fill(Qt.white)
            self.assertTrue(sample.save(str(assets / "GiamSatTaiXe.png")))
            splash = show_splash(self.app)
            self.assertTrue(splash.isVisible())
            self.assertAlmostEqual(splash.width() / splash.height(), 2, places=1)
            splash.finish(self.window)
            self.assertFalse(splash.isVisible())

    def test_pagination_filters_and_reset(self):
        self.window.tabs.button(2).click()
        page = self.window.search
        self.assertEqual(len(page.rows), 12)
        self.assertEqual(page.table.rowCount(), 5)
        page.show_page(3)
        self.assertEqual(page.table.rowCount(), 2)
        page.filters.period.menu().actions()[0].trigger()
        page.telegram.setCurrentIndex(page.telegram.findData("Đã gửi"))
        page.search()
        self.assertEqual(page.page, 1)
        self.assertEqual(len(page.rows), 3)
        page.filters.source.setCurrentIndex(page.filters.source.findData("Video"))
        page.search()
        self.assertEqual(page.table.rowCount(), 0)
        page.reset()
        self.assertEqual(len(page.rows), 12)

    def test_open_filtered_events_and_show_details(self):
        self.window.monitor.search_requested.emit("Yawning")
        page = self.window.search
        self.assertEqual(self.window.pages.currentIndex(), 2)
        self.assertEqual(len(page.rows), 6)
        with patch.object(EventDetailDialog, "open_for") as show:
            page.table.open_event(0, 5)
            self.assertEqual(show.call_args.args[0]["id"], "4")
            self.assertTrue(show.call_args.kwargs["clip"])
        QTimer.singleShot(30, lambda: QApplication.activeModalWidget().reject())
        page.table.open_event(0, 0)

    def test_day_bounds_summary_and_refresh(self):
        self.window.navigate(1)
        dashboard = self.window.dashboard
        period = dashboard.filters.period
        period.preset(1)
        self.assertEqual([w.text() for w in dashboard.summary.values], ["6", "6", "0", "3"])
        self.assertEqual(period.bounds(), (str(self.today), str(self.today + timedelta(days=1))))
        self.store.set_telegram("5", "Đã gửi")
        dashboard.refresh()
        self.assertEqual(dashboard.summary.values[-1].text(), "4")
        QTimer.singleShot(30, lambda: QApplication.activeModalWidget().accept())
        period.custom()
        self.assertEqual(len(dashboard.rows), 6)
        period.preset(7)
        self.assertEqual(len(dashboard.daily.data), 7)
        self.assertEqual([v for _, v in dashboard.daily.data], [0, 0, 0, 0, 0, 6, 6])

    def test_fullscreen_and_missing_media(self):
        view = self.window.monitor.preview
        parent = view.parentWidget()
        QTimer.singleShot(30, lambda: view.fullscreen.reject())
        view.toggle_fullscreen()
        self.assertIs(view.parentWidget(), parent)
        self.assertTrue(view.isVisible())
        dialog = EventDetailDialog(self.store.get("6"), self.store, self.window)
        self.assertFalse(dialog.clip_tab.isEnabled())
        self.assertTrue(dialog.view.image.isNull())
        dialog.deleteLater()
