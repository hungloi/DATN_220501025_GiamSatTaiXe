import unittest

from app.monitoring.event_processor import EventProcessor


class EventProcessorTests(unittest.TestCase):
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