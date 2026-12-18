"""Package the Windows build as two ZIPs with a shared top-level directory."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


NAME = "GiamSatTaiXe_TrinhHungLoi"
DIST = Path(__file__).resolve().parents[1] / "dist"
APP = DIST / NAME
LARGE_LIBS = {
    "torch_cuda.dll", "cublasLt64_11.dll", "cufft64_10.dll", "cusparse64_11.dll",
}


def package(part, files):
    target = DIST / f"{NAME}-Windows-{part}.zip"
    with ZipFile(target, "w", compression=ZIP_DEFLATED, compresslevel=2) as archive:
        for path in files:
            archive.write(path, path.relative_to(DIST))
    if target.stat().st_size >= 2 ** 31:
        raise ValueError(f"Release asset too large: {target}")
    with ZipFile(target) as archive:
        damaged = archive.testzip()
        if damaged:
            raise ValueError(f"CRC error in {damaged}")
    print(target.name, target.stat().st_size, "bytes, OK", flush=True)


if __name__ == "__main__":
    # Never ship a user's event database, evidence, credentials or edited settings.
    root = DIST.parent
    files = [APP / f"{NAME}.exe"]
    for name in ("monitoring.json", "telegram.env.example"):
        path = APP / "config" / name
        if path.read_bytes() != (root / "config" / name).read_bytes():
            raise ValueError(f"Rebuild with original configuration: {name}")
        files.append(path)
    internal = APP / "_internal"
    extra = {internal / "torch" / "lib" / name for name in LARGE_LIBS}
    for path in sorted(internal.rglob("*")):
        if path.is_file() and path not in extra:
            if path.name == "telegram.env" or "runtime" in path.relative_to(internal).parts[:1]:
                raise ValueError(f"Unexpected local data: {path}")
            files.append(path)
    with ThreadPoolExecutor(max_workers=2) as workers:
        jobs = [workers.submit(package, 1, files), workers.submit(package, 2, sorted(extra))]
        for job in jobs:
            job.result()
