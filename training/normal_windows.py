"""Re-run a hash-checked Normal cohort locally without recording or notifications."""
import csv
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import file_digest
import cv2
from training.audit_clips import audit
from app.config import default_settings
from app.monitoring.detector import DriverDetector
from app.monitoring.source_worker import SourceWorker
from app.storage.event_store import EventStore


def main():
    cv2.setNumThreads(1)
    cfg = dict(default_settings(), image_size=416, device="cpu")
    detector = DriverDetector("build/onnx/best.onnx", cfg)
    with Path(sys.argv[1]).open(encoding="utf-8-sig") as f:
        rows = [row for row in csv.DictReader(f) if row["group"] == "Normal"]
    assert len(set(row["sha256"] for row in rows)) == len(rows)
    with TemporaryDirectory() as tmp, open(sys.argv[3], "x", newline="") as out:
        worker = SourceWorker(cfg, EventStore(tmp))
        writer = csv.writer(out)
        writer.writerow(["group","file","sha256","stride","frames","fps","seconds","samples","dark","face_samples","event_count","events"])
        for i, row in enumerate(rows):
            path = Path(sys.argv[2]) / row["file"]
            with path.open('rb') as stream:
                assert file_digest(stream, "sha256").hexdigest() == row["sha256"]
            stride = int(row["stride"])
            result = audit(path, worker, detector, cfg, stride)
            writer.writerow(["Normal", path.name, row["sha256"], stride, *result])
            out.flush()
            print(i+1, result[-1], flush=True)


if __name__ == "__main__":
    main()
