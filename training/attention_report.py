"""Build an offline Vietnamese report from the paired event counts."""
import argparse
import csv
from pathlib import Path


def render(rows, eyes=False):
    def score(group, field):
        samples = [r for r in rows if r["sample"].startswith(group + "_")]
        assert len(samples) == (19 if group in ("Dense", "Microsleep", "Stride5") else 20)
        return (len(samples), *(sum(int(r[field + "_" + v]) > 0 for r in samples)
                                for v in ("before", "after")))

    def bar(group, field, title):
        total, old, new = score(group, field)
        result = f"<article><h3>{title}</h3>"
        for label, value in (("Trước", old), ("Sau", new)):
            rate = value / total * 100
            result += (f'<div><span>{label}</span><meter min="0" max="{total}" value="{value}"></meter>'
                       f'<strong>{value}/{total} · {rate:.1f}%</strong></div>').replace(f"{rate:.1f}", f"{rate:.1f}".replace(".", ","))
        return result + "</article>"

    charts = (bar("Yawning", "yawn", "Ngáp") + bar("Microsleep", "eyes", "Nhắm mắt kéo dài")
              + bar("Dense", "eyes", "Nhắm mắt khi lấy mẫu dày hơn"))
    if eyes:
        charts = (bar("Microsleep", "eyes", "Lấy mẫu mỗi 8 khung hình")
                  + bar("Stride5", "eyes", "Lấy mẫu mỗi 5 khung hình")
                  + bar("Dense", "eyes", "Lấy mẫu mỗi 3 khung hình"))
    table = ""
    for group, label in [("Normal", "Lái bình thường"), ("Talking", "Nói chuyện"),
                         ("Yawning", "Ngáp"), ("Microsleep", "Microsleep")]:
        table += f"<tr><th>{label}</th>"
        for field in ("yawn", "eyes"):
            total, old, new = score(group, field)
            table += f"<td>{old}/{total} → <b>{new}/{total}</b></td>"
        table += "</tr>"
    html = """<!doctype html><html lang="vi"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Giám sát tài xế · So sánh nhận diện</title>
<style>
body{font:16px/1.5 'Segoe UI',sans-serif;background:#f4f6fb;color:#18223a;margin:4% auto;padding:0 5%;max-width:900px}
header,b{color:#403dbe;font-weight:650}h1,h2,h3{line-height:1.2}h3{margin:0 0 .8rem}
article,section{background:white;border:1px solid #dfe4ee;border-radius:14px;padding:18px;margin:12px 0;break-inside:avoid}
div{display:grid;grid-template-columns:55px 1fr 128px;align-items:center;gap:8px}
meter{width:100%;height:26px}meter::-webkit-meter-bar{background:#eef0f6;border:0}
meter::-webkit-meter-optimum-value{background:#9daac4;border-radius:6px}
div+div meter::-webkit-meter-optimum-value{background:#4843ce}
strong{text-align:right}table{width:100%;border-collapse:collapse;text-align:left}
td,th{border-bottom:1px solid #e1e5ee;padding:10px 4px}p{color:#475574}
@media(max-width:580px){body{font-size:14px}div{grid-template-columns:45px 1fr 106px}table{font-size:12px}}
</style><header>GIÁM SÁT TÀI XẾ · TRỊNH HƯNG LỢI</header>
<h1>Ngáp và nhắm mắt kéo dài</h1>
<p>Windows 1.1.6 → 1.1.7 · Android Beta 6 → Beta 7</p>
<p>Mỗi clip được tính một lần nếu có ít nhất một cảnh báo tương ứng. Thời gian xác nhận mặc định là 2 giây.</p>
""" + charts + """
<p>Biểu đồ thứ ba sử dụng lại 19 clip Microsleep, lấy một mẫu mỗi 3 khung hình thay vì mỗi 8 khung hình. Không cộng thêm vào 79 clip.</p>
<section><h3>Đối chiếu trên cùng 79 clip</h3><table><tr><th>Nhóm clip</th><th>Báo ngáp</th><th>Báo nhắm mắt</th></tr>
""" + table + """</table></section>
<h2>Giới hạn của phép thử</h2>
<p>Đã dùng một phần các clip để chỉnh ngưỡng. Nhãn theo clip chưa xác định thời điểm từng hành vi. Còn một clip nói chuyện có cảnh báo nhắm mắt cần xem lại.</p>
<p>Kết quả dựa trên số đo MediaPipe của Windows. Phép thử Kotlin dùng lại cùng số đo, chưa đánh giá camera hoặc ML Kit trên điện thoại thực.</p></html>"""


    if eyes:
        html = html.replace("Ngáp và nhắm mắt kéo dài", "Nhắm mắt kéo dài")
        html = html.replace("Windows 1.1.6 → 1.1.7 · Android Beta 6 → Beta 7",
                            "Windows 1.1.7 → 1.1.8 · Android Beta 7 → Beta 8")
        html = html.replace("Biểu đồ thứ ba sử dụng lại 19 clip Microsleep, lấy một mẫu mỗi 3 khung hình thay vì mỗi 8 khung hình. Không cộng thêm vào 79 clip.",
                            "Cả ba biểu đồ dùng cùng 19 clip Microsleep. Bảng bên dưới dùng bước 8 cho Microsleep và bước 4 cho các nhóm còn lại.")
    return html


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--eyes", action="store_true")
    args = parser.parse_args()
    path = "eyes-118.csv" if args.eyes else "attention-117.csv"
    with (Path("docs/results") / path).open() as f:
        report = render(list(csv.DictReader(f)), args.eyes)
    directory = Path("dist/v118" if args.eyes else "dist/v117")
    directory.mkdir(exist_ok=True, parents=True)
    (directory / "SoSanh.html").write_text(report, encoding="utf-8")
