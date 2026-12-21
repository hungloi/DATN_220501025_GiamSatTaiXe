import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLineEdit

from app.alerts.telegram_notifier import TelegramNotifier
from app.config import (
    default_settings, load_settings, save_settings, save_telegram_credentials,
    telegram_credentials, validate_settings,
)
from app.storage.event_store import EventStore
from app.ui.settings_page import SettingsPage


class SettingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_save_and_load_settings_and_telegram_credentials(self):
        with TemporaryDirectory() as temp:
            base = Path(temp)
            data = default_settings()
            data["ear"] = 0.22
            data["telegram_for_videos"] = True
            data["confirm_seconds"]["PhoneUse"] = 2.5
            save_settings(data, base)
            loaded = load_settings(base)
            self.assertEqual(loaded["ear"], 0.22)
            self.assertTrue(loaded["telegram_for_videos"])
            self.assertEqual(loaded["confirm_seconds"]["PhoneUse"], 2.5)

            save_telegram_credentials("123:abc", "999", base)
            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop("TELEGRAM_BOT_TOKEN", None)
                os.environ.pop("TELEGRAM_CHAT_ID", None)
                self.assertEqual(telegram_credentials(base), ("123:abc", "999"))

    def test_migrate_only_old_defaults(self):
        with TemporaryDirectory() as temp:
            base = Path(temp)
            data = default_settings()
            del data["profile_version"]
            data["mar"] = .55
            data["event_confidence"].update(PhoneUse=.5, Smoking=.63)
            save_settings(data, base)
            loaded = load_settings(base)
            self.assertEqual(loaded["mar"], .36)
            self.assertEqual(loaded["event_confidence"]["PhoneUse"], .3)
            self.assertEqual(loaded["event_confidence"]["Smoking"], .63)

    def test_version_two_preserves_custom_mouth_threshold(self):
        with TemporaryDirectory() as temp:
            for old, expected in ((.40, .36), (.45, .45)):
                save_settings(dict(default_settings(), profile_version=2, mar=old), Path(temp))
                loaded = load_settings(Path(temp))
                self.assertEqual(loaded["profile_version"], 3)
                self.assertEqual(loaded["mar"], expected)

    def test_validate_settings_rejects_bad_values(self):
        bad = default_settings()
        bad["ear"] = 0
        with self.assertRaises(ValueError):
            validate_settings(bad)
        bad = default_settings()
        bad["head_turn_count"] = 1
        with self.assertRaises(ValueError):
            validate_settings(bad)
        bad = default_settings()
        bad["confirm_seconds"]["Yawning"] = -1
        with self.assertRaises(ValueError):
            validate_settings(bad)

    def test_notifier_reconfigures_live(self):
        with TemporaryDirectory() as temp:
            store = EventStore(temp)
            with patch("app.alerts.telegram_notifier.telegram_credentials", return_value=(None, None)):
                notifier = TelegramNotifier(store, allow_video=False)
            self.addCleanup(notifier.close)
            self.assertEqual(notifier.initial_status("Camera"), "Chưa cấu hình")
            self.assertEqual(notifier.initial_status("Video"), "Tắt cho video")
            notifier.configure("tok", "chat", allow_video=True)
            self.assertEqual(notifier.initial_status("Camera"), "Chờ gửi")
            self.assertEqual(notifier.initial_status("Video"), "Chờ gửi")

    def test_settings_page_saves_and_toggles_token_visibility(self):
        with TemporaryDirectory() as temp:
            base = Path(temp)
            worker = Mock()
            page = SettingsPage(default_settings(), worker, directory=base)
            self.addCleanup(page.deleteLater)
            self.assertEqual(page.token_input.echoMode(), QLineEdit.Password)
            page.toggle_token()
            self.assertEqual(page.token_input.echoMode(), QLineEdit.Normal)
            page.token_input.setText("999:token")
            page.chat_input.setText("555")
            page.video_switch.setChecked(True)
            page.ear_box.setValue(0.24)
            page.save()
            self.assertTrue((base / "config" / "telegram.env").is_file())
            saved = load_settings(base)
            self.assertEqual(saved["ear"], 0.24)
            self.assertTrue(saved["telegram_for_videos"])
            worker.update_settings.assert_called_once()
            self.assertEqual(worker.update_settings.call_args.args[1:], ("999:token", "555"))
