import logging
from collections import Counter
from datetime import datetime
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

import xlsxwriter
from PIL import Image, ImageOps

from app.config import LABELS

LOGGER = logging.getLogger(__name__)
WORKBOOK_NAME = "Bao_cao_su_kien_tai_xe.xlsx"
CHART_SHEET = "Biểu đồ"
DARK = "#183F3B"
INK = "#24433F"
MINT = "#DDEFE8"
BORDER = "#D6E4DF"


def event_label(row):
    return LABELS.get(row["kind"], row["kind"])


def make_thumbnail(path):
    try:
        with Image.open(path) as original:
            image = ImageOps.exif_transpose(original).convert("RGB")
            image.thumbnail((144, 84), Image.Resampling.LANCZOS)
            output = BytesIO()
            image.save(output, format="JPEG", quality=82, dpi=(96, 96))
            output.seek(0)
            return output, image.height
    except (OSError, ValueError) as error:
        LOGGER.warning("Không tạo được ảnh thu nhỏ %s: %s", path.name, error)
        return None


def make_styles(book):
    styles = {
        "title": book.add_format({
            "bg_color": DARK, "font_color": "#FFFFFF", "font_size": 21,
            "bold": True, "valign": "vcenter", "indent": 1,
        }),
        "caption": book.add_format({
            "bg_color": MINT, "font_color": INK, "valign": "vcenter", "indent": 1,
        }),
        "header": book.add_format({
            "bg_color": DARK, "font_color": "#FFFFFF", "bold": True,
            "valign": "vcenter", "text_wrap": True,
        }),
    }
    for stripe, fill in enumerate(("#FFFFFF", "#F1F7F4")):
        base = {
            "bg_color": fill, "font_color": INK, "valign": "vcenter",
            "border": 1, "border_color": BORDER,
        }
        variants = {
            "text": {},
            "date": {"num_format": "dd/mm/yyyy hh:mm:ss"},
            "number": {"num_format": "0.0"},
            "percent": {"num_format": "0%"},
            "link": {"font_color": "#17695C", "underline": True},
        }
        for name, options in variants.items():
            styles[stripe, name] = book.add_format({**base, **options})
    return styles


def page_header(sheet, title, note, last_column, styles):
    sheet.hide_gridlines(2)
    sheet.set_row(0, 38)
    sheet.set_row(1, 25)
    sheet.merge_range(0, 0, 0, last_column, title, styles["title"])
    sheet.merge_range(1, 0, 1, last_column, note, styles["caption"])


def write_summary(book, sheet, rows, note, styles):
    sheet.set_column("A:L", 14)
    page_header(sheet, "BÁO CÁO GIÁM SÁT TÀI XẾ", note, 11, styles)
    metrics = (
        ("TỔNG SỰ KIỆN", len(rows), "#DDEFE8"),
        ("TỪ CAMERA", sum(row["source"] == "Camera" for row in rows), "#E0EEF7"),
        ("CÓ ẢNH MINH CHỨNG", sum(bool(row["photo"]) for row in rows), "#F2EDE0"),
        ("ĐÃ GỬI TELEGRAM", sum(row["telegram"] == "Đã gửi" for row in rows), "#E8EAF5"),
    )
    sheet.set_row(4, 24)
    sheet.set_row(5, 36)
    for index, (label, number, fill) in enumerate(metrics):
        col = index * 3
        base = {"bg_color": fill, "font_color": INK, "bold": True,
                "align": "center", "valign": "vcenter"}
        sheet.merge_range(4, col, 4, col + 2, label, book.add_format(base))
        sheet.merge_range(
            5, col, 5, col + 2, number, book.add_format({**base, "font_size": 23}),
        )

    sheet.merge_range("A9:D9", "Hành vi / dấu hiệu", styles["header"])
    sheet.merge_range("E9:F9", "Số sự kiện", styles["header"])
    sheet.merge_range("G9:H9", "Tỷ trọng", styles["header"])
    counts = Counter(event_label(row) for row in rows)
    for index, (label, count) in enumerate(counts.most_common(), 9):
        stripe = index % 2
        sheet.set_row(index, 24)
        sheet.merge_range(index, 0, index, 3, label, styles[stripe, "text"])
        sheet.merge_range(index, 4, index, 5, count, styles[stripe, "text"])
        sheet.merge_range(index, 6, index, 7, count / len(rows), styles[stripe, "percent"])
    if not rows:
        sheet.merge_range("A10:H10", "Không có sự kiện trong bộ lọc.", styles["caption"])

    sheet.write_url("J9", "internal:'Biểu đồ'!A1", styles[0, "link"], "Xem biểu đồ")
    sheet.write_url(
        "J10", "internal:'Chi tiết sự kiện'!A1", styles[0, "link"], "Xem chi tiết",
    )


