import random
import pickle
import sys
from pathlib import Path

import cv2
from app.config import load_settings
from training.audit_pose import observations

if __name__ == "__main__":
    cv2.setNumThreads(1)
    settings = load_settings()
    out = Path(sys.argv[3])
    out.mkdir(exist_ok=True)
    for label, start in [('Microsleep',0), ('Normal',60), ('Talking',20), ('Yawning',20)]:
        files = sorted(Path(sys.argv[1]).glob(f'*-{label}.avi'))
        random.Random(42).shuffle(files)
        files = files[start:start+20]
        if label == 'Microsleep':
            files = sorted(Path(sys.argv[2]).glob('*.mp4'))
        for i, file in enumerate(files):
            data = list(observations(file, settings, 8 if label == 'Microsleep' else 4))
            with (out / f'{label}_{i}.pkl').open('wb') as f:
                pickle.dump((file.name, data), f)
            print(label, i, flush=True)
