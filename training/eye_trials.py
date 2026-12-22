"""Guided eye-closure test. Each accepted cue is one binary observation."""
import csv
import json
from collections import Counter
from pathlib import Path

TASKS = [
    ("Nhắm mắt 2 giây", 2, True),
    ("Nhắm mắt 3 giây", 3, True),
    ("Nhắm mắt 5 giây", 5, True),
    ("Chớp mắt nhanh một lần", 3, False),
    ("Nhìn xuống, giữ mắt mở", 3, False),
    ("Nhìn thẳng, mở mắt tự nhiên", 3, False),
]
PLAN = [i for _ in range(10) for i in (0, 3, 1, 4, 2, 5)]
TAIL = 0.6


def score(index, samples, elapsed):
    title, seconds, positive = TASKS[PLAN[index]]
    alarms = [round(t, 3) for t, face, dark, alarm in samples if alarm]
    code = ("TP" if alarms else "FN") if positive else ("FP" if alarms else "TN")
    return dict(luot=index+1, thao_tac=title, muc_tieu_s=seconds,
                thoi_gian_hieu_lenh_s=round(elapsed, 3), du_kien=int(positive),
                so_bao=len(alarms), ket_qua=code, khung=len(samples),
                thay_mat=sum(x[1] for x in samples), thieu_sang=sum(x[2] for x in samples),
                moc_bao_s=" | ".join(map(str,alarms)))


def summary(rows):
    c = Counter(r['ket_qua'] for r in rows)
    tp, fn, fp, tn = (c[k] for k in ('TP','FN','FP','TN'))
    def pct(a,b):
        return f"{100*a/b:.2f}%".replace('.',',') if b else 'Chưa xác định'
    return {
        'TP':tp, 'FN':fn, 'FP':fp, 'TN':tn,
        'Precision':pct(tp,tp+fp), 'Recall':pct(tp,tp+fn),
        'F1':pct(2*tp,2*tp+fn+fp), 'Accuracy':pct(tp+tn,len(rows)),
        'Tỷ lệ báo nhầm':pct(fp,fp+tn),
    }


def save(folder, rows, cfg, repeats):
    folder = Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    def write(name, content):
        tmp = folder/(name+'.tmp')
        tmp.write_text(content, encoding='utf-8')
        tmp.replace(folder/name)
    write('phien.json', json.dumps(dict(rows=rows, settings=cfg, repeats=repeats),
                                  ensure_ascii=False, indent=2))
    if not rows:
        return
    for name, items in [('ChiTiet',rows), ('TongHop',[summary(rows)])]:
        tmp = folder/(name+'.tmp')
        with tmp.open('w',newline='',encoding='utf-8-sig') as f:
            w = csv.DictWriter(f,fieldnames=list(items[0]))
            w.writeheader()
            w.writerows(items)
        tmp.replace(folder/(name+'.csv'))
    if len(rows)!=len(PLAN):
        return
    m=summary(rows)
    table=''
    for title,secs,positive in TASKS:
        part=[r for r in rows if r['thao_tac']==title]
        hits=sum(r['so_bao']>0 for r in part)
        correct=hits if positive else len(part)-hits
        table+=f'<tr><td>{title}</td><td>{len(part)}</td><td>{hits}</td><td>{correct}</td><td>{correct/len(part):.0%}</td></tr>'
    metrics=''.join(f'<tr><td>{k}</td><td>{v}</td></tr>' for k,v in m.items())
    frames=sum(r['khung'] for r in rows)
    face=sum(r['thay_mat'] for r in rows)
    dark=sum(r['thieu_sang'] for r in rows)
    write('BaoCao.html', f"""<!doctype html><html lang="vi"><meta charset="utf-8">
<title>Thử nghiệm webcam • 60 lượt</title>
<style>body{{max-width:850px;margin:4% auto;padding:12px;font:16px/1.55 'Segoe UI',sans-serif;color:#162441}}
table{{border-collapse:collapse;width:100%}}td,th{{text-align:right;padding:6px;border-bottom:1px solid #dde4ed}}
td:first-child,th:first-child{{text-align:left}}th,p:first-of-type{{background:#edf3ff;padding:12px}}a{{color:#423cbd}}</style>
<small>TRỊNH HƯNG LỢI　 /　 WINDOWS　 /　 {folder.name}</small>
<h1>Nhận diện nhắm mắt kéo dài</h1>
<p>Trong 60 lượt theo hiệu lệnh, hệ thống cảnh báo ở {m['TP']}/30 lượt yêu cầu nhắm mắt kéo dài,
bỏ sót {m['FN']} lượt và báo nhầm ở {m['FP']}/30 lượt đối chứng.
Precision đạt {m['Precision']}, Recall đạt {m['Recall']} và F1 đạt {m['F1']}.</p>
<table><tr><th>Thao tác</th><th>Lượt</th><th>Có báo</th><th>Đúng</th><th>Tỷ lệ đúng</th></tr>{table}</table>
<h2>Chỉ số theo lượt</h2><table>{metrics}</table>
<h2>Phương pháp và giới hạn</h2>
<p>Webcam số 0, MediaPipe và bộ xác nhận EyesClosed trên Windows, không chạy YOLO. Ngưỡng EAR cơ sở {cfg['ear']}, thời gian xác nhận {cfg['confirm_seconds']['EyesClosed']} giây.
Mỗi lượt tính tối đa một kết quả dương từ lúc bắt đầu đến {TAIL} giây sau hiệu lệnh kết thúc.
Có {repeats} lần yêu cầu làm lại hoặc tạm dừng giữa lượt. Đã ghi nhận khuôn mặt ở {face}/{frames} khung trong cửa sổ chấm, gồm tổng cộng {dark} khung thiếu sáng trên toàn bộ {frames} khung.</p>
<p>Công cụ sàng lọc thao tác bằng độ mở mắt và tư thế đầu từ cùng nguồn MediaPipe. Cách này có thể loại một số ca khó. Thời lượng thực sự nhắm mắt có thể lệch do phản xạ, nhất là ở mốc 2 giây. Kết quả mô tả một phiên tại chỗ, chưa đại diện cho nhiều tài xế hay điều kiện lái xe.</p>
<a href="ChiTiet.csv">Chi tiết từng lượt</a> · <a href="TongHop.csv">Tổng hợp CSV</a></html>""")
