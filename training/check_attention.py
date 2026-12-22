"""Generate timing fixtures for Python and training/Replay.java. No camera required."""
import csv
from pathlib import Path
from types import SimpleNamespace

from app.config import default_settings
from app.monitoring.attention_tracker import AttentionTracker
from training.compare_attention import counts


def sample(case, t):
    ear, mar = .30, .12
    if case == "blink":
        ear = .12 if t % 1.5 < .20 else .30
    elif case == "speech":
        mar = .48 if t % .6 < .35 else .12
    elif case == "partial":
        mar = .32
    elif case == "yawn" and 2 <= t < 5:
        mar = .33 if t % 1 > .75 else .39
    elif case == "eyes" and 2 <= t < 5:
        ear = .228
    elif case == "jitter" and 2 <= t < 4.4:
        ear = .249 if 3 <= t < 3.18 else .15
    elif case == "reopen" and 2 <= t < 5:
        ear = .32 if 3 <= t < 3.25 else .14
    elif case == "borderline" and 2 <= t < 5:
        ear = .15 if t < 2.6 else .249
    elif case == "lost":
        if 3 <= t < 3.5:
            return None
        ear = .10 if 2 <= t < 4.5 else .30
    return SimpleNamespace(ear=ear, mar=mar, yaw=0, pitch=0)


if __name__ == "__main__":
    with Path("build/timing118.csv").open("w", newline="") as f, Path("build/expected118.csv").open("w", newline="") as out:
        w, expected = csv.writer(f), csv.writer(out)
        expected.writerow(["sample", "eyes_after", "yawn_after"])
        cfg = default_settings()
        for hz in (7, 8, 10, 15, 24, 30):
            for case in ("blink", "speech", "partial", "yawn", "eyes", "lost", "jitter", "reopen", "borderline"):
                name = f"{case}_{hz}"
                samples = [(i/hz, sample(case, i/hz), False) for i in range(7*hz)]
                result = list(counts(samples, AttentionTracker, cfg))
                target = [int(case in ("eyes", "jitter")), int(case == "yawn")]
                if result != target:
                    raise AssertionError((name, result, target))
                expected.writerow([name, *target])
                for t, face, dark in samples:
                    w.writerow([name, t, face.ear if face else "NaN", face.mar if face else "NaN", 0])
        print("54 timing cases passed")
