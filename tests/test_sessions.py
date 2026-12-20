import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from time import monotonic, sleep
from app.monitoring.source_worker import SourceWorker
from app.storage.event_store import EventStore
from app.config import load_settings

import numpy as np
from PIL import ImageFont

from app.monitoring.detector import DriverDetector, Detection
from app.monitoring.performance import SessionMetrics
from training.score_events import score


class SessionTests(unittest.TestCase):
    def test_stop_releases_capture_and_allows_restart(self):
        def wait_for(condition):
            deadline = monotonic() + 5
            while not condition() and monotonic() < deadline:
                sleep(.005)
            self.assertTrue(condition())

        with TemporaryDirectory() as root, patch("app.monitoring.detector.DriverDetector") as factory, \
                patch("app.monitoring.source_worker.TelegramNotifier") as notifier, \
                patch("app.monitoring.source_worker.cv2.VideoCapture") as capture:
            settings = load_settings()
            factory.return_value.settings = settings
            factory.return_value.model.provider = "test"
            worker = SourceWorker(settings, EventStore(root))
            worker.open_face_analysis = Mock(return_value=(None, ""))
            cap = capture.return_value
            cap.get.return_value = 30
            def read():
                sleep(.006)
                return True, np.zeros((80, 80, 3), dtype=np.uint8)
            cap.read.side_effect = read
            worker.start()
            try:
                for i in range(10):
                    wait_for(lambda: worker.status.startswith("●"))
                    worker.choose_source(None)
                    wait_for(lambda: worker.status == "Đã dừng")
                    self.assertEqual(cap.release.call_count, i + 1)
                    self.assertIsNone(worker.read_preview()[0])
                    if i < 9:
                        worker.choose_source(0)
                notifier.return_value.submit.assert_not_called()
            finally:
                worker.request_stop()
                worker.join(5)
            self.assertFalse(worker.is_alive())

    def test_activity_box_survives_landmarks(self):
        d = DriverDetector.__new__(DriverDetector)
        d.settings = {"confidence": .25, "event_confidence": {}}
        d.font = ImageFont.load_default(size=16)
        image = np.zeros((180, 320, 3), dtype=np.uint8)
        for kind in ("PhoneUse", "Eating", "Smoking", "Drinking"):
            box = Detection(kind, .91, (10, 45, 120, 135))
            signals, output = d.render(image, [box], True)
            self.assertEqual(signals[kind], .91)
            self.assertTrue(output[135, 60].any())
            self.assertTrue(output[24:43].any())
            self.assertFalse(image.any())

    def test_session_rates(self):
        with TemporaryDirectory() as root, patch("app.monitoring.performance.monotonic",
                                                side_effect=[0, .5, 1, 1]):
            m = SessionMetrics("Camera", 640)
            m.record((480, 640), False, 1)
            m.record((480, 640), True, 1)
            m.save(Path(root), "cpu")
            with (Path(root) / f"{m.name}.csv").open(encoding="utf-8-sig") as f:
                row = next(csv.DictReader(f))
            self.assertEqual(float(row["processed_fps"]), 2)
            self.assertEqual(float(row["yolo_per_s"]), 1)
            self.assertEqual(float(row["ui_fps"]), 0)

    def test_duplicate_missed_and_false(self):
        events = [dict(kind="PhoneUse", confirmed_s=t) for t in (2, 3, 4)]
        labels = [dict(kind="PhoneUse", start_s=t, end_s=t+2) for t in (2, 6)]
        result = score(events, labels, 10)
        for field in ("correct", "duplicate", "missed", "false_alerts"):
            self.assertEqual(result[field], 1)
        self.assertEqual(score(events, [], 3600)["false_per_hour"], 3)
        with self.assertRaises(ValueError):
            score(events, labels, 5)
