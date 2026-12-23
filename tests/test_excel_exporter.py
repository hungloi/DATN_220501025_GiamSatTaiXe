import tempfile
import unittest
from xml.etree import ElementTree as ET
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from app.reports.excel_exporter import export_report
from app.storage.event_store import EventStore


class ExcelTests(unittest.TestCase):
    def test_two_sheets_with_and_without_data(self):
        with tempfile.TemporaryDirectory() as directory:
            store = EventStore(Path(directory))
            output = store.root / "report.xlsx"
            rows = [
                dict(id=str(i), occurred_at=f"2026-11-{day}T09:00:00", kind="PhoneUse",
                     source="Video", position=1.2, duration=1.5, confidence=None,
                     photo=None, clip=None, telegram="Tắt")
                for i, day in enumerate([26, 26, 27])
            ]
            for data in ([], rows):
                export_report(output, data, store, "Kiểm thử")
                with ZipFile(output) as report:
                    book = ET.fromstring(report.read("xl/workbook.xml"))
                    self.assertEqual([s.get("name") for s in book.find("{*}sheets")],
                                     ["Báo cáo chi tiết", "Biểu đồ"])
                    detail = ET.fromstring(report.read("xl/worksheets/sheet1.xml"))
                    self.assertEqual(detail.find("{*}autoFilter").get("ref"),
                                     "A3:K6" if data else "A3:K4")
                    if data:
                        chart = ET.fromstring(report.read("xl/worksheets/sheet2.xml"))
                        self.assertEqual(chart.findtext(".//{*}c[@r='B21']/{*}v"), "3")
                        self.assertEqual(chart.findtext(".//{*}c[@r='F21']/{*}v"), "2")
                        self.assertIn(b"SUBTOTAL", report.read("xl/worksheets/sheet1.xml"))
                    else:
                        self.assertNotIn("xl/charts/chart1.xml", report.namelist())

    def test_export_contains_workbook_and_relative_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = EventStore(root / "runtime")
            relative = "evidence/event-1/snapshot.jpg"
            image = store.root / relative
            image.parent.mkdir(parents=True)
            from PIL import Image
            Image.new("RGB", (160, 90)).save(image, format="JPEG")

            clip = "evidence/event-1/clip.mp4"
            (store.root / clip).write_bytes(b"test")
            store.add({
                "id": "event-1",
                "occurred_at": "2026-11-26T09:00:00+07:00",
                "kind": "PhoneUse", "source": "Camera", "position": None,
                "duration": 1.5, "confidence": 0.85, "photo": relative,
                "clip": clip, "telegram": "Chưa cấu hình",
            })
            output = root / "report.zip"
            export_report(output, store.query(), store, "Kiểm thử", include_media=True)

            with ZipFile(output) as bundle:
                self.assertIn(relative, bundle.namelist())
                workbook = BytesIO(bundle.read("Bao_cao_su_kien_tai_xe.xlsx"))
                with ZipFile(workbook) as report:
                    self.assertIn("xl/charts/chart2.xml", report.namelist())
                    self.assertIn(b"clip.mp4", report.read("xl/worksheets/_rels/sheet1.xml.rels"))
                    links = report.read("xl/drawings/_rels/drawing1.xml.rels")
                    self.assertIn(b"snapshot.jpg", links)
