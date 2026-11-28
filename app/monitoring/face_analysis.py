from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class FaceObservation:
    ear: float
    mar: float
    yaw: float | None
    pitch: float | None


class FaceAnalysis:
    LEFT_EYE = (33, 160, 158, 133, 153, 144)
    RIGHT_EYE = (362, 385, 387, 263, 373, 380)

    LEFT_EYE_OUTLINE = (
        33, 246, 161, 160, 159, 158, 157, 173,
        133, 155, 154, 153, 145, 144, 163, 7,
    )
    RIGHT_EYE_OUTLINE = (
        362, 398, 384, 385, 386, 387, 388, 466,
        263, 249, 390, 373, 374, 380, 381, 382,
    )
    MOUTH_OUTLINE = (
        78, 191, 80, 81, 82, 13, 312, 311, 310, 415,
        308, 324, 318, 402, 317, 14, 87, 178, 88, 95,
    )

    NORMAL_COLOR = (150, 220, 100)
    ALERT_COLOR = (65, 90, 255)

    POSE_LANDMARKS = [1, 152, 33, 263, 61, 291]
    FACE_MODEL = np.array([
        (0, 0, 0),
        (0, 63, -12),
        (-43, -32, -26),
        (43, -32, -26),
        (-28, 29, -24),
        (28, 29, -24),
    ], dtype=np.float64)

    def __init__(self, settings):
        import mediapipe as mp

        self.ear_threshold = settings["ear"]
        self.mar_threshold = settings["mar"]

        self.mesh = mp.solutions.face_mesh.FaceMesh(
            max_num_faces=1,
            min_detection_confidence=settings["face_confidence"],
            min_tracking_confidence=settings["face_confidence"],
        )

    def close(self):
        self.mesh.close()

    @staticmethod
    def eye_ratio(points, indices):
        a, b, c, d, e, f = points[list(indices)]
        vertical = np.linalg.norm(b - f) + np.linalg.norm(c - e)
        horizontal = max(2 * np.linalg.norm(a - d), 1e-6)
        return float(vertical / horizontal)

    def draw_features(self, preview, points, ear, mar):
        eye_color = (
            self.ALERT_COLOR if ear < self.ear_threshold else self.NORMAL_COLOR
        )
        mouth_color = (
            self.ALERT_COLOR if mar > self.mar_threshold else self.NORMAL_COLOR
        )

        for indices, color in (
            (self.LEFT_EYE_OUTLINE, eye_color),
            (self.RIGHT_EYE_OUTLINE, eye_color),
            (self.MOUTH_OUTLINE, mouth_color),
        ):
            contour = np.rint(points[list(indices)]).astype(np.int32)
            cv2.polylines(
                preview,
                [contour],
                isClosed=True,
                color=color,
                thickness=2,
                lineType=cv2.LINE_AA,
            )

    def analyze(self, frame, preview=None):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = self.mesh.process(rgb)
        if not result.multi_face_landmarks:
            return None

        height, width = frame.shape[:2]
        landmarks = result.multi_face_landmarks[0].landmark
        points = np.asarray(
            [(point.x * width, point.y * height) for point in landmarks],
            dtype=np.float64,
        )

        left_ear = self.eye_ratio(points, self.LEFT_EYE)
        right_ear = self.eye_ratio(points, self.RIGHT_EYE)
        ear = (left_ear + right_ear) / 2

        mouth_width = max(np.linalg.norm(points[78] - points[308]), 1e-6)
        mar = float(np.linalg.norm(points[13] - points[14]) / mouth_width)

        if preview is not None:
            self.draw_features(preview, points, ear, mar)

        camera = np.array([
            [width, 0, width / 2],
            [0, width, height / 2],
            [0, 0, 1],
        ], dtype=np.float64)

        ok, rotation, _translation = cv2.solvePnP(
            self.FACE_MODEL,
            points[self.POSE_LANDMARKS],
            camera,
            np.zeros(4),
        )
        if not ok:
            return FaceObservation(ear, mar, None, None)

        matrix, _ = cv2.Rodrigues(rotation)
        pitch, yaw, _roll = cv2.RQDecomp3x3(matrix)[0]
        return FaceObservation(ear, mar, float(yaw), float(pitch))