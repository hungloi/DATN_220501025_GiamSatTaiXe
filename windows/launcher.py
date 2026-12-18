"""Windows entry point for the portable build."""

import logging
import multiprocessing
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def self_test():
    import numpy as np
    from PySide6.QtWidgets import QApplication

    from app.config import MODEL_FILE, ROOT, load_settings
    from app.monitoring.detector import DriverDetector
    from app.monitoring.face_analysis import FaceAnalysis
    from app.monitoring.source_worker import SourceWorker
    from app.storage.event_store import EventStore
    from app.ui.main_window import MainWindow

    application = QApplication([])
    settings = load_settings()
    image = np.full((480, 640, 3), 128, dtype=np.uint8)
    detector = DriverDetector(MODEL_FILE, settings)
    detector.predict(image, monitor=True)
    logging.info("YOLO OK, device=%s", settings["device"])
    face = FaceAnalysis(settings)
    try:
        face.analyze(image)
    finally:
        face.close()
    logging.info("Face Mesh OK")
    with TemporaryDirectory() as temp:
        store = EventStore(temp)
        window = MainWindow(SourceWorker(settings, store), store, settings)
        for tab in range(3):
            window.navigate(tab)
            application.processEvents()
        if not (ROOT / "assets/alert.mp3").is_file():
            raise FileNotFoundError("alert.mp3")
        window.close()
    logging.info("UI and database OK")
    return 0


def run():
    os.environ["YOLO_AUTOINSTALL"] = "false"
    testing = "--self-test" in sys.argv
    if testing:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
    folder = Path(sys.executable).parent / "runtime"
    folder.mkdir(exist_ok=True)
    log = folder / ("self-test.log" if testing else "startup.log")
    logging.basicConfig(filename=log, filemode="w", encoding="utf-8", level=logging.INFO)
    try:
        if testing:
            return self_test()
        from app.__main__ import main
        return main()
    except Exception:
        logging.exception("Application error")
        if not testing:
            from ctypes import windll
            windll.user32.MessageBoxW(0, f"Không thể mở ứng dụng. Xem nhật ký tại\n{log}", "Giám sát tài xế", 16)
        return 1


if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.exit(run())
