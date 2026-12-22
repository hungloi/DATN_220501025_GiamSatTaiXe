import logging
from datetime import datetime
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Event, Lock, Thread
from time import monotonic
from uuid import uuid4

import cv2
import numpy as np

from app.alerts.telegram_notifier import TelegramNotifier
from app.config import LABELS, MODEL_FILE
from app.monitoring.attention_tracker import AttentionTracker
from app.monitoring.event_processor import EventProcessor
from app.monitoring.evidence_recorder import EvidenceRecorder
from app.monitoring.face_analysis import FaceAnalysis
from app.monitoring.live_detector import LiveDetector
from app.monitoring.seatbelt import BeltTracker
from app.monitoring.performance import SessionMetrics

LOGGER = logging.getLogger(__name__)
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


class SourceWorker(Thread):
    def __init__(self, settings, store):
        super().__init__(name="driver-monitoring", daemon=True)
        self.settings = settings
        self.store = store
        self.commands = SimpleQueue()
        self.stopping = Event()
        self.model_ready = Event()
        self.lock = Lock()

        self.metrics = None
        self.details = ''
        self.frame = None
        self.yolo_fps = 0.0
        self.status = "Đang nạp mô hình…"
        self.clear_preview = False
        self.preview_states = (None, None)
        self.sound_pending = False
        self.notifier = None
        self._pending_telegram = None

    def update_settings(self, settings, token, chat_id):
        with self.lock:
            self.settings = settings
            self._pending_telegram = (token, chat_id, settings["telegram_for_videos"])
            notifier = self.notifier
        if notifier is not None:
            notifier.configure(token, chat_id, settings["telegram_for_videos"])

    def choose_source(self, source):
        with self.lock:
            self.sound_pending = False
            self.commands.put(source)

    def request_stop(self):
        self.stopping.set()

    def publish(self, frame, status, clear=False, states=(None, None)):
        with self.lock:
            if frame is not None or clear:
                self.frame = frame
            self.status = status
            # A fast first frame may arrive before the UI polls the source change.
            self.clear_preview = self.clear_preview or clear
            self.preview_states = states

    def read_preview(self):
        with self.lock:
            frame, clear = self.frame, self.clear_preview
            if frame is not None and self.metrics is not None:
                self.metrics.delivered += 1
            self.frame = None
            self.clear_preview = False
            return frame, self.status, clear, self.preview_states

    def take_sound_alert(self):
        with self.lock:
            pending = self.sound_pending
            self.sound_pending = False
            return pending

    def run(self):
        try:
            # Load the inference backend off the UI thread.
            from app.monitoring.detector import DriverDetector

            detector = DriverDetector(MODEL_FILE, self.settings)
            notifier = TelegramNotifier(
                self.store, self.settings["telegram_for_videos"],
            )
            with self.lock:
                self.notifier = notifier
                if self._pending_telegram is not None:
                    notifier.configure(*self._pending_telegram)
        except Exception as error:
            LOGGER.exception("Không khởi tạo được ứng dụng")
            self.publish(None, f"Không nạp được mô hình nhận diện: {error}", clear=True)
            return
        finally:
            self.model_ready.set()

        source = self.settings["camera"]
        try:
            while not self.stopping.is_set():
                if source is not None:
                    try:
                        settings = self.settings
                        if detector.settings is not settings:
                            detector = DriverDetector(MODEL_FILE, settings)
                        self.process_source(source, detector, notifier)
                    except Exception as error:
                        LOGGER.exception("Không xử lý được nguồn hình ảnh")
                        self.publish(None, f"Lỗi nguồn hình ảnh: {error}", clear=True)
                    source = None

                try:
                    source = self.commands.get(timeout=0.15)
                except Empty:
                    continue
                while not self.commands.empty():
                    source = self.commands.get_nowait()
                if source is None:
                    self.yolo_fps = 0.0
                    self.details = ""
                    self.publish(None, "Đã dừng", clear=True)
        finally:
            notifier.close()

    def analyze_frame(self, frame, detector, face, tracker, position, monitor, belt_tracker):
        observation = face.analyze(frame) if face is not None else None
        self.mouth_open = observation is not None and observation.mar >= self.settings["mar"] * .5
        self.details = observation.summary() if observation else ""
        predictions, preview = detector.predict(
            frame, monitor=monitor, face_overlay=observation is not None,
        )
        signals = tracker.update(observation, predictions.get("Distracted"), position)
        for kind in (*FaceAnalysis.ACTIVITIES, "Seatbelt"):
            if kind == "Drinking" and "Yawning" in signals:
                continue
            if kind in predictions:
                signals[kind] = predictions[kind]
        belt = belt_tracker.update(frame, observation, signals.get("Seatbelt"), position, monitor)

        if observation is not None:
            if preview is frame:
                preview = frame.copy()
            face.draw_overlay(preview, observation, signals)
        attention = FaceAnalysis.face_states(observation, signals)[0]
        if attention in ("Alert", "Unknown"):
            attention = next((kind for kind in FaceAnalysis.ACTIVITIES if kind in signals), attention)
        return preview, signals, (attention, belt)

    def open_face_analysis(self, static_image=False):
        try:
            return FaceAnalysis(self.settings, static_image=static_image), ""
        except Exception:
            LOGGER.exception("Không khởi tạo được Face Mesh")
            return None, " · Chưa bật được phân tích khuôn mặt"

    def process_source(self, source, detector, notifier):
        live = isinstance(source, int)
        self.details = ''
        self.yolo_fps = 0.0
        self.publish(None, "Đang mở nguồn hình ảnh…", clear=True)
        if not live and Path(source).suffix.lower() in IMAGE_SUFFIXES:
            data = np.fromfile(source, dtype=np.uint8)
            frame = cv2.imdecode(data, cv2.IMREAD_COLOR) if data.size else None
            if frame is None:
                raise ValueError("Không đọc được ảnh đã chọn.")
            face, face_error = self.open_face_analysis(static_image=True)
            try:
                preview, _, states = self.analyze_frame(
                    frame, detector, face, AttentionTracker(self.settings, continuous=False), 0, monitor=False,
                    belt_tracker=BeltTracker(),
                )
            finally:
                if face is not None:
                    face.close()
            self.publish(preview, "Ảnh đã phân tích" + face_error, states=states)
            return

        capture = cv2.VideoCapture(source)
        live_detector = None
        face = None
        recorder = EvidenceRecorder(
            self.store, self.settings["clip_before"], self.settings["clip_after"],
        )
        tracker = AttentionTracker(self.settings)
        belt_tracker = BeltTracker()
        processor = EventProcessor(
            self.settings["confirm_seconds"], self.settings["release_seconds"],
        )

        try:
            if not capture.isOpened():
                message = (
                    "Không mở được camera. Kiểm tra quyền truy cập hoặc đóng ứng dụng khác đang dùng camera."
                    if live else "Không mở được video."
                )
                raise ValueError(message)

            if live:
                capture.set(cv2.CAP_PROP_FPS, 30)
                live_detector = LiveDetector(detector)
            face, face_error = self.open_face_analysis()

            fps = capture.get(cv2.CAP_PROP_FPS)
            fps = fps if 1 <= fps <= 240 else 25
            start = monotonic()
            index = 0
            states = (None, None)
            last_position = -1.0
            source_name = "Camera" if live else "Video"
            model_size = self.settings["image_size"]
            self.metrics = SessionMetrics(source_name, model_size)
            inferred = 0

            while not self.stopping.is_set() and self.commands.empty():
                ok, frame = capture.read()
                if not ok:
                    if not live and index == 0:
                        raise ValueError("Không đọc được khung hình nào từ video.")
                    status = "Camera đã ngắt" if live else "Đã phân tích xong video"
                    self.publish(None, status, clear=live, states=(None, None) if live else states)
                    break

                if live:
                    position = monotonic() - start
                else:
                    position = capture.get(cv2.CAP_PROP_POS_MSEC) / 1000
                    if not np.isfinite(position) or position <= last_position:
                        position = max(index / fps, last_position + 1 / fps)
                last_position = position
                index += 1

                original_shape = frame.shape
                height, width = original_shape[:2]
                # The small-model presets also bound the cost of Face Mesh, drawing and preview copies.
                if model_size <= 480 and max(width, height) > 960:
                    scale = 960 / max(width, height)
                    width, height = max(1, round(width * scale)), max(1, round(height * scale))
                    frame = cv2.resize(frame, (width, height))
                center = frame[height // 4:3 * height // 4, width // 4:3 * width // 4]
                gray = cv2.cvtColor(center, cv2.COLOR_BGR2GRAY)
                dark = float(np.median(gray)) < self.settings["minimum_center_brightness"]
                status = "● Trực tiếp" if live else f"Video · {position:.1f} giây"

                if dark:
                    if live_detector is not None:
                        live_detector.reset()
                    tracker.update(None, None, position)
                    belt_tracker = BeltTracker()
                    self.details = ""
                    processor.reset()
                    preview, signals, states = frame, {}, (None, None)
                    status += " · Thiếu sáng, tạm ngưng xác nhận"
                else:
                    preview, signals, states = self.analyze_frame(
                        frame, live_detector or detector, face, tracker, position, monitor=True,
                        belt_tracker=belt_tracker,
                    )

                if live_detector is not None:
                    self.yolo_fps = live_detector.rate()
                    if not dark and monotonic() - live_detector.sent > live_detector.MAX_AGE:
                        status += " · YOLO chậm"
                if self.stopping.is_set() or not self.commands.empty():
                    break
                inferred = live_detector.completed if live else inferred + int(not dark)
                self.metrics.record(original_shape, dark, inferred)
                recorder.sample(preview, position)
                for event in processor.update(signals, position, mouth_open=not dark and self.mouth_open):
                    event_id = uuid4().hex
                    row = {
                        "id": event_id,
                        "occurred_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                        "kind": event.kind,
                        "source": source_name,
                        "position": None if live else position,
                        "duration": event.duration,
                        "confidence": event.confidence,
                        "photo": recorder.save_photo(event_id, preview),
                        "clip": None,
                        "telegram": notifier.initial_status(source_name),
                    }
                    self.store.add(row)
                    self.metrics.events.append((event.kind, round(position, 4)))

                    if live and not self.stopping.is_set():
                        with self.lock:
                            if self.commands.empty():
                                self.sound_pending = True

                    recorder.begin_clip(event_id, position)
                    notifier.submit(row)
                    status += f" · {LABELS.get(event.kind, event.kind)}"

                self.publish(preview, status + face_error, states=states)
                if not live:
                    delay = max(0, min(0.1, start + index / fps - monotonic()))
                    self.stopping.wait(delay)
        finally:
            metrics, self.metrics = self.metrics, None
            capture.release()
            if metrics is not None and metrics.frames:
                try:
                    provider = getattr(getattr(detector, "model", None), "provider",
                                       f"PyTorch/{self.settings['device']}")
                    metrics.save(self.store.root / "metrics", provider)
                except OSError:
                    LOGGER.exception("Không lưu được số liệu phiên giám sát")
            if live_detector is not None:
                live_detector.close()
            if face is not None:
                face.close()
            recorder.flush()
