"""Compare a full guided repeat and hash-matched Normal replay. Run from project root."""
import csv
import json
from collections import Counter
from pathlib import Path
import shutil
import zipfile
from html import escape
from training.head_trials import PLAN, TASKS

DEST = Path('dist/SoSanhHuongDau')
OLD = Path('dist/HuongDau60/20261222-084102-193226')


def read(p):
    with p.open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def write(name, headers, rows):
    with (DEST/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)


def session(folder):
    meta=json.loads((folder/'phien.json').read_text(encoding='utf8'))
    rows=meta['rows']
    assert len(rows)==60 and read(folder/'ChiTiet.csv')==[{k:str(v) for k,v in r.items()} for r in rows]
    for i,(k,r) in enumerate(zip(PLAN,rows)):
        task,seconds,pos=TASKS[k]
        assert (r['luot'],r['thao_tac'],r['muc_tieu_s'],bool(r['du_kien']))==(i+1,task,seconds,pos)
        predicted=bool(r['so_bao'])
        assert r['ket_qua']==('T' if predicted==pos else 'F')+('P' if predicted else 'N')
        assert r['thay_mat']<=r['khung'] and r['khung']>0
    cfg=meta['settings']
    assert (cfg['yaw'],cfg['pitch'],cfg['confirm_seconds']['HeadTurn'])==(30,25,3)
    return meta


def metrics(data):
    def ratio(x,y):
        return x/y if y else None
    c=Counter(r['ket_qua'] for r in data['rows'])
    a,b,f,t=[c[k] for k in ('TP','FN','FP','TN')]
    assert a+b==t+f==30
    return [a,b,f,t,ratio(a,a+f),a/30,2*a/(2*a+b+f),(a+t)/60,f/30]


def fmt(x):
    if x is None:
        return 'Không xác định'
    return (f'{100*x:.2f}%'.replace('.',',') if isinstance(x,float) else str(x))


def video_rows(rows):
    counts=Counter()
    for r in rows:
        entries=r['events'].split()
        assert len(entries)==int(r['event_count'])
        counts.update(x.split('@')[0] for x in entries)
    return counts


def table(header,rows):
    def tr(tag,row):
        return '<tr>'+''.join(f'<{tag}>{escape(str(v))}</{tag}>' for v in row)+'</tr>'
    return '<table>'+tr('th',header)+''.join(tr('td',r) for r in rows)+'</table>'


