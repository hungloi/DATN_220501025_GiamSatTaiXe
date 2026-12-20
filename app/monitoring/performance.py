"""Local measurements per camera/video session. No frames or file paths."""
import csv
from datetime import datetime
from time import monotonic


class SessionMetrics:
    def __init__(self, source, model_size):
        self.source = source
        self.model_size = model_size
        self.name = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        self.start = self.last = monotonic()
        self.frames = self.delivered = self.inferences = self.dark = 0
        self.previous = 0
        self.rates = []
        self.events = []

    def record(self, shape, dark, completed):
        self.height, self.width = shape[:2]
        self.frames += 1
        self.dark += int(dark)
        self.inferences = completed
        now = monotonic()
        if now - self.last >= 1:
            self.rates.append((self.frames - self.previous) / (now - self.last))
            self.last, self.previous = now, self.frames

    def save(self, root, provider):
        if not self.frames:
            return
        elapsed = max(1e-6, monotonic() - self.start)
        root.mkdir(parents=True, exist_ok=True)
        with (root / f"{self.name}.csv").open("w", newline="", encoding="utf-8-sig") as f:
            out = csv.writer(f)
            out.writerow(["source", "backend", "width", "height", "model_size", "seconds",
                          "frames", "dark_frames", "processed_fps", "min_1s", "max_1s",
                          "ui_fps", "yolo_per_s", "events"])
            out.writerow([self.source, provider, self.width, self.height, self.model_size,
                          round(elapsed, 3), self.frames, self.dark, round(self.frames / elapsed, 2),
                          round(min(self.rates), 2) if self.rates else "",
                          round(max(self.rates), 2) if self.rates else "",
                          round(self.delivered / elapsed, 2), round(self.inferences / elapsed, 2),
                          len(self.events)])
        with (root / f"{self.name}-events.csv").open("w", newline="", encoding="utf-8-sig") as f:
            out = csv.writer(f)
            out.writerow(["kind", "confirmed_s"])
            out.writerows(self.events)
