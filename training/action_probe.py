"""Deterministic held-image test for YOLO decisions and temporal confirmation.

Each trial starts with a fresh EventProcessor. The same detection is presented
for 3 seconds. These are synthetic signals, not independent video frames.
"""
import argparse
import csv
from hashlib import sha256
from pathlib import Path

import cv2
from app.config import load_settings
from app.monitoring.detector import DriverDetector
from app.monitoring.event_processor import EventProcessor
from app.monitoring.face_analysis import FaceAnalysis

IDS = {1: "Drinking", 3: "Eating", 4: "PhoneUse", 7: "Smoking", 5: "SafeDriving"}


def examples(root, count):
    groups = {k: [] for k in IDS}
    for label in sorted((root / "labels").glob("*.txt")):
        tags = {int(row.split()[0]) for row in label.read_text().splitlines() if row}
        targets = tags.intersection(IDS)
        if len(targets) != 1:
            continue
        target = targets.pop()
        if target == 5 and tags - {5, 6}:
            continue
        path = root / "images" / (label.stem + ".jpg")
        if path.exists():
            groups[target].append(path)
    for key, group in groups.items():
        if len(group) < count:
            raise ValueError(f"Only {len(group)} examples for {IDS[key]}")
        for path in sorted(group, key=lambda p: sha256(p.name.encode()).digest())[:count]:
            yield IDS[key], path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("test", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--count", type=int, default=20)
    args = parser.parse_args()
    cfg = dict(load_settings(), image_size=416)
    detector = DriverDetector("build/onnx/best.onnx", cfg)
    with args.output.open("x", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(["target", "sample_sha256", "confirmed", "hit", "miss", "extra", "duplicate"])
        for target, path in examples(args.test, args.count):
            image = cv2.imread(str(path))
            signals, _ = detector.predict(image, monitor=True)
            signals = {k: v for k, v in signals.items() if k in FaceAnalysis.ACTIVITIES}
            processor = EventProcessor(cfg["confirm_seconds"], cfg["release_seconds"])
            decisions = [e.kind for i in range(30) for e in processor.update(signals, i / 10)]
            expected = set() if target == "SafeDriving" else {target}
            found = set(decisions)
            writer.writerow([target, sha256(path.read_bytes()).hexdigest(), " ".join(decisions),
                             len(expected & found), len(expected - found), len(found - expected),
                             len(decisions) - len(found)])


if __name__ == "__main__":
    main()
