import argparse
import csv
import hashlib
import json
import numpy as np
import ultralytics
from pathlib import Path

from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description="Đánh giá YOLO11n trên tập test.")
    parser.add_argument("data", type=Path, help="Tệp data.yaml của dataset")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--size", type=int, default=640, choices=[320, 416, 480, 640, 800, 960, 1280])
    args = parser.parse_args()

    data = args.data.resolve()
    weights = ROOT / "models" / "yolo11n" / "best.pt"
    for path in (data, weights):
        if not path.is_file():
            parser.error(f"Không tìm thấy: {path}")

    metrics = YOLO(str(weights)).val(
        data=str(data), split="test", imgsz=args.size, device=args.device, plots=True,
        batch=args.batch, workers=0,
        project=str(ROOT / "training" / "yolo11n" / "test_results"),
        name="evaluation",
    )
    box = metrics.box
    with (metrics.save_dir / "metrics.csv").open("w", newline="", encoding="utf-8-sig") as output:
        writer = csv.writer(output)
        writer.writerow(["class", "precision", "recall", "F1", "mAP50", "mAP50-95"])
        writer.writerow(["all", box.mp, box.mr, np.mean(box.f1), box.map50, box.map])
        for i, cls in enumerate(box.ap_class_index):
            writer.writerow([metrics.names[int(cls)], box.p[i], box.r[i], box.f1[i],
                             box.ap50[i], box.ap[i]])
    metadata = dict(weights_sha256=hashlib.sha256(weights.read_bytes()).hexdigest(),
                    split="test", image_size=args.size, batch=args.batch, device=args.device,
                    ultralytics=ultralytics.__version__, instances=int(sum(metrics.nt_per_class)))
    (metrics.save_dir / "evaluation.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(f"mAP50: {metrics.box.map50:.4f}")
    print(f"mAP50–95: {metrics.box.map:.4f}")
    print(f"Thư mục kết quả: {metrics.save_dir}")


if __name__ == "__main__":
    main()
