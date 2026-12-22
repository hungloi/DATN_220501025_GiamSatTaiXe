"""Offline file-level audit of Normal/Talking/Yawning AVI clips. No recording or network."""
import argparse
import csv
from hashlib import file_digest
from pathlib import Path
import random
from tempfile import TemporaryDirectory

import cv2
import numpy as np

from app.config import load_settings
from app.monitoring.attention_tracker import AttentionTracker
from app.monitoring.detector import DriverDetector
from app.monitoring.event_processor import EventProcessor
from app.monitoring.face_analysis import FaceAnalysis
from app.monitoring.seatbelt import BeltTracker
from app.monitoring.source_worker import SourceWorker
from app.storage.event_store import EventStore


def audit(path, worker, detector, settings, stride):
    video = cv2.VideoCapture(str(path))
    fps = video.get(cv2.CAP_PROP_FPS)
    expected = int(video.get(cv2.CAP_PROP_FRAME_COUNT))
    if not video.isOpened() or fps <= 0:
        raise OSError(path)
    tracker = AttentionTracker(settings)
    processor = EventProcessor(settings["confirm_seconds"], settings["release_seconds"])
    belt = BeltTracker()
    face = FaceAnalysis(settings)
    frames = samples = dark = faces = 0
    events = []
    try:
        while video.grab():
            index = frames
            frames += 1
            if index % stride:
                continue
            ok, image = video.retrieve()
            if not ok:
                raise OSError(f"Failed to decode frame {index}")
            samples += 1
            time = index / fps
            h, w = image.shape[:2]
            if max(h, w) > 960:
                scale = 960 / max(h, w)
                w, h = round(w * scale), round(h * scale)
                image = cv2.resize(image, (w, h))
            center = image[h//4:3*h//4, w//4:3*w//4]
            if np.median(cv2.cvtColor(center, cv2.COLOR_BGR2GRAY)) < settings["minimum_center_brightness"]:
                tracker.update(None, None, time)
                processor.reset()
                belt = BeltTracker()
                dark += 1
                continue
            _, signals, _ = worker.analyze_frame(image, detector, face, tracker, time, True, belt)
            faces += int(bool(worker.details))
            for event in processor.update(signals, time, mouth_open=worker.mouth_open):
                events.append(f"{event.kind}@{time:.4f}")
    finally:
        video.release()
        face.close()
    if not frames or frames != expected:
        raise ValueError(f"Read {frames} of {expected} frames from {path}")
    return frames, fps, round(frames/fps, 5), samples, dark, faces, len(events), " ".join(events)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--stride", type=int, default=4)
    parser.add_argument("--groups", nargs="+", default=["Normal", "Yawning"])
    parser.add_argument("--counts", nargs="+", type=int, default=[60, 20])
    args = parser.parse_args()
    if args.stride < 1 or len(args.groups) != len(args.counts):
        parser.error("Specify positive stride and one count per group")
    cv2.setNumThreads(1)
    config = dict(load_settings(), image_size=416, device="cpu")
    detector = DriverDetector("build/onnx/best.onnx", config)
    seen = set()
    with TemporaryDirectory() as tmp, args.output.open("x", newline="", encoding="utf8") as f:
        worker = SourceWorker(config, EventStore(tmp))
        writer = csv.writer(f)
        writer.writerow(["group","file","sha256","stride","frames","fps","seconds","samples",
                         "dark","face_samples","event_count","events"])
        for group, count in zip(args.groups, args.counts):
            candidates = sorted(args.directory.glob(f"*-{group}.avi"))
            random.Random(42).shuffle(candidates)
            done = 0
            for path in candidates:
                if done == count:
                    break
                with path.open("rb") as stream:
                    digest = file_digest(stream, "sha256").hexdigest()
                if digest in seen:
                    continue
                seen.add(digest)
                data = audit(path, worker, detector, config, args.stride)
                writer.writerow([group, path.name, digest, args.stride, *data])
                f.flush()
                done += 1
                print(group, done, data[2], data[-1], flush=True)
            if done != count:
                raise ValueError(f"Only {done} unique clips for {group}")


if __name__ == "__main__":
    main()
