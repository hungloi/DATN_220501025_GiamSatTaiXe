"""Evaluate image-level action signals at runtime, including the phone region filter."""
import csv
from pathlib import Path
import sys
import cv2
from ultralytics import YOLO
from app.monitoring.detection_filter import invalid_phone_region

def main():
    root = Path(sys.argv[1])
    model = YOLO(sys.argv[2])
    for split in ['valid','test']:
        files = sorted((root/split/'images').glob('*.jpg'))
        print(split,len(files),flush=True)
        with open(f'{sys.argv[3]}-{split}.csv','w',newline='') as out:
            w = csv.writer(out)
            w.writerow(['phone','smoke','score_phone','score_smoke'])
            for start in range(0,len(files),16):
                batch = files[start:start+16]
                images = [cv2.imread(str(p)) for p in batch]
                results = model.predict(images, rect=False, device=0, imgsz=416, conf=.1, iou=.45, verbose=False)
                for p,r in zip(batch,results):
                    labels = {int(l.split()[0]) for l in (root/split/'labels'/(p.stem+'.txt')).read_text().splitlines() if l}
                    scores = {4:0.,7:0.}
                    for *box,score,c in r.boxes.data.cpu().tolist():
                        if c in scores and not (c==4 and invalid_phone_region(box,*r.orig_shape[::-1])):
                            scores[c] = max(scores[c],score)
                    w.writerow([int(4 in labels),int(7 in labels),*scores.values()])
                if start%320==0:
                    print(start,flush=True)

if __name__ == '__main__':
    main()
