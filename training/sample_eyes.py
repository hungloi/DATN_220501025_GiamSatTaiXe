"""Independent sampling-rate check on the same microsleep videos."""
import pickle
import sys
from pathlib import Path
import cv2
from app.config import load_settings
from training.audit_pose import observations

if __name__ == "__main__":
    cv2.setNumThreads(1)
    stride = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    if stride < 1:
        raise ValueError("stride must be positive")
    label = "Dense" if stride == 3 else f"Stride{stride}"
    target = Path(sys.argv[2])
    target.mkdir(exist_ok=True)
    for i, path in enumerate(sorted(Path(sys.argv[1]).glob("*.mp4"))):
        samples = list(observations(path, load_settings(), stride))
        with (target / f"{label}_{i}.pkl").open("wb") as out:
            pickle.dump((path.name, samples), out)
        print(i, flush=True)
