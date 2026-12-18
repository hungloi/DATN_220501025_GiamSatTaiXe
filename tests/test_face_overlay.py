import unittest

import numpy as np

from app.monitoring.face_analysis import FaceAnalysis, FaceObservation


class FaceOverlayTests(unittest.TestCase):
    def setUp(self):
        self.face = FaceAnalysis.__new__(FaceAnalysis)
        self.face.fonts = {}
        points = np.zeros((468, 2))
        for indices, center, radii in (
            (self.face.FACE_OVAL, (160, 150), (80, 90)),
            (self.face.LEFT_EYE_OUTLINE, (125, 125), (15, 6)),
            (self.face.RIGHT_EYE_OUTLINE, (195, 125), (15, 6)),
            (self.face.MOUTH_OUTLINE, (160, 190), (22, 7)),
        ):
            angle = np.linspace(0, 2 * np.pi, len(indices), endpoint=False)
            points[list(indices)] = center + radii * np.column_stack((np.cos(angle), np.sin(angle)))
        self.observation = FaceObservation(.3, .1, 0, 0, points)

    def render(self, signals):
        frame = np.zeros((320, 320, 3), dtype=np.uint8)
        self.face.draw_overlay(frame, self.observation, signals, "unknown")
        return frame

    def test_eye_and_lip_contours_visible_without_alerts(self):
        frame = self.render({})
        self.assertTrue(frame[115:135, 100:150].any())
        self.assertTrue(frame[115:135, 170:220].any())
        self.assertTrue(frame[180:200, 130:190].any())

    def test_eye_and_mouth_alerts_change_colors_independently(self):
        normal = self.render({})
        eyes = self.render({"EyesClosed": None})
        yawn = self.render({"Yawning": None})
        self.assertFalse(np.array_equal(normal[115:135], eyes[115:135]))
        self.assertTrue(np.array_equal(normal[180:200], eyes[180:200]))
        self.assertFalse(np.array_equal(normal[180:200], yawn[180:200]))
        self.assertTrue(np.array_equal(normal[115:135], yawn[115:135]))
