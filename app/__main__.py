import sys

from PySide6.QtCore import QElapsedTimer, QSize, Qt, QTimer
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QApplication, QMessageBox, QProgressBar, QSplashScreen

from app.config import APP_DIR, MODEL_FILE, ROOT, RUNTIME, initialize_user_config, load_settings


def show_splash(application):
    photo = APP_DIR / "assets/GiamSatTaiXe.png"
    if not photo.is_file():
        photo = ROOT / "assets/GiamSatTaiXe.png"
    image = QPixmap(str(photo))
    if image.isNull():
        return None
    screen = application.primaryScreen()
    area = screen.availableGeometry()
    ratio = screen.devicePixelRatio()
    bounds = QSize(min(780, int(area.width() * .78)), int(area.height() * .73))
    image = image.scaled(bounds * ratio, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    image.setDevicePixelRatio(ratio)
    splash = QSplashScreen(screen, image)
    splash.setWindowTitle("Giám sát tài xế — Đang khởi động")
    progress = QProgressBar(splash)
    progress.setAccessibleName("Đang khởi động")
    progress.setRange(0, 0)
    progress.setTextVisible(False)
    progress.setGeometry(0, splash.height() - 4, splash.width(), 4)
    progress.setStyleSheet(
        "QProgressBar { border: none; background: #d6cdfa; }"
        "QProgressBar::chunk { background: #4931d6; }"
    )
    splash.show()
    application.processEvents()
    return splash


def main():
    application = QApplication(sys.argv)
    application.setStyle("Fusion")
    application.setWindowIcon(QIcon(str(ROOT / "windows/app.ico")))
    splash = show_splash(application)
    elapsed = QElapsedTimer()
    elapsed.start()

    try:
        from app.monitoring.source_worker import SourceWorker
        from app.storage.event_store import EventStore
        from app.ui.main_window import MainWindow

        initialize_user_config()
        settings = load_settings()
        if not MODEL_FILE.is_file():
            raise FileNotFoundError(f"Không tìm thấy trọng số:\n{MODEL_FILE}")

        store = EventStore(RUNTIME)
        worker = SourceWorker(settings, store)
        window = MainWindow(worker, store, settings)
    except (OSError, ValueError, TypeError, KeyError) as error:
        if splash:
            splash.close()
        QMessageBox.critical(None, "Không mở được ứng dụng", f"{error}\n\nThư mục dữ liệu: {APP_DIR}")
        return 1

    worker.start()
    if splash is None:
        window.show()
    else:
        timer = QTimer(application)

        def reveal_window():
            ready = worker.model_ready.is_set() and elapsed.elapsed() >= 1800
            if ready or elapsed.elapsed() >= 8000 or not splash.isVisible():
                timer.stop()
                window.show()
                splash.finish(window)

        timer.timeout.connect(reveal_window)
        timer.start(80)
    return application.exec()


if __name__ == "__main__":
    sys.exit(main())