def write_charts(book, sheet, rows, note, styles):
    sheet.set_column("A:N", 14)
    sheet.set_column("H:H", 32)
    page_header(sheet, "BIỂU ĐỒ SỰ KIỆN", note, 13, styles)
    daily = Counter(row["occurred_at"][:10] for row in rows)
    behaviors = Counter(event_label(row) for row in rows)

    for column, anchor, kind, title, heading, data in (
        (0, "A4", "line", "Sự kiện theo ngày", "Ngày", sorted(daily.items())),
        (7, "H4", "bar", "Sự kiện theo hành vi", "Hành vi", behaviors.most_common()),
    ):
        first = 21
        sheet.write_row(first - 1, column, [heading, "Số sự kiện"], styles["header"])
        for offset, values in enumerate(data):
            sheet.write_row(first + offset, column, values, styles[offset % 2, "text"])
        if not data:
            continue

        last = first + len(data) - 1
        chart = book.add_chart({"type": kind})
        series = {
            "categories": [CHART_SHEET, first, column, last, column],
            "values": [CHART_SHEET, first, column + 1, last, column + 1],
        }
        if kind == "line":
            series["line"] = {"color": "#358875", "width": 2.5}
            series["marker"] = {"type": "circle", "size": 5}
        else:
            series["fill"] = {"color": "#358875"}
            series["border"] = {"none": True}

        chart.add_series(series)
        chart.set_title({"name": title})
        chart.set_legend({"none": True})
        chart.set_chartarea({"border": {"color": BORDER}})
        chart.set_size({"width": 510, "height": 310})
        sheet.insert_chart(anchor, chart)

    if not rows:
        sheet.merge_range("A4:N5", "Chưa có dữ liệu để vẽ biểu đồ.", styles["caption"])


def write_details(sheet, rows, note, styles, media, include_media):
    page_header(sheet, "CHI TIẾT SỰ KIỆN", note, 10, styles)
    headers = [
        "Mã sự kiện", "Thời điểm", "Hành vi / dấu hiệu", "Nguồn",
        "Mốc video (s)", "Duy trì (s)", "Độ tin cậy", "Telegram",
        "Ảnh minh chứng", "Ảnh gốc", "Clip",
    ]
    for col, width in enumerate((35, 23, 31, 13, 15, 13, 14, 19, 24, 16, 16)):
        sheet.set_column(col, col, width)
    sheet.set_row(4, 30)
    sheet.write_row(4, 0, headers, styles["header"])
    sheet.freeze_panes(5, 2)
    sheet.autofilter(4, 0, max(5, 4 + len(rows)), 10)

    for index, row in enumerate(rows, 5):
        stripe = index % 2
        text = styles[stripe, "text"]
        raw_time = row["occurred_at"]
        try:
            event_time = datetime.fromisoformat(raw_time).replace(tzinfo=None)
        except ValueError:
            event_time = raw_time

        values = (
            row["id"], event_time, event_label(row), row["source"],
            row["position"], row["duration"], row["confidence"], row["telegram"],
        )
        for col, value in enumerate(values):
            key = {4: "number", 5: "number", 6: "percent"}.get(col, "text")
            if col == 1 and isinstance(value, datetime):
                sheet.write_datetime(index, col, value, styles[stripe, "date"])
            else:
                sheet.write(index, col, value, styles[stripe, key])

        photo = row["photo"]
        thumbnail = make_thumbnail(media[photo]) if photo in media else None
        sheet.set_row(index, 70 if thumbnail else 23)
        if thumbnail:
            image, height = thumbnail
            sheet.write_blank(index, 8, None, text)
            sheet.insert_image(index, 8, "snapshot.jpg", {
                "image_data": image,
                "x_offset": 6,
                "y_offset": max(3, (93 - height) // 2),
                "object_position": 1,
                "description": event_label(row),
            })
        else:
            sheet.write(index, 8, "—", text)

        for col, field, label in ((9, "photo", "Mở ảnh"), (10, "clip", "Mở clip")):
            relative = row[field]
            if include_media and relative in media:
                sheet.write_url(
                    index, col, "external:" + relative, styles[stripe, "link"], label,
                )
            else:
                sheet.write(index, col, "Có tệp" if relative in media else "—", text)


def write_workbook(path, rows, note, media, include_media):
    options = {"strings_to_formulas": False, "strings_to_urls": False}
    with xlsxwriter.Workbook(str(path), options) as book:
        summary = book.add_worksheet("Báo cáo")
        charts = book.add_worksheet(CHART_SHEET)
        details = book.add_worksheet("Chi tiết sự kiện")
        styles = make_styles(book)
        write_summary(book, summary, rows, note, styles)
        write_charts(book, charts, rows, note, styles)
        write_details(details, rows, note, styles, media, include_media)


def export_report(path, rows, store, note, include_media=False):
    rows = [dict(row) for row in rows]
    media = {}
    for row in rows:
        for field in ("photo", "clip"):
            relative = row[field]
            actual = store.media_path(relative)
            if actual is None:
                row[field] = None
            else:
                media[relative] = actual

    if not include_media:
        write_workbook(path, rows, note, media, False)
        return

    with TemporaryDirectory() as directory:
        workbook = Path(directory) / WORKBOOK_NAME
        write_workbook(workbook, rows, note, media, True)
        with ZipFile(path, "w", ZIP_DEFLATED) as archive:
            archive.write(workbook, WORKBOOK_NAME)
            for relative, actual in sorted(media.items()):
                archive.write(actual, relative)