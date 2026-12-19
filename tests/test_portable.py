import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import numpy as np

from app import config
from app.monitoring.onnx_detector import CPU, GPU, OnnxDetector, decode_predictions
from app.monitoring.source_worker import SourceWorker
from app.monitoring.live_detector import LiveDetector
from concurrent.futures import Future


class PortableTests(unittest.TestCase):
    def test_live_yolo_is_bounded_and_results_expire(self):
        detector = Mock()
        detector.render.side_effect = lambda frame, boxes, overlay: boxes
        live = LiveDetector(detector)
        self.addCleanup(live.close)
        frame = np.zeros((16, 16, 3), np.uint8)
        job, next_job = Future(), Future()
        with patch.object(live.pool, "submit", side_effect=[job, next_job]) as submit, \
                patch("app.monitoring.live_detector.monotonic") as clock:
            clock.return_value = 0
            for _ in range(20):
                self.assertEqual(live.predict(frame), [])
            self.assertEqual(submit.call_count, 1)
            job.set_result(["PhoneUse"])
            clock.return_value = .1
            self.assertEqual(live.predict(frame), ["PhoneUse"])
            clock.return_value = .4
            self.assertEqual(live.predict(frame), [])

    def test_live_reset_discards_pending_work(self):
        detector = Mock()
        detector.render.side_effect = lambda frame, boxes, overlay: boxes
        live = LiveDetector(detector)
        self.addCleanup(live.close)
        job = Future()
        frame = np.zeros((16, 16, 3), np.uint8)
        with patch.object(live.pool, "submit", side_effect=[job, Future()]):
            live.predict(frame)
            live.reset()
            job.set_result(["PhoneUse"])
            self.assertEqual(live.predict(frame), [])

    def test_new_config_is_created_without_overwriting_user_changes(self):
        with TemporaryDirectory() as temp, patch.object(config, "APP_DIR", Path(temp)), \
                patch.object(config, "FROZEN", True):
            config.initialize_user_config()
            location = Path(temp) / "config"
            self.assertTrue((location / "telegram.env.example").is_file())
            self.assertFalse((location / "telegram.env").exists())
            (location / "monitoring.json").write_text(json.dumps({"device": "cpu"}))
            config.initialize_user_config()
            settings = config.load_settings(Path(temp))
            self.assertEqual(settings["device"], "cpu")
            self.assertEqual(settings["image_size"], 640)

    def test_nms_only_removes_duplicates_of_the_same_class(self):
        rows = np.array([
            [20, 30, 20, 30, .98, .01],
            [21, 31, 20, 30, .85, .02],
            [20, 30, 20, 30, .01, .96],
            [40, 50, 10, 10, .02, .03],
        ], dtype=np.float32)
        boxes = decode_predictions(rows.T[None], ["PhoneUse", "Seatbelt"], .25, .45)
        self.assertEqual([b[0] for b in boxes], ["PhoneUse", "Seatbelt"])
        self.assertEqual(boxes[0][2], [10, 15, 30, 45])
        self.assertFalse(decode_predictions(rows.T[None], ["A", "B"], .99, .45))

    def test_inference_retries_on_cpu_after_gpu_error(self):
        session = Mock()
        session.run.side_effect = RuntimeError("GPU unavailable")
        cpu = Mock()
        cpu.run.return_value = [np.zeros((1, 5, 1), dtype=np.float32)]
        detector = OnnxDetector.__new__(OnnxDetector)
        detector.labels = ["Seatbelt"]
        detector.settings = config.load_settings()
        detector.input_name = "images"
        detector.session, detector.provider = session, GPU

        def fallback(providers):
            self.assertEqual(providers, [CPU])
            detector.session, detector.provider = cpu, CPU

        image = np.full((16, 16, 3), [40, 80, 120], np.uint8)
        with patch.object(detector, "open_session", side_effect=fallback) as switch, \
                self.assertLogs("app.monitoring.onnx_detector", level="WARNING"):
            self.assertEqual(detector.predict(image), [])
            self.assertEqual(detector.predict(image), [])
        switch.assert_called_once()
        self.assertEqual(cpu.run.call_count, 2)
        tensor = cpu.run.call_args.args[1]["images"]
        np.testing.assert_allclose(tensor[0, :, 0, 0], np.array([120, 80, 40]) / 255)

    def test_first_frame_cannot_overwrite_source_reset(self):
        worker = SourceWorker(config.load_settings(), Mock())
        frame = np.zeros((12, 12, 3), dtype=np.uint8)
        worker.publish(None, "Đang mở nguồn", clear=True)
        worker.publish(frame, "Video", states=("Alert", "unknown"))
        preview, status, clear, states = worker.read_preview()
        self.assertIs(preview, frame)
        self.assertTrue(clear)
        self.assertEqual(states, ("Alert", "unknown"))
        self.assertFalse(worker.read_preview()[2])

    def test_video_without_frames_reports_an_error_and_releases_capture(self):
        worker = SourceWorker(config.load_settings(), Mock())
        capture = Mock()
        capture.get.return_value = 30
        capture.read.return_value = (False, None)
        with patch("app.monitoring.source_worker.cv2.VideoCapture", return_value=capture), \
                patch.object(worker, "open_face_analysis", return_value=(None, "")):
            with self.assertRaisesRegex(ValueError, "khung hình"):
                worker.process_source("broken.mp4", Mock(), Mock())
        capture.release.assert_called_once()
