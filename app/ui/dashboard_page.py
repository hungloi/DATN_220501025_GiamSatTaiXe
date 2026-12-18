from collections import Counter
from datetime import date
from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QMessageBox, QVBoxLayout, QWidget

from app.config import LABELS
from app.reports.excel_exporter import export_report
from app.ui.charts import EventChart, day_counts
from app.ui.event_widgets import EventFilters, EventTable
from app.ui.widgets import Metrics, Switch, button, label, panel


class DashboardPage(QWidget):
    def __init__(self, store, behaviors):
        super().__init__()
        self.store = store
        self.rows = None
        self.bounds = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(27, 14, 27, 16)
        layout.setSpacing(14)
        header = QHBoxLayout()
        header.addWidget(label("Thống kê giám sát", "title"))
        header.addStretch()
        header.addWidget(label("Kèm minh chứng", "secondary"))
        self.include_media = Switch("Kèm minh chứng")
        self.include_media.setToolTip("Xuất ZIP gồm báo cáo Excel, ảnh và clip")
        header.addWidget(self.include_media)
        header.addSpacing(18)
        export = button(" Xuất Excel", "primary", "download")
        export.clicked.connect(self.export)
        header.addWidget(export)
        layout.addLayout(header)
        self.filters = EventFilters(behaviors)
        self.filters.addStretch(17)
        layout.addLayout(self.filters)
        self.summary = Metrics(("Tổng sự kiện", "Từ camera", "Có clip", "Đã gửi Telegram"), large=True)
        layout.addWidget(self.summary)
        charts = QHBoxLayout()
        charts.setSpacing(15)
        self.daily = EventChart()
        self.kinds = EventChart(horizontal=True)
        charts.addWidget(self.daily.card("Sự kiện theo ngày"), 1)
        charts.addWidget(self.kinds.card("Sự kiện theo hành vi"), 1)
        layout.addLayout(charts, 1)
        history = panel()
        body = QVBoxLayout(history)
        body.setContentsMargins(15, 5, 15, 10)
        body.setSpacing(3)
        body.addWidget(label("Lịch sử sự kiện", "section"))
        self.table = EventTable(store)
        body.addWidget(self.table, 1)
        layout.addWidget(history, 1)
        self.filters.period.changed.connect(self.refresh)
        self.filters.behavior.currentIndexChanged.connect(self.refresh)
        self.filters.source.currentIndexChanged.connect(self.refresh)

    def refresh(self):
        period = self.filters.period
        if period.days and period.end != date.today():
            period.preset(period.days)
            return
        rows = self.store.query(*self.filters.values())
        bounds = period.bounds()
        if rows == self.rows and bounds == self.bounds:
            return
        self.rows, self.bounds = rows, bounds
        camera = sum(row["source"] == "Camera" for row in rows)
        clips = sum(bool(row["clip"]) for row in rows)
        sent = sum(row["telegram"] == "Đã gửi" for row in rows)
        for widget, value in zip(self.summary.values, (len(rows), camera, clips, sent)):
            widget.setText(str(value))

        self.daily.set_data(day_counts(rows, period.start, period.end))
        kinds = Counter(LABELS.get(row["kind"], row["kind"]) for row in rows)
        self.kinds.set_data(kinds.most_common())
        self.table.populate(rows)

    def export(self):
        include_media = self.include_media.isChecked()
        suffix = ".zip" if include_media else ".xlsx"
        file_filter = "Excel kèm minh chứng (*.zip)" if include_media else "Excel (*.xlsx)"
        filename, _ = QFileDialog.getSaveFileName(
            self, "Lưu báo cáo", "Bao_cao_su_kien_tai_xe" + suffix, file_filter,
        )
        if not filename:
            return
        path = Path(filename)
        if path.suffix.lower() != suffix:
            path = path.with_suffix(suffix)
        try:
            rows = self.store.query(*self.filters.values())
            export_report(path, rows, self.store, self.filters.description(), include_media)
        except Exception as error:
            QMessageBox.critical(self, "Xuất báo cáo", str(error))
        else:
            QMessageBox.information(self, "Xuất báo cáo", f"Đã lưu:\n{path}")
