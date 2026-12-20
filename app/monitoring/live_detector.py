"""Single-flight object detection for a live feed. Files keep synchronous inference."""

from concurrent.futures import ThreadPoolExecutor
from collections import deque
from time import monotonic


class LiveDetector:
    MAX_AGE = 0.35

    def __init__(self, detector):
        self.detector = detector
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="camera-yolo")
        self.pending = None
        self.completed = 0
        self.times = deque(maxlen=24)
        self.reset()

    def reset(self):
        self.accept_pending = False
        self.latest = []
        self.sample_time = float("-inf")
        self.shape = None
        self.times.clear()

    def rate(self):
        if len(self.times) < 2 or self.times[-1] == self.times[0]:
            return 0.0
        return (len(self.times) - 1) / (self.times[-1] - self.times[0])

    def predict(self, frame, monitor=True, face_overlay=False):
        now = monotonic()
        if self.shape != frame.shape:
            self.reset()
            self.shape = frame.shape
        if self.pending is not None and self.pending.done():
            boxes = self.pending.result()
            self.completed += 1
            if self.accept_pending:
                self.latest = boxes
                self.sample_time = self.sent
                self.times.append(now)
            self.pending = None
        if self.pending is None:
            # Camera frames are immutable here: render and face overlays draw on copies.
            self.sent = now
            self.accept_pending = True
            self.pending = self.pool.submit(self.detector.detections, frame, monitor)
        boxes = self.latest if now - self.sample_time <= self.MAX_AGE else []
        return self.detector.render(frame, boxes, face_overlay)

    def close(self):
        self.pool.shutdown(wait=True, cancel_futures=True)
