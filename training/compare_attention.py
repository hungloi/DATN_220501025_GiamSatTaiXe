"""Paired replay of trusted local cache files against a previous tracker."""
import argparse
import csv
import importlib.util
import pickle
from pathlib import Path

from app.config import default_settings
from app.monitoring.attention_tracker import AttentionTracker
from app.monitoring.event_processor import EventProcessor


def counts(samples, tracker_type, cfg, processor_type=EventProcessor):
    tracker = tracker_type(cfg)
    processor = processor_type(cfg["confirm_seconds"], cfg["release_seconds"])
    result = {"EyesClosed": 0, "Yawning": 0}
    for t, face, dark in samples:
        if dark:
            processor.reset()
        signals = tracker.update(face, None, t)
        for event in processor.update(signals, t, mouth_open=bool(face and face.mar >= cfg["mar"] / 2)):
            if event.kind in result:
                result[event.kind] += 1
    return result.values()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline")
    parser.add_argument("output")
    parser.add_argument("folders", nargs="+")
    parser.add_argument("--baseline-events")
    parser.add_argument("--baseline-mar", type=float, default=.40)
    parser.add_argument("--ratios", default="build/ratios117.csv")
    args = parser.parse_args()
    cfg = default_settings()
    spec = importlib.util.spec_from_file_location("baseline", args.baseline)
    baseline = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(baseline)
    old_processor = EventProcessor
    if args.baseline_events:
        old_spec = importlib.util.spec_from_file_location("old_events", args.baseline_events)
        old = importlib.util.module_from_spec(old_spec)
        old_spec.loader.exec_module(old)
        old_processor = old.EventProcessor
    with open(args.output, "w", newline="") as f, open(args.ratios, "w", newline="") as raw:
        w, ratios = csv.writer(f), csv.writer(raw)
        w.writerow(["sample", "seconds", "eyes_before", "yawn_before", "eyes_after", "yawn_after"])
        for folder in args.folders:
            for p in sorted(Path(folder).glob("*.pkl")):
                with p.open("rb") as data:
                    _, samples = pickle.load(data)
                for t, face, dark in samples:
                    ratios.writerow([p.stem, t, face.ear if face else "NaN", face.mar if face else "NaN", int(dark)])
                w.writerow([p.stem, round(samples[-1][0], 3),
                            *counts(samples, baseline.AttentionTracker, dict(cfg, mar=args.baseline_mar), old_processor),
                            *counts(samples, AttentionTracker, cfg)])


if __name__ == "__main__":
    main()
