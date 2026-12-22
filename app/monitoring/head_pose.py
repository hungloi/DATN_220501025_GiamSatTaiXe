"""Relative head motion for continuous monitoring, independent of test cues."""
from collections import deque
from math import isfinite
from statistics import median


class RelativePose:
    def __init__(self):
        self.baseline = None
        self.initial = deque(maxlen=180)
        self.recent = deque(maxlen=20)
        self.last = None

    @staticmethod
    def measure(face):
        pts = face.points
        # Project the bridge/tip onto a roll-compensated cheek/forehead frame.
        left, right = pts[234], pts[454]
        forehead, chin = pts[10], pts[152]
        across = right - left
        down = chin - forehead
        w2, h2 = float(across @ across), float(down @ down)
        if min(w2, h2) < 24**2:
            return None
        x = float((pts[4] - (left + right) / 2) @ across) / w2
        y = float((pts[4] - forehead) @ down) / h2
        values = (x, y, face.yaw, face.pitch)
        return values if all(v is not None and isfinite(v) for v in values) else None

    def update(self, face, now):
        if self.last is not None and (now < self.last or now - self.last > 2):
            self.__init__()
        v = self.measure(face) if face is not None else None
        if v is None:
            self.recent.clear()
            self.initial.clear()
            return None
        self.last = now
        if self.baseline is None:
            self.initial.append((now, v))
            while now - self.initial[0][0] > 2:
                self.initial.popleft()
            if len(self.initial) < 7 or now - self.initial[0][0] < 1.4:
                return None
            self.baseline = tuple(map(median, zip(*(s for _, s in self.initial))))
            self.initial.clear()

        self.recent.append((now, v))
        while now - self.recent[0][0] > .16:
            self.recent.popleft()
        x, y, yaw, pitch = map(median, zip(*(s for _, s in self.recent)))
        bx, by, ay, ap = self.baseline
        # The proxy is a decision signal, not an anatomical angle. At defaults
        # a sustained shift of ~20% face width or ~13% height can corroborate
        # a turn when solvePnP changes branches near a side profile.
        horizontal = (x - bx) * 170
        vertical = (y - by) * 200
        dy, dp = yaw - ay, pitch - ap
        # Discard implausible pose flips and require geometric support for PnP.
        if abs(dy) < 95 and abs(yaw) < 85 and abs(horizontal) > 12:
            horizontal = max((horizontal, dy), key=abs) if dy*horizontal > 0 else horizontal
        if abs(dp) < 80 and abs(pitch) < 80 and abs(vertical) > 10:
            vertical = max((vertical, -dp), key=abs) if dp*vertical < 0 else vertical
        return horizontal, vertical

