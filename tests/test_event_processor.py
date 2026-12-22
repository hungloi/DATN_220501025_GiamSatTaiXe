import unittest

from app.monitoring.event_processor import EventProcessor


class EventProcessorTests(unittest.TestCase):
    def test_object_dropouts_do_not_count_as_evidence(self):
        for kind in ("PhoneUse", "Smoking"):
            processor = EventProcessor({kind: 1.5}, 1.2)
            for t in (0, .5, .7, .9, 1.5):
                self.assertFalse(list(processor.update({} if t == .7 else {kind: .7}, t)))
            self.assertEqual(len(list(processor.update({kind: .7}, 1.8))), 1)

    def test_exact_release_boundary_with_decimal_video_timestamps(self):
        processor = EventProcessor({"EyesClosed": 2}, 1.2)
        events = []
        for t in (16.4, 17.4, 18.4, 19.4, 19.6, 20.8, 21.8, 22.8):
            events.extend(processor.update({"EyesClosed": None}, t))
        self.assertEqual([e.duration for e in events], [2, 2])

    def test_timing_scenarios(self):
        from training.check_scenarios import scenarios
        for kind, hz, expected, actual in scenarios():
            with self.subTest(kind=kind, hz=hz, expected=expected):
                self.assertEqual(actual, expected)

    def test_yawn_partial_closure_and_full_closure(self):
        for partial in (False, True):
            processor = EventProcessor({"Yawning": 2}, 1.2)
            events = []
            for t in (0, .9, 1, 1.6, 2.1, 2.6):
                signals = {} if t == 1 else {"Yawning": None}
                events.extend(processor.update(signals, t, mouth_open=partial or t != 1))
            self.assertEqual(len(events), int(partial))
            if partial:
                self.assertAlmostEqual(events[0].duration, 2)

    def test_brief_drink_dropout_excludes_missing_time(self):
        processor = EventProcessor({"Drinking": 1.5}, 1.2)
        for t in (0, .5, .7, .9, 1.5):
            self.assertFalse(list(processor.update({} if t == .7 else {"Drinking": .7}, t)))
        self.assertEqual(len(list(processor.update({"Drinking": .7}, 1.8))), 1)

    def test_long_drink_dropout_restarts(self):
        processor = EventProcessor({"Drinking": 1.5}, 1.2)
        for t in (0, .5, .7, 1.1, 1.9):
            self.assertFalse(list(processor.update({} if t == .7 else {"Drinking": .7}, t)))

    def test_confirms_once_until_signal_has_cleared(self):
        processor = EventProcessor({"PhoneUse": 1.5}, 1.2)
        self.assertFalse(list(processor.update({"PhoneUse": 0.7}, 0)))
        self.assertFalse(list(processor.update({"PhoneUse": 0.8}, 0.8)))
        events = list(processor.update({"PhoneUse": 0.9}, 1.5))
        self.assertEqual([event.kind for event in events], ["PhoneUse"])
        self.assertFalse(list(processor.update({"PhoneUse": 0.8}, 2)))
        self.assertFalse(list(processor.update({}, 3.3)))
        self.assertFalse(list(processor.update({"PhoneUse": 0.8}, 3.5)))

    def test_completed_turn_sequence_is_instant(self):
        processor = EventProcessor({"RepeatedHeadTurns": 0}, 1.2)
        events = list(processor.update({"RepeatedHeadTurns": None}, 6))
        self.assertEqual(len(events), 1)
