"""Guided, seated HeadTurn trials. Reference geometry never reads detector alarms."""
import csv
import json
from statistics import median
from math import isfinite
from training.eye_trials import summary

TASKS = [
    ('Quay trái 4 giây',4,True), ('Quay phải 4 giây',4,True),
    ('Cúi đầu 4 giây',4,True), ('Quay trái nhanh 1,5 giây',1.5,False),
    ('Quay phải nhanh 1,5 giây',1.5,False), ('Nhìn thẳng 4 giây',4,False),
]
PLAN = [k for _ in range(10) for k in (0,4,2,5,1,3)]


def reading(face):
    if face is None or face.points is None:
        return None
    p=face.points
    # Raw camera coordinates, before mirroring. The user's left is camera right.
    middle=(p[33]+p[263])/2
    w=abs(p[263,0]-p[33,0])
    h=p[152,1]-middle[1]
    if min(w,h)<12 or face.yaw is None or face.pitch is None:
        return None
    x=(p[1,0]-middle[0])/w
    y=(p[1,1]-middle[1])/h
    data=tuple(map(float,(x,y,face.yaw,face.pitch)))
    return data if all(map(isfinite,data)) else None


def check(kind,duration,reference,trace):
    if len(reference)<8 or not trace:
        return 'Chưa đo được tư thế chuẩn. Giữ mặt trong khung khi đếm ngược.'
    x0,y0=map(median,zip(*(v[:2] for v in reference)))
    if abs(x0)>.18:
        return 'Nhìn thẳng khi đếm ngược và đặt webcam chính diện.'
    good=[(t,v) for t,v in trace if v is not None]
    times=[0]+[t for t,v in good]+[duration+.6]
    if len(good)<max(duration*8,.80*len(trace)) or max(b-a for a,b in zip(times,times[1:]))>.45:
        return 'Mất dấu mặt. Giữ mặt trong khung, giảm góc quay hoặc tăng ánh sáng.'
    held=0.
    for i,(t,v) in enumerate(good):
        x,y=v[0]-x0,v[1]-y0
        if kind in (0,3):
            matches=x>.115
        elif kind in (1,4):
            matches=x<-.115
        elif kind==2:
            matches=y>.05 and abs(x)<.18
        else:
            matches=abs(x)<.10 and abs(y)<.05
        if matches:
            held+=max(0,min(t+.12,times[i+2],duration)-t)
    if held<(.85*duration if kind==5 else .52 if kind in (3,4) else 3.05):
        return ('Chưa thấy nhìn thẳng đủ lâu.' if kind==5 else
                'Cúi cả đầu, đừng chỉ nhìn xuống bằng mắt.' if kind==2 else
                'Chưa thấy quay đúng bên đủ lâu. Quay theo bên của bạn đến tiếng trầm.')
    return ''


def score(index,samples,elapsed,reference,trace):
    title,seconds,pos=TASKS[PLAN[index]]
    alarms=[round(t,3) for t,face,dark,alert in samples if alert]
    code=('TP' if alarms else 'FN') if pos else ('FP' if alarms else 'TN')
    good=[v for t,v in trace if v and t<=seconds]
    return dict(luot=index+1,thao_tac=title,muc_tieu_s=seconds,thuc_te_s=round(elapsed,3),
                du_kien=int(pos),so_bao=len(alarms),ket_qua=code,khung=len(samples),
                thay_mat=sum(x[1] for x in samples),thieu_sang=sum(x[2] for x in samples),
                moc_bao_s=' | '.join(map(str,alarms)),
                yaw_chuan=round(median(x[2] for x in reference),2),
                pitch_chuan=round(median(x[3] for x in reference),2),
                yaw_trung_vi=round(median(x[2] for x in good),2),
                pitch_trung_vi=round(median(x[3] for x in good),2))


