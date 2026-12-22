import unittest
from types import SimpleNamespace

from app.monitoring.attention_tracker import AttentionTracker


def face(yaw, pitch=0, ear=0.30, mar=0.20):
    return SimpleNamespace(ear=ear, mar=mar, yaw=yaw, pitch=pitch)


class AttentionTests(unittest.TestCase):
    def setUp(self):
        self.tracker = AttentionTracker({
            "ear": 0.19,
            "mar": 0.55,
            "yaw": 30,
            "pitch": 25,
            "attention_yaw": 20,
            "attention_pitch": 16,
            "head_turn_window": 10,
            "head_turn_count": 2,
        })

    def test_adaptive_eye_threshold_resets_after_face_loss(self):
        for i in range(13):
            self.tracker.update(face(0, ear=.31), None, i * .15)
        self.assertIn("EyesClosed", self.tracker.update(face(0, ear=.21), None, 2))
        self.tracker.update(None, None, 2.1)
        self.assertNotIn("EyesClosed", self.tracker.update(face(0, ear=.21), None, 2.2))

    def test_yawn_requires_repeated_readings_to_hold(self):
        self.tracker.settings["mar"] = .36
        def active(t, mar):
            return "Yawning" in self.tracker.update(face(0, mar=mar), None, t)
        self.assertFalse(active(0, .33))
        for t in (.1, .21, .33):
            self.assertTrue(active(t, .38))
        self.assertTrue(active(.49, .33))
        self.assertFalse(active(1.05, .33))
        self.assertFalse(active(1.1, .1))
        self.assertFalse(active(1.2, .33))

    def test_narrow_eyes_and_short_blink(self):
        for i in range(51):
            blink = 20 <= i <= 22
            obs = face(0, ear=.12 if blink else .23)
            self.assertEqual("EyesClosed" in self.tracker.update(obs, None, i / 10), blink)

    def test_custom_thresholds_stay_fixed(self):
        self.tracker.settings.update(ear=.20, mar=.50)
        for i in range(15):
            self.tracker.update(face(0, ear=.32, mar=.56), None, i / 10)
        self.assertEqual(self.tracker.update(face(0, ear=.22, mar=.45), None, 1.5), {})

    def test_extra_ear_margin_needs_prior_closure_and_expires(self):
        def low(t, ear, mar=.1):
            return "EyesClosed" in self.tracker.update(face(0, ear=ear, mar=mar), None, t)
        self.assertFalse(low(0, .215))
        for i in range(1, 6):
            self.assertTrue(low(i/10, .13))
        self.assertTrue(low(.62, .215))
        self.assertFalse(low(.9, .215))
        for i in range(10, 15):
            self.assertTrue(low(i/10, .13, .42))
        self.assertFalse(low(1.5, .215))

    def test_loss_and_reopening_cancel_ear_hold(self):
        for interruption in (None, face(0, ear=.3), face(0, ear=float("nan"))):
            for i in range(5):
                self.tracker.update(face(0, ear=.11), None, i/10)
            self.assertNotIn("EyesClosed", self.tracker.update(interruption, None, .5))
            self.assertNotIn("EyesClosed", self.tracker.update(face(0, ear=.215), None, .6))

    def turn_flags(self, angles):
        return [
            "RepeatedHeadTurns" in self.tracker.update(face(yaw), None, time)
            for time, yaw in enumerate(angles)
        ]

    def test_two_opposite_turns_confirm_event(self):
        self.assertEqual(
            self.turn_flags([0, 34, 0, -34, -35]),
            [False, False, False, True, False],
        )

    def test_head_turn_entry_has_noise_margin(self):
        states = ["HeadTurn" in self.tracker.update(face(y), None, i / 25)
                  for i, y in enumerate((31, 34, 31, 29, -31, -36))]
        self.assertEqual(states, [False, True, True, False, False, True])

    def test_opposite_turn_counts_without_neutral_frame(self):
        self.assertEqual(
            self.turn_flags([0, 34, -34]),
            [False, False, True],
        )

    def test_turns_to_same_side_do_not_confirm_event(self):
        self.assertEqual(
            self.turn_flags([0, 34, 0, 35, 0, 36]),
            [False] * 6,
        )

    def test_missing_face_clears_turn_history(self):
        self.tracker.update(face(0), None, 0)
        self.tracker.update(face(34), None, 1)
        self.tracker.update(None, None, 2)

        self.tracker.update(face(0), None, 3)
        signals = self.tracker.update(face(-34), None, 4)

        self.assertNotIn("RepeatedHeadTurns", signals)

    def test_turns_outside_time_window_do_not_combine(self):
        self.tracker.update(face(0), None, 0)
        self.tracker.update(face(34), None, 1)
        self.tracker.update(face(0), None, 11)
        signals = self.tracker.update(face(-34), None, 12)

        self.assertNotIn("RepeatedHeadTurns", signals)

    def test_distraction_requires_pose_and_model_score(self):
        self.assertNotIn("Distracted", self.tracker.update(face(0), 0.8, 0))
        self.assertNotIn("Distracted", self.tracker.update(face(22), None, 1))
        self.assertEqual(self.tracker.update(face(22), 0.8, 2)["Distracted"], 0.8)

    def test_eye_and_mouth_thresholds_produce_signals(self):
        normal = self.tracker.update(face(0), None, 0)
        self.assertNotIn("EyesClosed", normal)
        self.assertNotIn("Yawning", normal)

        signals = self.tracker.update(face(0, ear=0.15, mar=0.65), None, 1)
        self.assertIn("EyesClosed", signals)
        self.assertIn("Yawning", signals)
