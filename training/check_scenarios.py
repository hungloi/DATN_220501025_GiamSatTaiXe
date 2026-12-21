"""Synthetic timing tests. These exercise logic, not image recognition."""
import csv
from pathlib import Path
from types import SimpleNamespace

from app.config import load_settings
from app.monitoring.attention_tracker import AttentionTracker
from app.monitoring.event_processor import EventProcessor


def trial(settings, kind, hz, expected):
    tracker = AttentionTracker(settings)
    processor = EventProcessor(settings["confirm_seconds"], settings["release_seconds"])
    duration = settings["confirm_seconds"][kind]
    count = 0
    for i in range(int((duration + 2) * hz)):
        now = i / hz
        active = now < duration + (.5 if expected else -.2)
        face = SimpleNamespace(ear=.3, mar=.1, yaw=0, pitch=0)
        if kind == "RepeatedHeadTurns":
            turns = settings["head_turn_count"] - int(not expected)
            step = int(now * 3)
            if 1 <= step <= turns:
                face.yaw = 40 if step % 2 else -40
        elif active:
            if kind == "Yawning":
                face.mar = .8
            elif kind == "HeadTurn":
                face.yaw = 40
            elif kind == "EyesClosed":
                face.ear = .1
            elif kind == "Distracted":
                face.yaw = 22
        signals = tracker.update(face, .85 if kind == "Distracted" else None, now)
        if active and kind in {"Drinking", "PhoneUse", "Smoking", "Eating"}:
            signals[kind] = .8
        count += sum(e.kind == kind for e in processor.update(signals, now, mouth_open=face.mar > .275))
    return count


def scenarios():
    settings = load_settings()
    for kind in settings["confirm_seconds"]:
        for hz in (8, 10, 15, 24, 30):
            for expected in (0, 1):
                yield kind, hz, expected, trial(settings, kind, hz, expected)


if __name__ == "__main__":
    rows = list(scenarios())
    path = Path(__file__).resolve().parents[1] / "docs/results/synthetic-timing.csv"
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["kind", "input_hz", "expected_events", "actual_events"])
        writer.writerows(rows)
    failures = [row for row in rows if row[2] != row[3]]
    print(len(rows), "synthetic tests,", len(failures), "failed", failures)
    raise SystemExit(int(bool(failures)))