def main():
    new=sorted(Path('dist/HuongDauSau').glob('*/phien.json'))[-1].parent
    sessions=[session(OLD),session(new)]
    for folder,tag in [(OLD,'Truoc'),(new,'Sau')]:
        for name in ['ChiTiet','TongHop']:
            shutil.copyfile(folder/(name+'.csv'),DEST/('Webcam'+tag+name+'.csv'))
    compare=[]
    for title,_,pos in TASKS:
        values=[sum(r['ket_qua'].startswith('T') for r in s['rows'] if r['thao_tac']==title) for s in sessions]
        compare.append([title,*[str(x)+'/10' for x in values],values[1]-values[0]])
    hdr=['Thao tác','Đúng trước','Đúng sau','Chênh lệch (lượt)']
    write('ThaoTac.csv',hdr,compare)
    before,after=map(metrics,sessions)
    names=['TP','FN','FP','TN','Precision','Recall','F1','Accuracy','Tỷ lệ báo nhầm']
    results=[]
    for i,(x,y) in enumerate(zip(before,after)):
        if None in (x,y):
            delta='—'
        else:
            delta=str(y-x) if i<4 else f'{100*(y-x):+.2f} điểm %'.replace('.',',')
        results.append([names[i],fmt(x),fmt(y),delta])
    scores=['Chỉ số','Trước','Sau','Thay đổi']
    write('ChiSo.csv',scores,results)
    shutil.copyfile('docs/results/windows-normal.csv',DEST/'VideoTruoc.csv')
    v0,pilot,filtered,v1=[read(DEST/name) for name in ['VideoTruoc.csv','VideoSau.csv','VideoChot.csv','VideoCuoi.csv']]
    assert len(pilot)==60
    for trial,final in zip(pilot,v1):
        assert trial['sha256']==final['sha256']
        def sustained(row):
            return [e for e in row['events'].split() if e.startswith('HeadTurn@')]
        assert sustained(trial)==sustained(final), trial['file']
    assert len(v0)==len(v1)==len({r['sha256'] for r in v0})==60
    for a,b in zip(v0,v1):
        for k in ['file','sha256','frames','fps','seconds','stride','samples']:
            assert a[k]==b[k],(a['file'],k)
    sec=sum(float(r['seconds']) for r in v0)
    assert round(sec,2)==1243.94
    x,y=map(video_rows,(v0,v1))
    mid=video_rows(pilot)
    changes=[[a['file'],a['events'],b['events'],c['events']] for a,b,c in zip(v0,pilot,v1)]
    write('DoiChieu60Video.csv',['Tệp','Trước','Sau hiệu chỉnh mốc','Cuối cùng'],changes)
    keys=sorted(set(x)|set(y)|{'HeadTurn','RepeatedHeadTurns','Drinking','EyesClosed','Yawning'})
    vr=[[k,x[k],y[k],y[k]-x[k]] for k in keys]
    vr.append(['Tổng',x.total(),y.total(),y.total()-x.total()])
    clip=[sum(bool(r['events']) for r in rows) for rows in (v0,v1)]
    vr.append(['Clip có báo',*clip,clip[1]-clip[0]])
    vh=['Loại','Trước','Sau','Chênh lệch']
    write('SoSanhVideo.csv',vh,vr)
    extra=f"Ở bước trung gian (VideoSau.csv), số báo quay qua lại là {mid['RepeatedHeadTurns']} so với {x['RepeatedHeadTurns']} trước đó. Sau khi yêu cầu mỗi bên vượt ngưỡng liên tục ít nhất 0,45 giây để tính một lượt, số báo quay qua lại là {video_rows(filtered)['RepeatedHeadTurns']} (VideoChot.csv). Bản cuối (VideoCuoi.csv) đếm quay qua lại theo trục camera ban đầu và loại góc đảo bất thường, còn {y['RepeatedHeadTurns']} lần. Các mốc HeadTurn kéo dài giữa hai bước này trùng khớp trên 60 clip. Bước đếm lượt không tác động tới phép thử webcam HeadTurn. Chưa đo khả năng phát hiện quay qua lại thật trên tập có nhãn."
    stats=[]
    for s in sessions:
        rows=s['rows']
        late=sum(bool(r['so_bao']) and float(r['moc_bao_s'].split()[0])>r['thuc_te_s'] for r in rows)
        stats.append([sum(r['khung'] for r in rows),sum(r['thay_mat'] for r in rows),sum(r['thieu_sang'] for r in rows),late,s['repeats']])
    qlabels=['Khung xử lý','Có mặt','Thiếu sáng','Báo trong khoảng chờ','Tạm dừng hoặc làm lại']
    qc=[[label,a,b] for label,a,b in zip(qlabels,*stats)]
    failures=[r['luot'] for r in sessions[1]['rows'] if r['ket_qua'].startswith('F')]
    wc=f"""Trong hai phiên webcam trên cùng người tham gia, mỗi phiên 60 lượt được chấp nhận gồm 30 lượt quay hoặc cúi đầu kéo dài và 30 lượt đối chứng. Số lượt dương được phát hiện thay đổi từ {before[0]}/30 thành {after[0]}/30. Số lượt báo nhầm là {before[2]}/30 trước và {after[2]}/30 sau. Recall lần lượt đạt {fmt(before[5])} và {fmt(after[5])}, F1 đạt {fmt(before[6])} và {fmt(after[6])}, Accuracy đạt {fmt(before[7])} và {fmt(after[7])}."""
    video=f"""Trên cùng 60 video YawDD Normal dài tổng cộng 20 phút 43,94 giây, số cảnh báo quay hoặc cúi đầu kéo dài thay đổi từ {x['HeadTurn']} thành {y['HeadTurn']}. Tổng số cảnh báo mọi loại thay đổi từ {x.total()} thành {y.total()}, tương ứng {x.total()*60/sec:.2f} và {y.total()*60/sec:.2f} lần/phút. Đây là tần suất phát cảnh báo. Tập video thiếu nhãn thời gian độc lập nên chưa xác định số cảnh báo sai thực sự.""".replace('3.09','3,09').replace(f'{y.total()*60/sec:.2f}',f'{y.total()*60/sec:.2f}'.replace('.',','))
    method="""Windows dùng MediaPipe và solvePnP. Bản sau lấy trung vị tư thế đầu phiên trong khoảng 1,4–2 giây, lọc trung vị trên cửa sổ 0,16 giây, kết hợp độ lệch góc với dịch chuyển tương đối của mũi so với má, trán và cằm. Các ngưỡng cấu hình vẫn là 30° và 25° nhưng tín hiệu kết hợp chỉ là ước lượng. Hệ thống cho phép gián đoạn ngắn tối đa 0,30 giây, trừ thời gian gián đoạn khi xác nhận 3 giây. Khi mất mặt trên 2 giây, hệ thống lấy lại mốc. Nếu ban đầu nhìn lệch, mốc có thể sai."""
    limits="""Mỗi lượt tính tối đa một lần dương tính nếu xuất hiện HeadTurn đến 0,6 giây sau tiếng kết thúc. Tư thế đúng bên được sàng lọc qua mốc mũi, mắt và cằm. Điểm số đánh giá cảnh báo kéo dài, không đánh giá phân loại bên quay hoặc quay qua lại. Hai lần thực hiện có thể khác góc và thời lượng. Cùng dùng mốc khuôn mặt để sàng lọc và cảnh báo, có thể loại ca khó. Dữ liệu chỉ mô tả một người và các clip đã khảo sát, chưa đại diện cho các tài xế khác."""
    strict=[]
    for tag,s in zip(['Trước','Sau'],sessions):
        live=[r for r in s['rows'] if r['so_bao'] and float(r['moc_bao_s'].split()[0])<=r['thuc_te_s']]
        tp=sum(r['du_kien'] for r in live)
        fp=len(live)-tp
        strict.append([tag,tp,fp,fmt(tp/30),fmt((tp+30-fp)/60)])
    sh=['Phiên','TP','FP','Recall','Accuracy']
    write('DenTiengTram.csv',sh,strict)
    caution=f"Phân tích bổ sung khi chỉ ghi nhận đến tiếng kết thúc. Số lượt dương có cảnh báo trước hoặc đúng tiếng trầm là {strict[0][1]}/30 ở phiên cũ và {strict[1][1]}/30 ở phiên mới. Phiên mới có {sessions[1]['repeats']} lần thử lại hoặc tạm dừng. Điểm số chính áp dụng quy tắc 0,6 giây giống nhau ở hai phiên. Không coi kết quả này là độ chính xác trên mọi điều kiện."
    diff=f"Cảnh báo quay qua lại sau lọc còn {y['RepeatedHeadTurns']} lần so với {x['RepeatedHeadTurns']} lần ban đầu. Cần kiểm tra riêng các chuyển động sang hai bên có nhãn thời gian trước khi kết luận về độ tin cậy của chức năng này."
    intro='So sánh trước và sau hiệu chỉnh hướng đầu'
    lines=[intro,wc,caution,video,extra,diff,method,limits]
    (DEST/'NhanXet.txt').write_text('\n\n'.join(lines),encoding='utf-8-sig')
    report=f"""<!doctype html><html lang="vi"><meta charset="utf-8"><title>{intro}</title><style>
body{{max-width:940px;margin:3% auto;padding:18px;color:#182e49;font:16px/1.5 'Segoe UI',sans-serif}}table{{width:100%;border-collapse:collapse}}td,th{{padding:7px;text-align:right;border-bottom:1px solid #dce6ef}}td:first-child,th:first-child{{text-align:left}}th,aside{{background:#eaf1fd}}aside{{padding:14px}}a{{color:#3037ba}}h2{{break-after:avoid}}tr{{break-inside:avoid}}</style>
<small>TRỊNH HƯNG LỢI　/　220501025　/　WINDOWS</small><h1>{intro}</h1>
<h2>1. Webcam · 60 lượt mỗi phiên</h2><aside>{wc}</aside>
{table(hdr,compare)}<p>Chênh lệch tính bằng kết quả sau trừ trước. Các lượt chưa khớp hiệu lệnh ở phiên sau gồm {', '.join(map(str,failures)) or 'không có'}.</p>
{table(scores,results)}<p>Phiên trước {OLD.name} · Phiên sau {new.name}</p>
{table(['Kiểm tra dữ liệu','Trước','Sau'],qc)}
<h3>Độ nhạy theo thời điểm dừng chấm</h3>{table(sh,strict)}<p>{caution}</p>
<h2>2. Phát lại 60 video</h2><aside>{video}</aside>{table(vh,vr)}<p>{extra}</p><p>{diff}</p>
<p>Đối chiếu mã SHA-256 từng tệp. Mỗi lượt dùng ONNX 416 px CPU, lấy mỗi khung thứ tư, 9.335 mẫu trên 37.281 khung. Mỗi video bắt đầu lại trạng thái theo dõi. Không so sánh trực tiếp 40 trường hợp nghi nhầm từ lần rà ảnh trước với tổng số báo lần này.</p>
<h2>3. Phương pháp và giới hạn</h2><p>{method}</p><p>{limits}</p>"""
    files=[DEST/n for n in ('DenTiengTram.csv','ChiSo.csv','ThaoTac.csv','SoSanhVideo.csv','DoiChieu60Video.csv',
        'WebcamTruocChiTiet.csv','WebcamSauChiTiet.csv','WebcamTruocTongHop.csv',
        'WebcamSauTongHop.csv','VideoTruoc.csv','VideoSau.csv','VideoChot.csv','VideoCuoi.csv','NhanXet.txt')]
    report+='<p>'+' · '.join(f'<a href="{f.name}">{f.name}</a>' for f in files)+'</p></html>'
    (DEST/'BaoCao.html').write_text(report,encoding='utf8')
    with zipfile.ZipFile(DEST.with_suffix('.zip'),'w',zipfile.ZIP_DEFLATED) as z:
        for p in [*files,DEST/'BaoCao.html']:
            z.write(p,p.name)
    with zipfile.ZipFile(DEST.with_suffix('.zip')) as z:
        assert z.testzip() is None
    print(compare,results,vr,qc,failures,sep='\n')


if __name__=='__main__':
    main()