def save(folder,rows,cfg,repeats):
    folder.mkdir(exist_ok=True,parents=True)
    def write(name,text):
        tmp=folder/(name+'.tmp')
        tmp.write_text(text,encoding='utf8')
        tmp.replace(folder/name)
    write('phien.json',json.dumps(dict(rows=rows,settings=cfg,repeats=repeats),ensure_ascii=False,indent=2))
    stats=summary(rows)
    for name,data in [('ChiTiet',rows),('TongHop',[stats])]:
        tmp=folder/(name+'.tmp')
        with tmp.open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
        tmp.replace(folder/(name+'.csv'))
    if len(rows)!=60:
        return
    table=''
    for title,_,pos in TASKS:
        part=[r for r in rows if r['thao_tac']==title]
        alarms=sum(bool(r['so_bao']) for r in part)
        hits=alarms if pos else len(part)-alarms
        table+=f'<tr><td>{title}</td><td>{len(part)}</td><td>{alarms}</td><td>{hits}</td><td>{hits/len(part):.0%}</td></tr>'
    values=''.join(f'<tr><td>{k}</td><td>{v}</td></tr>' for k,v in stats.items())
    write('BaoCao.html',f"""<!doctype html><html lang="vi"><meta charset="utf-8">
<title>Thử nghiệm hướng đầu • 60 lượt</title><style>body{{max-width:870px;margin:4% auto;padding:16px;color:#183451;font:16px/1.6 'Segoe UI',sans-serif}}
table{{border-collapse:collapse;width:100%}}th,td{{text-align:right;padding:7px;border-bottom:1px solid #dae3ef}}td:first-child,th:first-child{{text-align:left}}
th,aside{{background:#eef3ff}}aside{{padding:16px}}</style>
<small>TRỊNH HƯNG LỢI　 /　 WEBCAM　 /　 {folder.name}</small>
<h1>Phát hiện quay hoặc cúi đầu kéo dài</h1>
<aside>Trong 60 lượt được chấp nhận, ứng dụng phát hiện {stats['TP']}/30 lượt quay hoặc cúi kéo dài,
bỏ sót {stats['FN']} lượt và báo nhầm {stats['FP']}/30 lượt đối chứng. Precision đạt {stats['Precision']},
Recall đạt {stats['Recall']}, F1 đạt {stats['F1']} và Accuracy đạt {stats['Accuracy']}.</aside>
<h2>Kết quả theo thao tác</h2><table><tr><th>Thao tác</th><th>Lượt</th><th>Có báo</th><th>Đúng</th><th>Tỷ lệ đúng</th></tr>{table}</table>
<h2>Phân loại theo lượt</h2><table>{values}</table>
<h2>Phương pháp và giới hạn</h2><p>Webcam Windows, MediaPipe và solvePnP, ngưỡng cấu hình yaw {cfg['yaw']}°, pitch {cfg['pitch']}°, xác nhận sau {cfg['confirm_seconds']['HeadTurn']} giây.
Tính một kết quả dương khi có ít nhất một HeadTurn từ tiếng bắt đầu đến 0,6 giây sau tiếng kết thúc. Bộ đếm xác nhận được đặt lại mỗi lượt. Không tính sự kiện quay đầu qua lại hoặc dự đoán YOLO.</p>
<p>Ghi nhận {repeats} lần tạm dừng hoặc thử lại trước khi hoàn thành. Tư thế chuẩn dùng để sàng lọc thao tác bằng dịch chuyển tương đối của mũi với mắt và cằm. Cảnh báo dùng độ lệch so với tư thế đầu phiên và chuyển động tương đối của mũi so với hai má, trán và cằm. Các cột yaw, pitch trong CSV là góc solvePnP gốc. Hai phép đo dùng chung mốc khuôn mặt nên có thể loại ca khó. Kết quả mô tả một người thử tại bàn, chưa xác minh bằng nhãn độc lập.</p>
<a href="ChiTiet.csv">Chi tiết</a> · <a href="TongHop.csv">Chỉ số</a></html>""")

