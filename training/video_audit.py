"""Offline event audit. Frame indices are zero based, stop excluded."""
import argparse
import csv
from hashlib import file_digest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import cv2

from app.config import load_settings
from app.monitoring.detector import DriverDetector
from app.monitoring.source_worker import SourceWorker
from app.storage.event_store import EventStore
from training.score_events import score

# Pilot manual annotations. Score only reviewed classes on positive examples.
# Do not infer negative labels for unreviewed behaviours in these clips.
CASES = [
    ("A", 0, 0, 919, [
        ("EyesClosed", 140, 212), ("Drinking", 375, 438), ("PhoneUse", 686, 919),
    ]),
    ("B", 2, 0, 1490, [
        ("Yawning", 756, 843), ("Yawning", 1035, 1126), ("Yawning", 1254, 1340),
    ]),
    ("N1", 1, 432, 510, []),
    ("N2", 2, 60, 396, []),
    ("N3", 2, 588, 744, []),
    ("N4", 2, 852, 1020, []),
    ("N5", 2, 1140, 1248, []),
    ("N6", 3, 84, 168, []),
    ("N7", 3, 240, 348, []),
]


class Segment:
    def __init__(self, path, start, stop):
        self.capture = cv2.VideoCapture(str(path))
        if not self.capture.isOpened():
            raise OSError(path)
        self.fps = self.capture.get(cv2.CAP_PROP_FPS)
        self.length = stop - start
        self.frames = 0
        if start and not self.capture.set(cv2.CAP_PROP_POS_FRAMES, start):
            raise OSError("Cannot seek")

    def read(self):
        if self.frames >= self.length:
            return False, None
        ok, frame = self.capture.read()
        if not ok:
            raise OSError("Unexpected end of input")
        self.frames += 1
        return True, frame

    def get(self, key):
        if key == cv2.CAP_PROP_POS_MSEC:
            return (self.frames - 1) * 1000 / self.fps
        return self.capture.get(key)

    def __getattr__(self, name):
        return getattr(self.capture, name)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("videos", type=Path, nargs=4)
    args = parser.parse_args()
    with (Path(__file__).resolve().parents[1] / "docs/results/video-review.csv").open(
        encoding="utf-8-sig"
    ) as reference:
        expected = {r["case"]: r["source_sha256"] for r in csv.DictReader(reference)}
    hashes = []
    for path in args.videos:
        with path.open("rb") as f:
            hashes.append(file_digest(f, "sha256").hexdigest())
    for case, index, *_ in CASES:
        if hashes[index] != expected[case]:
            parser.error(f"Video {index + 1} does not match the reviewed source for {case}")
    args.output.mkdir(parents=True, exist_ok=False)
    config = dict(load_settings(), image_size=416)
    detector = DriverDetector("build/onnx/best.onnx", config)
    offline = Mock()
    offline.initial_status.return_value = "Offline"
    with (args.output / "review.csv").open("w", newline="") as f:
        out = csv.writer(f)
        out.writerow(["case", "kind", "seconds", "expected", "correct", "missed", "duplicate",
                      "false_alerts", "confirmed_s", "unscored", "dark_frames", "source_sha256"])
        for case, index, start, stop, labels in CASES:
            path = args.videos[index]
            segment = Segment(path, start, stop)
            digest = hashes[index]
            with TemporaryDirectory() as root, patch.object(cv2, "VideoCapture", return_value=segment):
                worker = SourceWorker(config, EventStore(root))
                worker.process_source(str(path), detector, offline)
                if segment.frames != stop - start:
                    raise RuntimeError(f"Incomplete segment {case}")
                directory = Path(root) / "metrics"
                with next(directory.glob("*-events.csv")).open(encoding="utf-8-sig") as data:
                    events = list(csv.DictReader(data))
                with next(p for p in directory.glob("*.csv") if "events" not in p.name).open(encoding="utf-8-sig") as data:
                    metrics = next(csv.DictReader(data))
                kinds = sorted({k for k, _, _ in labels})
                duration = segment.length / segment.fps
                for kind in kinds or ["all"]:
                    refs = [dict(kind=k, start_s=(a-start)/segment.fps, end_s=(b-start)/segment.fps)
                            for k, a, b in labels if k == kind]
                    selected = [e for e in events if not kinds or e["kind"] == kind]
                    ignored = [e["kind"] for e in events if kinds and e["kind"] not in kinds]
                    result = score(selected, refs, duration)
                    times = " ".join(e["kind"]+"@"+e["confirmed_s"] for e in selected)
                    row = [case, kind, round(duration, 4), result["expected"], result["correct"],
                           result["missed"], result["duplicate"], result["false_alerts"],
                           times, " ".join(ignored), metrics["dark_frames"], digest]
                    out.writerow(row)
                    print(row[:-1], flush=True)
                f.flush()


if __name__ == "__main__":
    main()
