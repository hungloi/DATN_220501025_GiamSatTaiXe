"""Aggregate paired image scores after inference. No threshold search on test."""
import csv
from pathlib import Path

from training.thresholds import scores

if __name__ == "__main__":
    runs = [("PT", split, 416, f"base116-{split}") for split in ("valid", "test")]
    runs.extend(("ONNX", "test", size, f"onnx-{size}") for size in (416, 320, 480))
    summary = []
    for model, split, size, file in runs:
        with (Path("build") / (file + ".csv")).open() as f:
            reader = csv.reader(f)
            next(reader)
            rows = [list(map(float, row)) for row in reader]
        assert len(rows) == (2053 if split == "valid" else 1952)
        for index, (label, old) in enumerate([("PhoneUse", .50), ("Smoking", .45)]):
            for threshold in (old, .30):
                tp, fp, fn, f1 = scores(rows, index, threshold)
                summary.append([model, split, size, label, threshold, len(rows), tp, fp, fn,
                                round(tp/(tp+fp), 5), round(tp/(tp+fn), 5), f1])
    with Path("docs/results/actions-116.csv").open("w", newline="") as fp:
        w = csv.writer(fp)
        w.writerow(["model","split","size","action","threshold","images","TP","FP","FN",
                    "precision","recall","F1"])
        w.writerows(summary)
