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
DETAIL_SHEET = "Báo cáo chi tiết"
DARK = "#203957"
INK = "#213750"
BLUE = "#3668AB"
TEAL = "#087F79"


def event_label(row):
    return LABELS.get(row["kind"], row["kind"])


def make_thumbnail(path):
    try:
        with Image.open(path) as original:
            image = ImageOps.exif_transpose(original).convert("RGB")
            image.thumbnail((96, 54), Image.Resampling.LANCZOS)
            output = BytesIO()
            image.save(output, format="JPEG", quality=82, dpi=(96, 96))
            output.seek(0)
            return output, image.width, image.height
    except (OSError, ValueError) as error:
        LOGGER.warning("Không tạo được ảnh thu nhỏ %s: %s", path.name, error)
        return None


def make_styles(book):
    def style(**options):
        return book.add_format({"font_color": INK, "valign": "vcenter", **options})

    styles = {
        "title": style(font_size=16, bold=True, font_color=DARK),
        "note": style(font_color="#506782", text_wrap=True),
        "header": style(bg_color=DARK, font_color="#FFFFFF", bold=True, indent=1),
        "total": style(bold=True, font_color=TEAL, align="right"),
    }
    for stripe, fill in enumerate(("#FFFFFF", "#F1F5FA")):
        for name, options in {
            "text": {"indent": 1},
            "center": {"align": "center"},
            "date": {"num_format": "dd/mm/yyyy hh:mm:ss", "align": "center"},
            "number": {"num_format": "0.0", "align": "center"},
            "percent": {"num_format": "0.0%", "align": "center"},
            "link": {"font_color": BLUE, "underline": True, "align": "center"},
        }.items():
            styles[stripe, name] = style(bg_color=fill, **options)
    return styles


def page_header(sheet, title, note, styles):
    sheet.hide_gridlines(2)
    sheet.set_landscape()
    sheet.set_paper(9)
    sheet.fit_to_pages(1, 0)
    sheet.set_margins(0.3, 0.3, 0.5, 0.5)
    sheet.set_footer("&L Giám sát tài xế&R&P / &N")
    sheet.set_row(0, 29)
    sheet.set_row(1, 23)
    sheet.merge_range("A1:F1", title, styles["title"])
    sheet.merge_range("A2:I2", note, styles["note"])


