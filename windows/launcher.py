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

    from app.__main__ import show_splash
    from app.config import MODEL_FILE, ROOT, load_settings
    from app.monitoring.detector import DriverDetector
    from app.monitoring.face_analysis import FaceAnalysis
    from app.monitoring.source_worker import SourceWorker
    from app.storage.event_store import EventStore
    from app.ui.main_window import MainWindow

    application = QApplication([])
    settings = load_settings(ROOT)
    image = np.full((480, 640, 3), 128, dtype=np.uint8)
    detector = DriverDetector(MODEL_FILE, settings)
    detector.predict(image, monitor=True)
    logging.info("YOLO OK, provider=%s", detector.model.provider)
    face = FaceAnalysis(settings)
    try:
        face.analyze(image)
    finally:
        face.close()
    logging.info("Face Mesh OK")
    with TemporaryDirectory() as temp:
        store = EventStore(temp)
        window = MainWindow(SourceWorker(settings, store), store, settings)
        splash = show_splash(application)
        if splash is None or window.windowIcon().isNull():
            raise RuntimeError("Missing startup image or application icon")
        splash.close()
        logging.info("Splash and icon OK")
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
    from app.config import RUNTIME

    folder = Path.cwd() if testing else RUNTIME
    log = folder / ("self-test.log" if testing else "startup.log")
    try:
        folder.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(filename=log, filemode="w", encoding="utf-8", level=logging.INFO)
        if testing:
            return self_test()
        from app.__main__ import main
        return main()
    except Exception:
        logging.exception("Application error")
        if not testing:
            from ctypes import windll
            windll.user32.MessageBoxW(0, f"Không thể mở ứng dụng.\nNhật ký: {log}", "Giám sát tài xế", 16)
        return 1


if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.exit(run())
