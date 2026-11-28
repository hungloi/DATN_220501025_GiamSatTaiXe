from collections import deque
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np


@dataclass
class PendingClip:
    event_id: str
    end: float
    frames: list


class EvidenceRecorder:
    FPS = 8

    def __init__(self, store, before, after):
        self.store = store
        self.before = before
        self.after = after
        self.history = deque(maxlen=max(2, int((before + 1) * self.FPS)))
        self.pending = []
        self.last_sample = float("-inf")

    def sample(self, frame, time):
        if time - self.last_sample >= 1 / self.FPS:
            height, width = frame.shape[:2]
            if width > 640:
                frame = cv2.resize(frame, (640, max(1, round(height * 640 / width))))
            ok, data = cv2.imencode(".jpg", frame)
            if ok:
                sample = (time, data.tobytes())
                self.history.append(sample)
                for clip in self.pending:
                    if time <= clip.end:
                        clip.frames.append(sample)
                self.last_sample = time

        while self.history and time - self.history[0][0] > self.before:
            self.history.popleft()

        ready = [clip for clip in self.pending if time >= clip.end]
        self.pending = [clip for clip in self.pending if time < clip.end]
        for clip in ready:
            self.write_clip(clip)

    def save_photo(self, event_id, frame):
        relative = Path("evidence") / event_id / "snapshot.jpg"
        path = self.store.root / relative
        ok, data = cv2.imencode(".jpg", frame)
        if not ok:
            return None
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data.tobytes())
        return relative.as_posix()

    def begin_clip(self, event_id, time):
        self.pending.append(PendingClip(event_id, time + self.after, list(self.history)))

    def flush(self):
        for clip in self.pending:
            self.write_clip(clip)
        self.pending.clear()

    def write_clip(self, clip):
        if len(clip.frames) < 2:
            return

        first = cv2.imdecode(np.frombuffer(clip.frames[0][1], dtype=np.uint8), cv2.IMREAD_COLOR)
        height, width = first.shape[:2]
        dimensions = (width // 2 * 2, height // 2 * 2)
        if min(dimensions) < 2:
            return

        relative = Path("evidence") / clip.event_id / "clip.mp4"
        path = self.store.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name("clip.partial.mp4")
        writer = cv2.VideoWriter(
            str(temporary), cv2.VideoWriter_fourcc(*"mp4v"), self.FPS, dimensions,
        )
        if not writer.isOpened():
            writer.release()
            temporary.unlink(missing_ok=True)
            return

        playback_time = clip.frames[0][0]
        try:
            for index, (timestamp, encoded) in enumerate(clip.frames):
                end = (
                    clip.frames[index + 1][0] if index + 1 < len(clip.frames)
                    else timestamp + 1 / self.FPS
                )
                frame = cv2.imdecode(np.frombuffer(encoded, dtype=np.uint8), cv2.IMREAD_COLOR)
                frame = cv2.resize(frame, dimensions)
                while playback_time < end:
                    writer.write(frame)
                    playback_time += 1 / self.FPS
        finally:
            writer.release()

        if temporary.is_file() and temporary.stat().st_size > 0:
            temporary.replace(path)
            self.store.set_clip(clip.event_id, relative.as_posix())