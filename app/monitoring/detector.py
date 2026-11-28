import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from ultralytics import YOLO

from app.config import LABELS
from app.monitoring.detection_filter import (
    Detection, invalid_phone_region, restore_bounds, suppress_overlaps,
)


class DriverDetector:
    def __init__(self, weights, settings):
        self.model = YOLO(str(weights))
        self.settings = settings
        try:
            self.font = ImageFont.truetype("segoeui.ttf", 16)
        except OSError:
            self.font = ImageFont.load_default(size=16)

    def predict(self, frame, monitor=False):
        size = self.settings["image_size"]
        height, width = frame.shape[:2]
        scale = min(size / width, size / height)
        resized_width = max(1, round(width * scale))
        resized_height = max(1, round(height * scale))
        left = (size - resized_width) // 2
        top = (size - resized_height) // 2

        canvas = np.full((size, size, 3), 128, dtype=np.uint8)
        canvas[top:top + resized_height, left:left + resized_width] = cv2.resize(
            frame, (resized_width, resized_height),
        )
        result = self.model.predict(
            canvas, imgsz=size, conf=self.settings["confidence"], iou=self.settings["iou"],
            device=self.settings["device"], verbose=False,
        )[0]
        if result.boxes is None or not len(result.boxes):
            return {}, frame

        boxes = result.boxes.cpu()
        detections = []
        for class_id, score, raw in zip(
            boxes.cls.tolist(), boxes.conf.tolist(), boxes.xyxy.tolist(),
        ):
            kind = result.names[int(class_id)]
            if kind == "SafeDriving":
                continue
            bounds = restore_bounds(
                raw, left, top, resized_width / width, resized_height / height, width, height,
            )
            if bounds is None:
                continue
            if monitor and kind == "PhoneUse" and invalid_phone_region(bounds, width, height):
                continue
            detections.append(Detection(kind, score, bounds))

        selected = suppress_overlaps(detections, self.settings["iou"])
        if not selected:
            return {}, frame

        image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(image)
        signals = {}
        for item in selected:
            threshold = self.settings["event_confidence"].get(
                item.kind, self.settings["confidence"],
            )
            if item.confidence >= threshold:
                signals[item.kind] = max(item.confidence, signals.get(item.kind, 0.0))

            x1, y1, x2, y2 = map(round, item.bounds)
            color = "#9ac5eb" if item.kind == "Seatbelt" else "#ffc15b"
            draw.rectangle((x1, y1, x2, y2), outline=color, width=2)
            text = f"{LABELS.get(item.kind, item.kind)} {item.confidence:.0%}"
            label_width = min(width, round(draw.textlength(text, font=self.font)) + 10)
            x = max(0, min(x1, width - label_width))
            y = max(0, y1 - 22)
            draw.rectangle((x, y, x + label_width, y + 22), fill=color)
            draw.text((x + 5, y + 2), text, font=self.font, fill="#18212a")

        return signals, cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)