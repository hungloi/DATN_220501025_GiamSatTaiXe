import unittest
from unittest.mock import patch

import numpy as np

from app.monitoring.seatbelt import BeltTracker


class BeltTests(unittest.TestCase):
    def setUp(self):
        self.frame = np.zeros((360, 480, 3), dtype=np.uint8)
        self.tracker = BeltTracker()

    def sample(self, t, score=None):
        return self.tracker.update(self.frame, None, score, t, True)

    def test_intermittent_false_hits_stay_unknown(self):
        for i in range(20):
            self.assertEqual(self.sample(i / 4, .93 if i % 2 else None), "unknown")

    def test_stable_detection_survives_short_dropout_and_expires(self):
        states = [self.sample(i / 4, .8) for i in range(5)]
        self.assertEqual(states, ["unknown"] * 3 + ["visible"] * 2)
        self.assertEqual(self.sample(1.25), "visible")
        self.assertEqual(self.sample(1.5), "visible")
        self.assertEqual(self.sample(1.75), "visible")
        self.assertEqual(self.sample(2), "visible")
        self.assertEqual(self.sample(2.25), "unknown")

    def test_cached_prediction_cannot_confirm_a_belt(self):
        for i in range(11):
            self.assertEqual(self.sample(i / 30, .9), "unknown")

    def test_gap_clears_evidence(self):
        for i in range(4):
            self.sample(i / 4, .98)
        self.assertEqual(self.sample(3, .98), "unknown")

    def test_stills_distinguish_uncertainty_from_visible_strap(self):
        for score, expected in [(None, "unknown"), (.31, "unknown"), (.87, "visible")]:
            self.assertEqual(self.tracker.update(self.frame, None, score, 0, False), expected)
        with patch("app.monitoring.seatbelt.strap_candidate", return_value=True):
            self.assertEqual(self.tracker.update(self.frame, None, None, 0, False), "possible")
