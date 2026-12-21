"""Run a continuous UI/AI/SQLite soak test with a paced, looping camera substitute."""
import argparse
from concurrent.futures import Future
import csv
from contextlib import nullcontext
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import cv2
import psutil
from PySide6.QtWidgets import QApplication
from app.config import load_settings
from app.monitoring.source_worker import SourceWorker
from app.monitoring.detector import DriverDetector
from app.storage.event_store import EventStore
from app.ui.main_window import MainWindow


class Replay:
    def __init__(self, video):
        self.video = cv2.VideoCapture(str(video))
        fps = self.video.get(cv2.CAP_PROP_FPS)
        if not self.video.isOpened() or not 1 <= fps <= 240:
            self.video.release()
            raise ValueError("Expected a readable video with a valid frame rate")
        self.period = 1 / fps
        self.next_frame = monotonic()
        self.loops = 0

    def read(self):
        sleep(max(0, self.next_frame - monotonic()))
        self.next_frame = max(monotonic(), self.next_frame) + self.period
        ok, image = self.video.read()
        if not ok:
            self.video.set(cv2.CAP_PROP_POS_FRAMES, 0)
            self.loops += 1
            ok, image = self.video.read()
        return ok, image

    def __getattr__(self, key):
        return getattr(self.video, key)

    def set(self, *args):
        return False


class NoRecording:
    """Discard webcam frames immediately, including mock call history."""

    def __init__(self, *args):
        pass

    def sample(self, *args):
        pass

    save_photo = begin_clip = flush = sample


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("video", type=Path, nargs="?")
    parser.add_argument("--webcam", action="store_true",
                        help="Use local camera 0 and keep only aggregate metrics")
    parser.add_argument("output", type=Path)
    parser.add_argument("--seconds", type=int)
    args = parser.parse_args()
    if args.webcam == bool(args.video):
        parser.error("Specify either a replay video or --webcam")
    if args.seconds is None:
        args.seconds = 60 if args.webcam else 1800
    if args.seconds <= 0:
        parser.error("Duration must be positive")
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    app = QApplication([])
    config = dict(load_settings(), image_size=416)
    detector = DriverDetector("build/onnx/best.onnx", config)
    feed = None if args.webcam else Replay(args.video)
    proc = psutil.Process()
    notifier = Mock()
    notifier.initial_status.return_value = "Offline"
    capture = patch.object(cv2, "VideoCapture", return_value=feed) if feed else nullcontext()
    privacy = patch("app.monitoring.source_worker.EvidenceRecorder", NoRecording) if args.webcam else nullcontext()
    with TemporaryDirectory() as tmp, capture, privacy:
        store = EventStore(tmp)
        worker = SourceWorker(config, store)
        window = MainWindow(worker, store, config)
        window.resize(*((1040, 660) if args.webcam else (1280, 720)))
        window.show()
        if args.webcam:
            window.monitor.technical.setChecked(True)
        window.monitor.sound_toggle.setChecked(False)
        result = Future()

        def run():
            try:
                worker.process_source(0, detector, notifier)
            except Exception as exc:
                result.set_exception(exc)
            else:
                result.set_result(None)

        thread = Thread(target=run, daemon=True)
        thread.start()
        started = monotonic()
        next_log = 0
        elapsed = 0
        try:
            with (out / "soak.csv").open("w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["elapsed_s", "frames", "ui", "yolo", "dark", "events",
                                 "loops", "rss_mb", "cpu_process_pct"])
                while thread.is_alive():
                    app.processEvents()
                    if monotonic() - started > args.seconds + 60:
                        raise TimeoutError("Session exceeded its time limit")
                    m = worker.metrics
                    if m is not None:
                        elapsed = monotonic() - m.start
                        if elapsed >= next_log or elapsed >= args.seconds:
                            row = [round(elapsed, 2), m.frames, m.delivered, m.inferences,
                                   m.dark, len(m.events), feed.loops if feed else 0,
                                   round(proc.memory_info().rss / 1048576, 1), proc.cpu_percent()]
                            writer.writerow(row)
                            f.flush()
                            print(row, flush=True)
                            next_log += 30
                        if elapsed >= args.seconds:
                            break
                    sleep(.003)
        finally:
            worker.request_stop()
            thread.join(45)
            window.close()
        if thread.is_alive():
            raise TimeoutError("Worker did not stop")
        result.result()
        if elapsed < args.seconds:
            raise RuntimeError("Incomplete session")
        rows = store.query()
        print("records", len(rows), "photos", sum(bool(r["photo"] and (store.root / r["photo"]).is_file()) for r in rows),
              "clips", sum(bool(r["clip"] and (store.root / r["clip"]).is_file()) for r in rows))
        for path in (store.root / "metrics").glob("*.csv"):
            if args.webcam and path.name.endswith("-events.csv"):
                continue
            shutil.copy(path, out)
        print("complete")


if __name__ == "__main__":
    main()
