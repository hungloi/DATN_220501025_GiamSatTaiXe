from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


@dataclass(frozen=True)
class FaceObservation:
    ear: float
    mar: float
    yaw: float | None
    pitch: float | None
    points: np.ndarray | None = None

    def summary(self):
        def angle(value):
            return "—" if value is None else f"{value:+.1f}°"
        return (f"EAR {self.ear:.2f}   MAR {self.mar:.2f}   "
                f"Yaw {angle(self.yaw)}   Pitch {angle(self.pitch)}")


class FaceAnalysis:
    FACE_STATES = ("EyesClosed", "Yawning", "RepeatedHeadTurns", "Distracted", "HeadTurn")
    ACTIVITIES = ("PhoneUse", "Smoking", "Drinking", "Eating")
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
    # Trace the outer lips so the contour remains visible when the mouth is closed.
    MOUTH_OUTLINE = (
        61, 185, 40, 39, 37, 0, 267, 269, 270, 409,
        291, 375, 321, 405, 314, 17, 84, 181, 91, 146,
    )

    FACE_OVAL = (10, 152, 234, 454, 93, 323, 172, 397, 127, 356)
    BELT_STYLES = {
        "fastened": ("Đã thắt dây", (66, 213, 132)),
        "not_seen": ("Chưa thấy thắt dây", (44, 173, 255)),
    }
    STATUS_STYLES = {
        "EyesClosed": ("Dấu hiệu nhắm mắt", (91, 193, 255)),
        "Yawning": ("Ngáp", (70, 111, 255)),
        "HeadTurn": ("Quay hoặc cúi đầu", (246, 218, 45)),
        "Distracted": ("Mất tập trung", (255, 221, 52)),
        "RepeatedHeadTurns": ("Quay đầu qua lại", (246, 218, 45)),
        "PhoneUse": ("Điện thoại", (123, 132, 255)),
        "Smoking": ("Hút thuốc", (165, 200, 95)),
        "Drinking": ("Uống nước", (209, 133, 56)),
        "Eating": ("Ăn uống", (177, 95, 154)),
        "Alert": ("Tỉnh táo", (191, 216, 111)),
        "Unknown": ("Đang theo dõi", (210, 191, 160)),
    }

    POSE_LANDMARKS = [1, 152, 33, 263, 61, 291]
    FACE_MODEL = np.array([
        (0, 0, 0),
        (0, 63, -12),
        (-43, -32, -26),
        (43, -32, -26),
        (-28, 29, -24),
        (28, 29, -24),
    ], dtype=np.float64)

    def __init__(self, settings, static_image=False):
        import mediapipe as mp

        self.fonts = {}

        self.mesh = mp.solutions.face_mesh.FaceMesh(
            static_image_mode=static_image,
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

    @classmethod
    def belt_state(cls, observation, shape, score):
        if score is not None:
            return "fastened"
        if observation is None:
            return "unknown"
        height, width = shape[:2]
        oval = observation.points[list(cls.FACE_OVAL)]
        (left, top), (right, chin) = oval.min(axis=0), oval.max(axis=0)
        face_width = right - left
        chest_in_frame = (
            top >= 0
            and left - 0.35 * face_width >= 0
            and right + 0.35 * face_width < width
            and chin + 0.85 * (chin - top) < height
        )
        return "not_seen" if chest_in_frame else "unknown"

    @classmethod
    def face_states(cls, observation, signals):
        states = [kind for kind in cls.FACE_STATES if kind in signals]
        if not states:
            has_pose = observation is not None and observation.yaw is not None
            states.append("Alert" if has_pose else "Unknown")
        return states

    def draw_overlay(self, preview, observation, signals, belt):
        points = observation.points
        height, width = preview.shape[:2]
        oval = points[list(self.FACE_OVAL)]
        minimum, maximum = oval.min(axis=0), oval.max(axis=0)
        padding = (maximum - minimum) * (0.10, 0.12)
        x1, y1 = np.clip(np.floor(minimum - padding), 0, (width - 1, height - 1)).astype(int)
        x2, y2 = np.clip(np.ceil(maximum + padding), 0, (width - 1, height - 1)).astype(int)

        states = self.face_states(observation, signals)
        frame_color = self.STATUS_STYLES[states[0]][1]
        # Activity names and scores are drawn at their own YOLO boxes.
        if states == ["Alert"] and any(k in signals for k in self.ACTIVITIES):
            states.clear()
        thickness = max(1, min(3, round(min(width, height) / 320)))
        corner = min(24, (x2 - x1) // 4, (y2 - y1) // 4)
        for x, dx in ((x1, corner), (x2, -corner)):
            for y, dy in ((y1, corner), (y2, -corner)):
                bracket = np.array(((x + dx, y), (x, y), (x, y + dy)), dtype=np.int32)
                cv2.polylines(preview, [bracket], False, (34, 23, 15), thickness + 2, cv2.LINE_AA)
                cv2.polylines(preview, [bracket], False, frame_color, thickness, cv2.LINE_AA)
        eye_color = self.STATUS_STYLES["EyesClosed"][1] if "EyesClosed" in signals else (121, 238, 105)
        mouth_color = self.STATUS_STYLES["Yawning"][1] if "Yawning" in signals else (249, 218, 79)
        contours = (
            (self.LEFT_EYE_OUTLINE, eye_color),
            (self.RIGHT_EYE_OUTLINE, eye_color),
            (self.MOUTH_OUTLINE, mouth_color),
        )
        for indices, color in contours:
            contour = np.rint(points[list(indices)]).astype(np.int32)
            cv2.polylines(
                preview,
                [contour],
                isClosed=True,
                color=color,
                thickness=thickness,
                lineType=cv2.LINE_AA,
            )

        if "Distracted" in signals or "HeadTurn" in signals or "RepeatedHeadTurns" in signals:
            nose = tuple(np.rint(points[168]).astype(int))
            cv2.circle(preview, nose, thickness + 1, self.STATUS_STYLES["Distracted"][1], -1, cv2.LINE_AA)

        font_size = max(11, min(28, round(min(width, height) / 29)))
        if font_size not in self.fonts:
            try:
                self.fonts[font_size] = ImageFont.truetype("segoeuib.ttf", font_size)
            except OSError:
                self.fonts[font_size] = ImageFont.load_default(size=font_size)
        font = self.fonts[font_size]
        labels = []
        for kind in states:
            label, color = self.STATUS_STYLES[kind]
            score = signals.get("Distracted") if kind == "Distracted" else None
            if score is not None:
                label += f" {score:.0%}"
            labels.append((label, color))
        if belt in self.BELT_STYLES:
            labels.append(self.BELT_STYLES[belt])

        if not labels:
            return
        label_height = sum(font.getmetrics()) + 5
        stack_height = label_height * len(labels) - 2
        if y1 >= stack_height + 4:
            top = y1 - stack_height - 4
            labels.reverse()
        else:
            top = max(0, min(y2 + 4, height - stack_height))
        bottom = min(height, top + stack_height)
        strip = Image.fromarray(cv2.cvtColor(preview[top:bottom], cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(strip)
        x = min(x1, max(0, width - max(round(font.getlength(label)) + 20 for label, _ in labels)))
        for row, (label, color) in enumerate(labels):
            label_width = min(width - x, round(font.getlength(label)) + 20)
            y = row * label_height
            draw.rounded_rectangle(
                (x, y, x + label_width - 1, y + label_height - 3), radius=4, fill="#152230",
            )
            draw.rectangle((x + 4, y + 5, x + 6, y + label_height - 8), fill=color[::-1])
            draw.text((x + 11, y + 3), label, font=font, fill=color[::-1], anchor="lt")
        preview[top:bottom] = cv2.cvtColor(np.asarray(strip), cv2.COLOR_RGB2BGR)

    def analyze(self, frame):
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
            return FaceObservation(ear, mar, None, None, points)

        matrix, _ = cv2.Rodrigues(rotation)
        pitch, yaw, _roll = cv2.RQDecomp3x3(matrix)[0]
        return FaceObservation(ear, mar, float(yaw), float(pitch), points)
