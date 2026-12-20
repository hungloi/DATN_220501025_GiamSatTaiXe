"""Score one fully annotated session. Times are seconds from source start."""
import argparse
import csv
from collections import Counter
from math import isfinite
from pathlib import Path


def score(events, annotations, duration):
    if not isfinite(duration) or duration <= 0:
        raise ValueError("Invalid observation time")
    windows = {}
    counts = Counter()
    for row in annotations:
        kind = row["kind"].strip()
        start, end = float(row["start_s"]), float(row["end_s"])
        if not kind or not 0 <= start < end <= duration:
            raise ValueError(f"Invalid annotation: {row}")
        group = windows.setdefault(kind, [])
        if any(start < b and end > a for a, b in group):
            raise ValueError(f"Overlapping windows for {kind}")
        group.append((start, end))
        counts["expected"] += 1
    seen = set()
    for row in events:
        kind, moment = row["kind"].strip(), float(row["confirmed_s"])
        if not kind or not 0 <= moment <= duration:
            raise ValueError(f"Invalid event: {row}")
        for start, end in windows.get(kind, ()):
            if start <= moment < end:
                key = kind, start
                counts["duplicate" if key in seen else "correct"] += 1
                seen.add(key)
                break
        else:
            counts["false"] += 1
    return dict(seconds=duration, expected=counts["expected"], correct=len(seen),
                missed=counts["expected"] - len(seen), duplicate=counts["duplicate"],
                false_alerts=counts["false"], false_per_hour=round(counts["false"] * 3600 / duration, 3))


def read(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream)
        if not set(fields).issubset(rows.fieldnames or []):
            raise ValueError(f"Missing columns in {path}: {fields}")
        return list(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("events", type=Path)
    parser.add_argument("--seconds", type=float, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--normal", action="store_true", help="Reviewed negative control only")
    mode.add_argument("--annotations", type=Path)
    args = parser.parse_args()
    labels = [] if args.normal else read(args.annotations, ["kind", "start_s", "end_s"])
    if not args.normal and not labels:
        parser.error("Empty annotations. Use --normal only for a verified control.")
    result = score(read(args.events, ["kind", "confirmed_s"]), labels, args.seconds)
    target = args.events.with_suffix(".score.csv")
    with target.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=result)
        writer.writeheader()
        writer.writerow(result)
    print(target, result)


if __name__ == "__main__":
    main()
