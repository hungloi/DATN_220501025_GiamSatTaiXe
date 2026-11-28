import argparse
from pathlib import Path

from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description="Đánh giá YOLO11n trên tập test.")
    parser.add_argument("data", type=Path, help="Tệp data.yaml của dataset")
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()

    data = args.data.resolve()
    weights = ROOT / "models" / "yolo11n" / "best.pt"
    for path in (data, weights):
        if not path.is_file():
            parser.error(f"Không tìm thấy: {path}")

    metrics = YOLO(str(weights)).val(
        data=str(data), split="test", imgsz=640, device=args.device, plots=True,
        project=str(ROOT / "training" / "yolo11n" / "test_results"),
        name="evaluation",
    )
    print(f"mAP50: {metrics.box.map50:.4f}")
    print(f"mAP50–95: {metrics.box.map:.4f}")
    print(f"Thư mục kết quả: {metrics.save_dir}")


if __name__ == "__main__":
    main()