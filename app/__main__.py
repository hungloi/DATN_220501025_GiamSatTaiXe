import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from app.config import MODEL_FILE, RUNTIME, load_settings
from app.monitoring.source_worker import SourceWorker
from app.storage.event_store import EventStore
from app.ui.main_window import MainWindow


def main():
    application = QApplication(sys.argv)
    application.setStyle("Fusion")

    try:
        settings = load_settings()
        if not MODEL_FILE.is_file():
            raise FileNotFoundError(f"Không tìm thấy trọng số:\n{MODEL_FILE}")

        store = EventStore(RUNTIME)
        worker = SourceWorker(settings, store)
        window = MainWindow(worker, store, settings)
    except (OSError, ValueError, KeyError) as error:
        QMessageBox.critical(None, "Không mở được ứng dụng", str(error))
        return 1

    window.show()
    worker.start()
    return application.exec()


if __name__ == "__main__":
    sys.exit(main())