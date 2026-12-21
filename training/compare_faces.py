"""Replay only trusted local observations from cache_faces."""
import csv
import pickle
import sys
from pathlib import Path

from app.config import load_settings
from app.monitoring.attention_tracker import AttentionTracker
from app.monitoring.event_processor import EventProcessor


def replay(samples, legacy):
    cfg = load_settings()
    tracker = AttentionTracker(cfg)
    processor = EventProcessor(cfg["confirm_seconds"], cfg["release_seconds"])
    counts = dict(EyesClosed=0, Yawning=0)
    for t, face, dark in samples:
        if dark:
            processor.reset()
        signals = tracker.update(face, None, t)
        if legacy:
            signals = {}
            if face and face.ear < .19:
                signals["EyesClosed"] = None
            if face and face.mar > .55:
                signals["Yawning"] = None
        mouth = face and face.mar >= (.55 if legacy else cfg["mar"]) / 2
        for e in processor.update(signals,t,mouth_open=bool(mouth)):
            if e.kind in counts:
                counts[e.kind] += 1
    return list(counts.values())


if __name__ == "__main__":
    with open(sys.argv[2],"w",newline="") as f, open("build/ratios.csv","w",newline="") as ratios:
        raw = csv.writer(ratios)
        w = csv.writer(f)
        w.writerow(["sample","seconds","eyes_before","yawn_before","eyes_after","yawn_after"])
        for p in sorted(Path(sys.argv[1]).glob("*.pkl")):
            with p.open("rb") as data:
                _, samples = pickle.load(data)
            for t, face, dark in samples:
                raw.writerow([p.stem,t,face.ear if face else "NaN",face.mar if face else "NaN",int(dark)])
            w.writerow([p.stem,round(samples[-1][0],3),*replay(samples,True),*replay(samples,False)])
