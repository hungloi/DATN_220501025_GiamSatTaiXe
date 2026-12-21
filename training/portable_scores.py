"""Score the shared ONNX model on test images with desktop letterboxing."""
import csv
import sys
from pathlib import Path

import cv2

from app.config import load_settings
from app.monitoring.detector import DriverDetector

if __name__ == '__main__':
    cv2.setNumThreads(1)
    root = Path(sys.argv[1]) / "test"
    files = sorted((root / 'images').glob('*.jpg'))
    for size in map(int,sys.argv[2:]):
        detector = DriverDetector("build/onnx/best.onnx", dict(load_settings(),device="cpu",image_size=size))
        with open(f'build/onnx-{size}.csv','w',newline='') as out:
            writer = csv.writer(out)
            writer.writerow(['phone','smoke','score_phone','score_smoke'])
            for i,p in enumerate(files):
                labels = {int(l.split()[0]) for l in (root/'labels'/(p.stem+'.txt')).read_text().splitlines() if l}
                boxes = detector.detections(cv2.imread(str(p)), True)
                scores = [max((b.confidence for b in boxes if b.kind == k),default=0.)
                          for k in ('PhoneUse','Smoking')]
                writer.writerow([int(4 in labels),int(7 in labels),*scores])
                if i%250 == 0:
                    print(size,i,flush=True)
