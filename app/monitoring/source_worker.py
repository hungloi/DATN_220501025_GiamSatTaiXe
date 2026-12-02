import logging
from collections import deque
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
from app.monitoring.detector import DriverDetector
from app.monitoring.event_processor import EventProcessor
from app.monitoring.evidence_recorder import EvidenceRecorder
from app.monitoring.face_analysis import FaceAnalysis

LOGGER = logging.getLogger(__name__)
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


class SourceWorker(Thread):
    def __init__(self, settings, store):
        super().__init__(name="driver-monitoring", daemon=True)
        self.settings = settings
        self.store = store
        self.commands = SimpleQueue()
        self.stopping = Event()
        self.lock = Lock()

        self.frame = None
        self.status = "Đang nạp mô hình…"
        self.clear_preview = False
        self.sound_pending = False

    def choose_source(self, source):
        with self.lock:
            self.sound_pending = False
        self.commands.put(source)

    def request_stop(self):
        self.stopping.set()

    def publish(self, frame, status, clear=False):
        with self.lock:
            if frame is not None or clear:
                self.frame = frame
            self.status = status
            self.clear_preview = clear

    def read_preview(self):
        with self.lock:
            frame, clear = self.frame, self.clear_preview
            self.frame = None
            self.clear_preview = False
            return frame, self.status, clear

    def take_sound_alert(self):
        with self.lock:
            pending = self.sound_pending
            self.sound_pending = False
            return pending

    def run(self):
        try:
            detector = DriverDetector(MODEL_FILE, self.settings)
            notifier = TelegramNotifier(
                self.store, self.settings["telegram_for_videos"],
            )
        except Exception as error:
            LOGGER.exception("Không khởi tạo được ứng dụng")
            self.publish(None, f"Không khởi tạo được ứng dụng: {error}", clear=True)
            return

        source = self.settings["camera"]
        try:
            while not self.stopping.is_set():
                if source is not None:
                    try:
                        self.process_source(source, detector, notifier)
                    except Exception as error:
                        LOGGER.exception("Không xử lý được nguồn hình ảnh")
                        self.publish(None, f"Lỗi nguồn hình ảnh: {error}", clear=True)
                    source = None

                try:
                    source = self.commands.get(timeout=0.15)
                    while True:
                        source = self.commands.get_nowait()
                except Empty:
                    pass
        finally:
            notifier.close()

    @staticmethod
    def analyze_frame(frame, detector, face, tracker, position, monitor):
        observation = face.analyze(frame) if face is not None else None
        predictions, preview = detector.predict(
            frame, monitor=monitor, face_overlay=observation is not None,
        )
        signals = tracker.update(observation, predictions.get("Distracted"), position)
        for kind in (*FaceAnalysis.ACTIVITIES, "Seatbelt"):
            if kind in predictions:
                signals[kind] = predictions[kind]
        belt = FaceAnalysis.belt_state(observation, frame.shape, signals.get("Seatbelt"))

        if observation is not None:
            if preview is frame:
                preview = frame.copy()
            face.draw_overlay(preview, observation, signals, belt)
        return preview, signals

    @staticmethod
    def draw_fps(frame, fps):
        height, width = frame.shape[:2]
        scale = max(0.3, min(0.9, min(width, height) / 750))
        margin = max(5, round(16 * scale))
        font = cv2.FONT_HERSHEY_SIMPLEX
        text = f"{fps:.1f} FPS"
        (text_width, text_height), baseline = cv2.getTextSize(text, font, scale, 1)
        if width < text_width + 3 * margin or height < text_height + baseline + 3 * margin:
            return
        left = width - text_width - 3 * margin
        bottom = height - margin
        top = bottom - text_height - baseline - 2 * margin
        cv2.rectangle(frame, (left, top), (width - margin, bottom), (35, 25, 17), -1)
        cv2.putText(frame, text, (left + margin, bottom - baseline - margin), font,
                    scale, (240, 222, 152), 1, cv2.LINE_AA)

    def open_face_analysis(self, static_image=False):
        try:
            return FaceAnalysis(self.settings, static_image=static_image), ""
        except Exception:
            LOGGER.exception("Không khởi tạo được Face Mesh")
            return None, " · Chưa bật được phân tích khuôn mặt"

    def process_source(self, source, detector, notifier):
        live = isinstance(source, int)
        self.publish(None, "Đang mở nguồn hình ảnh…", clear=True)
        if not live and Path(source).suffix.lower() in IMAGE_SUFFIXES:
            data = np.fromfile(source, dtype=np.uint8)
            frame = cv2.imdecode(data, cv2.IMREAD_COLOR) if data.size else None
            if frame is None:
                raise ValueError("Không đọc được ảnh đã chọn.")
            face, face_error = self.open_face_analysis(static_image=True)
            try:
                preview, _ = self.analyze_frame(
                    frame, detector, face, AttentionTracker(self.settings), 0, monitor=False,
                )
            finally:
                if face is not None:
                    face.close()
            self.publish(preview, "Ảnh đã phân tích" + face_error)
            return

        capture = cv2.VideoCapture(source)
        face = None
        recorder = EvidenceRecorder(
            self.store, self.settings["clip_before"], self.settings["clip_after"],
        )
        tracker = AttentionTracker(self.settings)
        processor = EventProcessor(
            self.settings["confirm_seconds"], self.settings["release_seconds"],
        )

        try:
            if not capture.isOpened():
                message = "Không mở được camera." if live else "Không mở được video."
                raise ValueError(message)

            face, face_error = self.open_face_analysis()

            fps = capture.get(cv2.CAP_PROP_FPS)
            fps = fps if 1 <= fps <= 240 else 25
            start = monotonic()
            index = 0
            last_position = -1.0
            source_name = "Camera" if live else "Video"
            frame_times = deque(maxlen=20)

            while not self.stopping.is_set() and self.commands.empty():
                ok, frame = capture.read()
                if not ok:
                    status = "Camera đã ngắt" if live else "Đã phân tích xong video"
                    self.publish(None, status)
                    break

                if live:
                    position = monotonic() - start
                else:
                    position = capture.get(cv2.CAP_PROP_POS_MSEC) / 1000
                    if not np.isfinite(position) or position <= last_position:
                        position = max(index / fps, last_position + 1 / fps)
                last_position = position
                index += 1

                height, width = frame.shape[:2]
                center = frame[height // 4:3 * height // 4, width // 4:3 * width // 4]
                gray = cv2.cvtColor(center, cv2.COLOR_BGR2GRAY)
                dark = float(np.median(gray)) < self.settings["minimum_center_brightness"]
                status = "● Trực tiếp" if live else f"Video · {position:.1f} giây"

                if dark:
                    tracker.update(None, None, position)
                    processor.reset()
                    preview, signals = frame, {}
                    status += " · Thiếu sáng, tạm ngưng xác nhận"
                else:
                    preview, signals = self.analyze_frame(
                        frame, detector, face, tracker, position, monitor=True,
                    )

                recorder.sample(preview, position)
                for event in processor.update(signals, position):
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

                    if live and not self.stopping.is_set():
                        with self.lock:
                            if self.commands.empty():
                                self.sound_pending = True

                    recorder.begin_clip(event_id, position)
                    notifier.submit(row)
                    status += f" · {LABELS.get(event.kind, event.kind)}"

                now = monotonic()
                frame_times.append(now)
                while len(frame_times) > 2 and now - frame_times[0] > 1:
                    frame_times.popleft()
                elapsed = now - frame_times[0]
                if elapsed > 0:
                    self.draw_fps(preview, (len(frame_times) - 1) / elapsed)
                self.publish(preview, status + face_error)
                if not live:
                    delay = max(0, min(0.1, start + index / fps - monotonic()))
                    self.stopping.wait(delay)
        finally:
            capture.release()
            if face is not None:
                face.close()
            recorder.flush()
