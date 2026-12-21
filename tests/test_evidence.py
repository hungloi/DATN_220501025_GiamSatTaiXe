"""Cross-check the published aggregates against the individual measurements."""
import csv
import json
from pathlib import Path
from statistics import mean
import unittest

from training.score_events import score
from training.video_audit import CASES


RESULTS = Path(__file__).resolve().parents[1] / "docs" / "results"


def rows(name):
    with (RESULTS / name).open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


class EvidenceChecks(unittest.TestCase):
    def test_model_averages_and_rounding(self):
        meta = json.loads((RESULTS / "test-416.json").read_text())
        data = rows("test-416.csv")
        self.assertEqual(meta["split"], "test")
        self.assertEqual([r["class"] for r in data], ["all", *meta["classes"]])
        reference = {r["class"]: r for r in rows("yolo-test.csv")
                     if int(r["input_px"]) == meta["image_size"]}
        for key in ("precision", "recall", "F1", "mAP50", "mAP50-95"):
            self.assertAlmostEqual(float(data[0][key]), mean(float(r[key]) for r in data[1:]))
            for r in data:
                self.assertEqual(round(float(r[key]), 6), float(reference[r["class"]][key]))

    def test_video_windows(self):
        before = rows("video-review.csv")
        after = rows("video-review-115.csv")
        keys = ("case", "kind", "seconds", "expected", "source_sha256")
        self.assertEqual([[r[k] for k in keys] for r in before],
                         [[r[k] for k in keys] for r in after])
        for data in (before, after):
            self.check_windows(data)

    def check_windows(self, data):
        self.assertEqual({r["case"] for r in data}, {case[0] for case in CASES})
        for case, _, start, stop, labels in CASES:
            checked = [r for r in data if r["case"] == case]
            self.assertEqual(sorted(r["kind"] for r in checked),
                             sorted({k for k, _, _ in labels}) or ["all"])
            for r in checked:
                seconds = float(r["seconds"])
                scale = seconds / (stop - start)
                annotations = [dict(kind=k, start_s=(a-start)*scale, end_s=(b-start)*scale)
                               for k, a, b in labels if k == r["kind"]]
                events = [dict(kind=e.split("@")[0], confirmed_s=e.split("@")[1])
                          for e in r["confirmed_s"].split()]
                result = score(events, annotations, seconds)
                for key in ("expected", "correct", "missed", "duplicate", "false_alerts"):
                    self.assertEqual(result[key], int(r[key]), (case, r["kind"], key))

    def test_still_trials(self):
        data = rows("held-images.csv")
        self.assertEqual(len({r["sample_sha256"] for r in data}), len(data))
        for r in data:
            expected = {r["target"]} - {"SafeDriving"}
            events = r["confirmed"].split()
            detected = set(events)
            self.assertEqual(int(r["hit"]), len(expected & detected))
            self.assertEqual(int(r["miss"]), len(expected - detected))
            self.assertEqual(int(r["extra"]), len(detected - expected))
            self.assertEqual(int(r["duplicate"]), len(events) - len(detected))

    def test_frame_rates(self):
        for r in rows("webcam-416.csv") + rows("performance.csv") + rows("soak-session.csv"):
            actual = int(r["frames"]) / float(r["seconds"])
            self.assertAlmostEqual(actual, float(r["processed_fps"]), delta=0.006)

    def test_long_session(self):
        session, = rows("soak-session.csv")
        trace = rows("soak.csv")
        self.assertGreaterEqual(float(session["seconds"]), 1800)
        for previous, current in zip(trace, trace[1:]):
            for key in ("elapsed_s", "frames", "ui", "yolo"):
                self.assertGreater(float(current[key]), float(previous[key]))
        for key in ("frames", "events"):
            self.assertEqual(trace[-1][key], session[key])
        n = len(rows("soak-events.csv"))
        self.assertEqual(n, int(session["events"]))
        log = (RESULTS / "soak-completion.txt").read_text(encoding="utf-8-sig")
        self.assertEqual(log.splitlines()[-2:], [f"records {n} photos {n} clips {n}", "complete"])
