"""Visual evidence of a shoulder strap. A camera cannot verify the buckle."""
from collections import deque
from itertools import combinations

import cv2
import numpy as np

from app.monitoring.face_analysis import FaceAnalysis


def strap_candidate(frame, face):
    """Look for a pair of long edges running from either shoulder inward."""
    if face is None or face.points is None:
        return False
    points = face.points[list(FaceAnalysis.FACE_OVAL)]
    (left, _), (right, chin) = points.min(axis=0), points.max(axis=0)
    width = right - left
    if width < 36 or chin < 0 or chin + .95 * width > len(frame):
        return False
    # Normalize to 100 pixels per face width to bound the cost of the line search.
    center = (left + right) / 2
    scale = 100 / width
    x = max(0, int(center - 1.6 * width))
    y = max(0, int(chin - .12 * width))
    roi = frame[y:int(chin + 1.85 * width), x:int(center + 1.6 * width)]
    if not roi.size:
        return False
    gray = cv2.cvtColor(cv2.resize(roi, None, fx=scale, fy=scale), cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 1), 12, 32)
    lines = cv2.HoughLinesP(edges, 1, np.pi / 180, 28, minLineLength=57, maxLineGap=18)
    if lines is None:
        return False
    candidates = []
    for x1, y1, x2, y2 in lines[:, 0]:
        if abs(y1 - y2) < 70 or min(y1, y2) > 48:
            continue
        slope = (x2 - x1) / (y2 - y1)
        offset = x1 + slope * ((chin - y) * scale - y1) - (center - x) * scale
        if len(candidates) >= 32:
            break
        if .25 < abs(slope) < 1.15 and offset * slope < 0 and 40 < abs(offset) < 150:
            candidates.append((offset, slope, min(y1, y2), max(y1, y2)))
    for (a, m, t, b), (c, n, u, d) in combinations(candidates, 2):
        if abs(m - n) > .12 or min(b, d) - max(t, u) < 65:
            continue
        # Plausible strap width and nearly parallel edges across the chest.
        if not (20 < abs(a - c) < 48 and 20 < abs(a - c + 90 * (m - n)) < 55):
            continue
        if abs((a + c + 120 * (m + n)) / 2) < 60:
            return True
    return False


class BeltTracker:
    def __init__(self):
        self.samples = deque(maxlen=5)
        self.last_sample = self.last_hit = float("-inf")
        self.state = "unknown"

    def update(self, frame, face, score, time, monitor):
        if monitor and time - self.last_sample < .20:
            return self.state
        if time - self.last_sample > .75:
            self.samples.clear()
            self.state = "unknown"
        self.last_sample = time
        if score is not None and score >= .50:
            evidence = "visible"
        elif strap_candidate(frame, face):
            evidence = "possible"
        else:
            evidence = "unknown"
        if not monitor:
            return evidence
        self.samples.append(evidence)
        if self.samples.count("visible") >= 4:
            self.state = "visible"
            self.last_hit = time
        elif len(self.samples) - self.samples.count("unknown") >= 4:
            self.state = "possible"
            self.last_hit = time
        elif time - self.last_hit >= 1:
            self.state = "unknown"
        return self.state
