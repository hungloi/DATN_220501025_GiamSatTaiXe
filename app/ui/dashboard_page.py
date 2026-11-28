from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from PySide6.QtCharts import QBarCategoryAxis, QBarSeries, QBarSet, QChart, QChartView, QValueAxis
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QHeaderView, QLabel,
    QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from app.config import LABELS
from app.reports.excel_exporter import export_report
from app.ui.event_detail_dialog import EventDetailDialog


class DashboardPage(QWidget):
    monitor_requested = Signal()

    def __init__(self, store, behaviors):
        super().__init__()
        self.store = store
        self.rows = []
        self.signature = None

        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        back = QPushButton("← Giám sát")
        back.clicked.connect(self.monitor_requested.emit)
        header.addWidget(back)
        title = QLabel("Tổng quan giám sát")
        title.setObjectName("title")
        header.addWidget(title)
        header.addStretch()
        self.include_media = QCheckBox("Kèm ảnh và clip")
        header.addWidget(self.include_media)
        export = QPushButton("Xuất Excel")
        export.setObjectName("primary")
        export.clicked.connect(self.export)
        header.addWidget(export)
        layout.addLayout(header)

        filters = QHBoxLayout()
        self.period = QComboBox()
        for name, days in (("7 ngày qua", 7), ("Hôm nay", 1), ("30 ngày qua", 30), ("Tất cả", None)):
            self.period.addItem(name, days)
        self.behavior = QComboBox()
        self.behavior.addItem("Tất cả hành vi", None)
        for kind in behaviors:
            self.behavior.addItem(LABELS.get(kind, kind), kind)
        self.source = QComboBox()
        self.source.addItem("Tất cả nguồn", None)
        self.source.addItem("Camera trực tiếp", "Camera")
        self.source.addItem("Video lưu sẵn", "Video")
        for combo in (self.period, self.behavior, self.source):
            filters.addWidget(combo)
        filters.addStretch()
        layout.addLayout(filters)

        self.summary = QLabel()
        self.summary.setObjectName("summary")
        layout.addWidget(self.summary)

        charts = QHBoxLayout()
        self.charts = [QChartView(), QChartView()]
        for view in self.charts:
            view.setRenderHint(QPainter.RenderHint.Antialiasing)
            view.setMinimumHeight(210)
            charts.addWidget(view, 1)
        layout.addLayout(charts)

        layout.addWidget(QLabel("Lịch sử sự kiện · Nhấp đúp một dòng để xem minh chứng"))
        headers = ["Thời gian", "Hành vi", "Nguồn", "Mốc video", "Duy trì",
                   "Độ tin cậy", "Ảnh", "Clip", "Telegram"]
        self.table = QTableWidget(0, len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        header_view = self.table.horizontalHeader()
        header_view.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.cellDoubleClicked.connect(self.open_event)
        layout.addWidget(self.table, 1)

        for combo in (self.period, self.behavior, self.source):
            combo.currentIndexChanged.connect(self.refresh)

    def filtered_rows(self):
        days = self.period.currentData()
        today = date.today()
        start = (today - timedelta(days=days - 1)).isoformat() if days else None
        end = (today + timedelta(days=1)).isoformat() if days else None
        return self.store.query(start, end, self.behavior.currentData(), self.source.currentData())

    def refresh(self):
        rows = self.filtered_rows()
        signature = [tuple(row) for row in rows]
        if signature == self.signature:
            return
        self.signature, self.rows = signature, rows
        camera = sum(row["source"] == "Camera" for row in rows)
        clips = sum(bool(row["clip"]) for row in rows)
        sent = sum(row["telegram"] == "Đã gửi" for row in rows)
        self.summary.setText(
            f"Tổng sự kiện  {len(rows)}     ·     Camera  {camera}"
            f"     ·     Có clip  {clips}     ·     Đã gửi Telegram  {sent}"
        )

        by_day = Counter(row["occurred_at"][:10] for row in rows)
        by_kind = Counter(LABELS.get(row["kind"], row["kind"]) for row in rows)
        days = [(key[8:10] + "/" + key[5:7] + "/" + key[:4], count)
                for key, count in sorted(by_day.items())]
        self.set_chart(0, "Sự kiện theo ngày", days, "#91BEE8")
        self.set_chart(1, "Sự kiện theo hành vi", by_kind.most_common(), "#73BAAD")

        self.table.setRowCount(len(rows))
        for index, row in enumerate(rows):
            position, confidence = row["position"], row["confidence"]
            values = (
                row["occurred_at"][:19].replace("T", " "),
                LABELS.get(row["kind"], row["kind"]), row["source"],
                f"{position:.1f} s" if position is not None else "—",
                f'{row["duration"]:.1f} s',
                f"{confidence:.0%}" if confidence is not None else "—",
                "Có" if row["photo"] else "—",
                "Có" if row["clip"] else "—",
                row["telegram"],
            )
            for column, value in enumerate(values):
                self.table.setItem(index, column, QTableWidgetItem(value))

    def set_chart(self, index, title, data, color):
        chart = QChart()
        chart.setTheme(QChart.ChartTheme.ChartThemeDark)
        chart.setBackgroundBrush(QColor("#182027"))
        chart.setTitle(title if data else f"{title} · Chưa có dữ liệu")
        chart.legend().hide()

        if data:
            bars = QBarSet("Sự kiện")
            bars.append([count for _, count in data])
            series = QBarSeries()
            series.append(bars)
            chart.addSeries(series)
            bars.setColor(QColor(color))

            categories = QBarCategoryAxis()
            categories.append([name for name, _ in data])
            categories.setLabelsAngle(-25)

            counts = QValueAxis()
            maximum = max(count for _, count in data)
            counts.setRange(0, max(1, maximum))
            counts.setTickCount(min(maximum + 1, 6))
            counts.setLabelFormat("%d")

            chart.addAxis(categories, Qt.AlignmentFlag.AlignBottom)
            chart.addAxis(counts, Qt.AlignmentFlag.AlignLeft)
            series.attachAxis(categories)
            series.attachAxis(counts)

        view = self.charts[index]
        old_chart = view.chart()
        view.setChart(chart)
        if old_chart:
            old_chart.deleteLater()

    def open_event(self, index, _column):
        row = self.store.get(self.rows[index]["id"])
        if row:
            EventDetailDialog(row, self.store, self).exec()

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
        note = " · ".join(widget.currentText() for widget in (
            self.period, self.behavior, self.source,
        ))
        try:
            export_report(path, self.filtered_rows(), self.store, note, include_media)
        except Exception as error:
            QMessageBox.critical(self, "Xuất báo cáo", str(error))
        else:
            QMessageBox.information(self, "Xuất báo cáo", f"Đã lưu:\n{path}")