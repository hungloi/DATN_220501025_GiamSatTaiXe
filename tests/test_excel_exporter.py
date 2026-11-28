import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from app.reports.excel_exporter import export_report
from app.storage.event_store import EventStore


class ExcelTests(unittest.TestCase):
    def test_export_contains_workbook_and_relative_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = EventStore(root / "runtime")
            relative = "evidence/event-1/snapshot.jpg"
            image = store.root / relative
            image.parent.mkdir(parents=True)
            from PIL import Image
            Image.new("RGB", (160, 90)).save(image, format="JPEG")

            store.add({
                "id": "event-1",
                "occurred_at": "2026-11-26T09:00:00+07:00",
                "kind": "PhoneUse", "source": "Camera", "position": None,
                "duration": 1.5, "confidence": 0.85, "photo": relative,
                "clip": None, "telegram": "Chưa cấu hình",
            })
            output = root / "report.zip"
            export_report(output, store.query(), store, "Kiểm thử", include_media=True)

            with ZipFile(output) as bundle:
                self.assertIn(relative, bundle.namelist())
                workbook = BytesIO(bundle.read("Bao_cao_su_kien_tai_xe.xlsx"))
                with ZipFile(workbook) as report:
                    self.assertIn("xl/charts/chart2.xml", report.namelist())
                    links = report.read("xl/worksheets/_rels/sheet3.xml.rels")
                    self.assertIn(b"snapshot.jpg", links)