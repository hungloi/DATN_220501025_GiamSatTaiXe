"""Replay alternate sample phases without treating repeats as additional clips."""
import csv
import importlib.util
import pickle
import sys
from pathlib import Path

from app.config import default_settings
from app.monitoring.attention_tracker import AttentionTracker
from training.compare_attention import counts


def main():
    spec = importlib.util.spec_from_file_location("baseline", sys.argv[1])
    baseline = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(baseline)
    cfg = default_settings()
    with open(sys.argv[2], "w", newline="") as out:
        w = csv.writer(out)
        w.writerow(["group", "stride", "offset", "clips", "before", "after", "gains", "losses",
                    "events_before", "events_after"])
        for group, folder in [("Dense", sys.argv[3]), ("Normal", sys.argv[4]),
                              ("Talking", sys.argv[4]), ("Yawning", sys.argv[4])]:
            videos = []
            for path in sorted(Path(folder).glob(group + "_*.pkl")):
                with path.open("rb") as data:
                    videos.append(pickle.load(data)[1])
            if not videos:
                raise ValueError(group)
            for stride in (2, 3):
                for offset in range(stride):
                    results = [(list(counts(seq[offset::stride], baseline.AttentionTracker, cfg))[0],
                                list(counts(seq[offset::stride], AttentionTracker, cfg))[0]) for seq in videos]
                    old, new = zip(*results)
                    w.writerow([group, stride, offset, len(videos), sum(map(bool, old)), sum(map(bool, new)),
                                sum(a == 0 < b for a, b in results), sum(b == 0 < a for a, b in results),
                                sum(old), sum(new)])


if __name__ == "__main__":
    main()
