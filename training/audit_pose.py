"""Diagnostic only. Compare raw angles with a pilot neutral-pose reference.

Use a matching paired time window after the first two seconds for both arms.
This is not automatic calibration in either released application.
"""
import argparse
import csv
from dataclasses import replace
from pathlib import Path
from statistics import median

import cv2
import numpy as np

from app.config import load_settings
from app.monitoring.attention_tracker import AttentionTracker
from app.monitoring.event_processor import EventProcessor
from app.monitoring.face_analysis import FaceAnalysis


def observations(path, settings, stride):
    video = cv2.VideoCapture(str(path))
    fps = video.get(cv2.CAP_PROP_FPS)
    expected = int(video.get(cv2.CAP_PROP_FRAME_COUNT))
    if fps <= 0 or not video.isOpened():
        raise ValueError(path)
    mesh = FaceAnalysis(settings)
    frames = 0
    try:
        while video.grab():
            idx = frames
            frames += 1
            if idx % stride:
                continue
            ok, frame = video.retrieve()
            if not ok:
                raise OSError(path)
            h, w = frame.shape[:2]
            if max(w, h) > 960:
                scale = 960 / max(w, h)
                w, h = round(w * scale), round(h * scale)
                frame = cv2.resize(frame, (w, h))
            center = frame[h//4:3*h//4, w//4:3*w//4]
            dark = np.median(cv2.cvtColor(center, cv2.COLOR_BGR2GRAY)) < settings["minimum_center_brightness"]
            face = None if dark else mesh.analyze(frame)
            yield idx / fps, replace(face, points=None) if face else None, dark
    finally:
        video.release()
        mesh.close()
    if expected != frames or not frames:
        raise ValueError((path, expected, frames))


def events(samples, settings, yaw=0., pitch=0.):
    tracker = AttentionTracker(settings)
    processor = EventProcessor(settings["confirm_seconds"], settings["release_seconds"])
    for time, face, dark in samples:
        if dark:
            processor.reset()
        if face and face.yaw is not None and face.pitch is not None:
            face = replace(face, yaw=face.yaw-yaw, pitch=face.pitch-pitch)
        signals = tracker.update(face, None, time)
        for event in processor.update(signals, time, mouth_open=bool(face and face.mar >= settings["mar"] * .5)):
            yield event.kind, time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--normal-csv", type=Path)
    parser.add_argument("--stride", type=int, default=8, help="Frame stride for Microsleep MP4 clips")
    args = parser.parse_args()
    cv2.setNumThreads(1)
    settings = load_settings()
    with args.output.open("x", newline="") as f:
        writer = csv.writer(f)
        if args.normal_csv:
            writer.writerow(["file","test_seconds","baseline_samples","yaw","pitch","raw_turns","relative_turns"])
            with args.normal_csv.open(encoding="utf8") as data:
                files = [r for r in csv.DictReader(data) if r["group"] == "Normal"]
            for r in files:
                samples = list(observations(args.directory / r["file"], settings, int(r["stride"])))
                ref = [o for t,o,_ in samples if t < 2 and o and o.yaw is not None and o.pitch is not None]
                if len(ref) < 10:
                    writer.writerow([r["file"],0,len(ref),"","","",""])
                else:
                    yaw, pitch = median(o.yaw for o in ref), median(o.pitch for o in ref)
                    test = [s for s in samples if s[0] >= 2]
                    counts = [sum(k == "HeadTurn" for k,_ in events(test, settings, y, p))
                              for y,p in [(0,0),(yaw,pitch)]]
                    writer.writerow([r["file"],round(float(r["seconds"])-test[0][0],4),
                                     len(ref),round(yaw,2),round(pitch,2),*counts])
                f.flush()
        else:
            writer.writerow(["file","stride","samples","face_samples","dark","eye_events","eye_times_s"])
            for p in sorted(args.directory.glob("*.mp4")):
                samples = list(observations(p, settings, args.stride))
                times = [f"{t:.4f}" for kind,t in events(samples,settings) if kind == "EyesClosed"]
                writer.writerow([p.name,args.stride,len(samples),sum(o is not None for _,o,_ in samples),
                                 sum(int(d) for _,_,d in samples),len(times)," ".join(times)])
                f.flush()


if __name__ == "__main__":
    main()
