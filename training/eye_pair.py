"""Paired descriptive export for the original session and a guided repeat."""
import csv
import json
from training.eye_trials import summary, TASKS, PLAN

FIRST = '20261222-074535-340167'


def combine(folder):
    first=folder.parent/FIRST/'phien.json'
    if not first.exists() or folder.name==FIRST:
        return folder/'BaoCao.html'
    a,b=[json.loads(p.read_text(encoding='utf-8')) for p in (first,folder/'phien.json')]
    one,two=a['rows'],b['rows']
    for rows in (one,two):
        if len(rows)!=60 or any((r['luot'],r['thao_tac'],r['du_kien']) !=
                (i+1,TASKS[k][0],int(TASKS[k][2])) for i,(k,r) in enumerate(zip(PLAN,rows))):
            raise ValueError('Cấu trúc phiên không khớp. Giữ báo cáo riêng từng phiên.')
    sets=[one,two,one+two]
    stats=[summary(rows) for rows in sets]
    labels=['Phiên 1','Phiên 2','Gộp']
    with (folder/'TongHop120.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['Phiên','Số lượt',*stats[0]])
        for label,rows,m in zip(labels,sets,stats):
            w.writerow([label,len(rows),*m.values()])
    with (folder/'ChiTiet120.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['phien',*one[0]])
        w.writeheader()
        for i,rows in enumerate(sets[:2]):
            w.writerows(dict(phien=i+1,**r) for r in rows)
    def line(name,values):
        return '<tr><td>'+name+'</td>'+''.join(f'<td>{v}</td>' for v in values)+'</tr>'
    metrics=''.join(line(k,[s[k] for s in stats]) for k in stats[0])
    details=''
    for title,_,positive in TASKS:
        cells=[]
        for rows in sets:
            sub=[r for r in rows if r['thao_tac']==title]
            correct=sum((r['so_bao']>0)==positive for r in sub)
            cells.append(f'{correct}/{len(sub)} ({correct/len(sub):.0%})')
        details+=line(title,cells)
    m=stats[-1]
    header='<th>Phiên 1</th><th>Phiên 2</th><th>Gộp</th></tr>'
    report=folder/'BaoCao120.html'
    report.write_text(f"""<!doctype html><html lang="vi"><meta charset="utf-8">
<title>Hai phiên thử webcam • Trịnh Hưng Lợi</title>
<style>body{{max-width:850px;margin:3% auto;padding:16px;color:#172747;font:16px/1.55 'Segoe UI',sans-serif}}
th,td{{text-align:right;padding:7px;border-bottom:1px solid #d8dfec}}td:first-child,th:first-child{{text-align:left}}
table{{width:100%;border-collapse:collapse}}th,aside{{background:#eaf2ff}}aside{{padding:16px}}a{{color:#3834b7}}</style>
<small>TRỊNH HƯNG LỢI　 /　 WINDOWS　 /　 WEBCAM</small><h1>Nhắm mắt kéo dài · 120 lượt</h1>
<aside>Qua hai phiên thử theo hiệu lệnh, hệ thống phát hiện {m['TP']}/60 lượt nhắm mắt kéo dài, bỏ sót {m['FN']} lượt
và báo nhầm {m['FP']}/60 lượt đối chứng. Accuracy đạt {m['Accuracy']}, Precision đạt {m['Precision']},
Recall đạt {m['Recall']} và F1 đạt {m['F1']}. Các chỉ số gộp được tính từ tổng số lượt của hai phiên.</aside>
<h2>Phân loại đúng theo thao tác</h2><table><tr><th>Thao tác</th>{header}{details}</table>
<h2>Kết quả theo phiên</h2><table><tr><th>Chỉ số</th>{header}{metrics}</table>
<h2>Phương pháp và hạn chế</h2><p>Hai phiên dùng MediaPipe và bộ xác nhận EyesClosed trên Windows, ngưỡng thời gian
lần lượt {a['settings']['confirm_seconds']['EyesClosed']} và {b['settings']['confirm_seconds']['EyesClosed']} giây.
Mỗi lượt tính tối đa một kết quả dương đến 0,6 giây sau tiếng kết thúc. Phiên đầu người tham gia tự xác nhận.
Phiên sau công cụ ước lượng thao tác qua độ mở mắt so với lúc chuẩn bị và vị trí mũi so với mắt, cằm.
Số lần làm lại hoặc tạm dừng lần lượt là {a['repeats']} và {b['repeats']}.</p>
<p>Bộ kiểm tra thao tác không đọc kết quả cảnh báo nhưng dùng chung mốc khuôn mặt nên có thể loại những ca khó.
Việc đổi cách xác nhận có thể ảnh hưởng kết quả. Chỉ dùng số gộp để mô tả hai phiên của người tham gia,
không suy ra mức cải thiện thuật toán hoặc hiệu năng trên các tài xế khác.</p>
<a href="ChiTiet120.csv">120 lượt</a> · <a href="TongHop120.csv">Tổng hợp</a> ·
<a href="../{FIRST}/BaoCao.html">Phiên 1</a> · <a href="BaoCao.html">Phiên 2</a></html>""",encoding='utf-8')
    return report

