"""YOLO11 detection for the portable Windows build."""

import json
import logging

import cv2
import numpy as np


LOGGER = logging.getLogger(__name__)
GPU = "DmlExecutionProvider"
CPU = "CPUExecutionProvider"


def decode_predictions(output, labels, confidence, iou):
    """Decode [batch, 4 + classes, anchors] into class, confidence and xyxy."""
    rows = output[0].T
    if rows.shape[1] != 4 + len(labels):
        raise ValueError("Đầu ra mô hình không khớp danh sách hành vi.")
    scores = rows[:, 4:].max(axis=1)
    valid = scores > confidence
    if not valid.any():
        return []
    scores = scores[valid]
    rows = rows[valid]
    classes = rows[:, 4:].argmax(axis=1)
    boxes = rows[:, :4].copy()
    boxes[:, :2] -= boxes[:, 2:] / 2
    # Suppress only within a class. Keep the same 300-box cap as YOLO.
    keep = cv2.dnn.NMSBoxesBatched(
        boxes.tolist(), scores.tolist(), classes.tolist(), confidence, iou,
    )
    boxes[:, 2:] += boxes[:, :2]
    return [(labels[classes[i]], float(scores[i]), boxes[i].tolist())
            for i in np.asarray(keep).reshape(-1)[:300]]


class OnnxDetector:
    def __init__(self, weights, settings):
        import onnxruntime as ort

        self.weights = str(weights)
        self.settings = settings
        self.options = ort.SessionOptions()
        self.options.enable_mem_pattern = False
        self.options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        self.options.intra_op_num_threads = 4
        size = settings["image_size"]
        for key, value in (("batch", 1), ("height", size), ("width", size)):
            self.options.add_free_dimension_override_by_name(key, value)
        device = str(settings["device"])
        self.session = None
        if device.isdecimal() and GPU in ort.get_available_providers():
            try:
                self.open_session([(GPU, {"device_id": int(device)}), CPU])
            except Exception:
                LOGGER.warning("Không thể khởi tạo DirectML, chuyển sang CPU.", exc_info=True)
        if self.session is None:
            self.open_session([CPU])
        self.labels = json.loads(self.session.get_modelmeta().custom_metadata_map["labels"])

    def open_session(self, providers):
        import onnxruntime as ort

        session = ort.InferenceSession(self.weights, sess_options=self.options, providers=providers)
        self.input_name = session.get_inputs()[0].name
        self.provider = session.get_providers()[0]
        self.session = session
        LOGGER.info("YOLO11n: %s", self.provider)

    def predict(self, canvas):
        image = cv2.dnn.blobFromImage(canvas, 1 / 255.0, swapRB=True)
        try:
            output = self.session.run(None, {self.input_name: image})[0]
        except Exception:
            if self.provider != GPU:
                raise
            LOGGER.warning("DirectML không xử lý được khung hình, thử lại bằng CPU.", exc_info=True)
            self.open_session([CPU])
            output = self.session.run(None, {self.input_name: image})[0]
        return decode_predictions(output, self.labels, self.settings["confidence"], self.settings["iou"])