def write_charts(book, sheet, rows, note, styles):
    sheet.set_tab_color(TEAL)
    sheet.set_column("A:J", 14)
    sheet.set_column("A:A", 32)
    page_header(sheet, "Thống kê sự kiện", note, styles)
    sheet.merge_range("G1:I1", f"{len(rows)} sự kiện", styles["total"])
    if not rows:
        sheet.write("A4", "Không có sự kiện để thống kê.", styles["note"])
        return

    daily = Counter(row["occurred_at"][:10] for row in rows)
    if len(daily) == 1:
        times = Counter(row["occurred_at"][11:13] + ":00" for row in rows)
        heading = "Giờ"
    else:
        times = daily
        heading = "Ngày"
    behaviors = Counter(event_label(row) for row in rows)
    first = 20
    sheet.set_row(first - 1, 23)
    for col, anchor, kind, title, key, data, color in (
        (0, "A4", "bar", "Sự kiện theo hành vi", "Hành vi", behaviors.most_common(), BLUE),
        (4, "E4", "column", "Sự kiện theo " + heading.lower(), heading, sorted(times.items()), TEAL),
    ):
        sheet.write_row(first - 1, col, [key, "Số lượng", "Tỷ lệ"], styles["header"])
        last = first + len(data) - 1
        for i, (label, count) in enumerate(data, first):
            if key == "Ngày":
                label = datetime.fromisoformat(label).strftime("%d/%m/%Y")
            sheet.set_row(i, 19)
            sheet.write(i, col, label, styles[i % 2, "text" if col == 0 else "center"])
            sheet.write(i, col + 1, count, styles[i % 2, "center"])
            column = "B" if col == 0 else "F"
            formula = f"={column}{i+1}/SUM(${column}${first+1}:${column}${last+1})"
            sheet.write_formula(i, col + 2, formula, styles[i % 2, "percent"], count / len(rows))

        chart = book.add_chart({"type": kind})
        chart.add_series({
            "categories": [CHART_SHEET, first, col, last, col],
            "values": [CHART_SHEET, first, col + 1, last, col + 1],
            "fill": {"color": color}, "border": {"none": True},
            "data_labels": {"value": len(data) <= 12, "position": "outside_end"},
        })
        chart.set_title({"name": title, "name_font": {"size": 13, "color": DARK}})
        chart.set_legend({"none": True})
        chart.set_chartarea({"border": {"none": True}})
        category = {"num_font": {"size": 9}, "line": {"none": True}}
        value = {"min": 0, "major_gridlines": {"visible": True, "line": {"color": "#E0E7EF"}}}
        if max(count for _, count in data) < 6:
            value["major_unit"] = 1
        if kind == "bar":
            chart.set_y_axis({**category, "reverse": True})
            chart.set_x_axis(value)
        else:
            chart.set_x_axis({**category, "interval_unit": max(1, (len(data) + 5) // 6)})
            chart.set_y_axis(value)
        chart.set_size({"width": 425 if col == 0 else 515, "height": 295})
        sheet.insert_chart(anchor, chart)


def write_details(sheet, rows, note, styles, media, include_media):
    sheet.set_tab_color(BLUE)
    page_header(sheet, "Báo cáo giám sát tài xế", note, styles)
    sheet.merge_range("G1:I1", "", styles["total"])
    if rows:
        sheet.write_formula("G1", f'=SUBTOTAL(103,B4:B{len(rows)+3})&" / {len(rows)} sự kiện"',
                            styles["total"], f"{len(rows)} / {len(rows)} sự kiện")
    else:
        sheet.write("G1", "0 sự kiện", styles["total"])
    headers = ["STT", "Thời điểm", "Hành vi", "Nguồn", "Duy trì (s)", "Tin cậy",
               "Telegram", "Ảnh", "Clip", "Mốc video (s)", "Mã sự kiện"]
    for col, width in enumerate((8, 23, 32, 13, 15, 13, 21, 16, 13, 18, 39)):
        sheet.set_column(col, col, width)
    if not any(row["position"] is not None for row in rows):
        sheet.set_column("J:J", 18, None, {"hidden": True})
    sheet.set_column("K:K", 39, None, {"hidden": True})
    sheet.set_row(2, 25)
    sheet.write_row(2, 0, headers, styles["header"])
    sheet.freeze_panes(3, 2)
    sheet.repeat_rows(0, 2)
    sheet.autofilter(2, 0, max(3, 2 + len(rows)), 10)
    if not rows:
        sheet.merge_range("A4:I4", "Không có sự kiện trong bộ lọc.", styles["note"])
    for index, row in enumerate(rows, 3):
        stripe = (index - 3) % 2
        center = styles[stripe, "center"]
        try:
            event_time = datetime.fromisoformat(row["occurred_at"]).replace(tzinfo=None)
        except ValueError:
            event_time = row["occurred_at"]
        sheet.write(index, 0, index - 2, center)
        sheet.write(index, 1, event_time, styles[stripe, "date"])
        sheet.write(index, 2, event_label(row), styles[stripe, "text"])
        sheet.write(index, 3, row["source"], center)
        sheet.write(index, 4, row["duration"], styles[stripe, "number"])
        sheet.write(index, 5, row["confidence"], styles[stripe, "percent"])
        sheet.write(index, 6, row["telegram"], center)
        sheet.write(index, 9, row["position"], styles[stripe, "number"])
        sheet.write(index, 10, row["id"], styles[stripe, "text"])

        photo = row["photo"]
        thumbnail = make_thumbnail(media[photo]) if photo in media else None
        sheet.set_row(index, 45 if thumbnail else 22)
        if thumbnail:
            image, width, height = thumbnail
            sheet.write_blank(index, 7, None, center)
            sheet.insert_image(index, 7, "snapshot.jpg", {
                "image_data": image, "x_offset": (117 - width) // 2,
                "y_offset": (60 - height) // 2, "object_position": 1,
                "description": event_label(row),
                **({"url": "external:" + photo, "tip": "Mở ảnh gốc"} if include_media else {}),
            })
        for col, field, label in ((7, "photo", "Mở ảnh"), (8, "clip", "Mở clip")):
            relative = row[field]
            if col == 7 and thumbnail:
                continue
            if include_media and relative in media:
                sheet.write_url(index, col, "external:" + relative, styles[stripe, "link"], label)
            else:
                sheet.write(index, col, "Có tệp" if relative in media else "—", center)


def write_workbook(path, rows, note, media, include_media):
    options = {"strings_to_formulas": False, "strings_to_urls": False}
    with xlsxwriter.Workbook(str(path), options) as book:
        styles = make_styles(book)
        write_details(book.add_worksheet(DETAIL_SHEET), rows, note, styles, media, include_media)
        write_charts(book, book.add_worksheet(CHART_SHEET), rows, note, styles)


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
