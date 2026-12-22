"""One scripted event per positive trial. No image storage."""
import csv
import json
from statistics import median
from math import hypot, isfinite
from training.eye_trials import summary, TAIL

NAMES = {'Yawning': 'Ngáp mô phỏng', 'RepeatedHeadTurns': 'Quay đầu qua lại'}
TASKS = [
    ('Giả ngáp, mở rộng miệng 4 giây', 4, True),
    ('Khép miệng, nhìn thẳng 4 giây', 4, False),
    ('Mở miệng 1 giây rồi khép lại', 4, False),
    ('Quay trái → phải → trái', 6, True),
    ('Quay một bên rồi nhìn thẳng', 6, False),
    ('Nhìn thẳng 6 giây', 6, False),
]
PLAN = [k for i in range(15) for k in (0, 4 if i%3 else 5, 1 if i%3==0 else 2, 3)]


def reading(face):
    if face is None or face.points is None:
        return None
    p = face.points
    w = abs(float(p[263,0]-p[33,0]))
    if w < 12:
        return None
    x = float(p[1,0] - (p[33,0]+p[263,0])/2)/w
    gap = hypot(*(p[13,:2]-p[14,:2]))/w
    return (x,gap) if isfinite(x+gap) else None


def check(k,duration,reference,trace):
    if len(reference)<8:
        return 'Chưa đủ mẫu khi chuẩn bị.'
    x0,g0 = map(median,zip(*reference))
    if abs(x0)>.18 or g0>.08:
        return 'Nhìn thẳng, khép miệng trong lúc đếm ngược.'
    good = [(t,v) for t,v in trace if v is not None]
    times = [0]+[t for t,v in good]+[duration+TAIL]
    if len(good)<duration*6 or max(b-a for a,b in zip(times,times[1:]))>.55:
        return 'Mất dấu mặt. Giảm góc quay hoặc tăng ánh sáng.'
    longest = run = 0
    sides = []
    side = held = 0
    for i,(t,(x,g)) in enumerate(good):
        dt = max(0,min(times[i+2],duration,t+.15)-t)
        run = run+dt if g-g0>.105 else 0
        longest = max(longest,run)
        s = 0 if abs(x-x0)<.105 else (1 if x>x0 else -1)
        held = held+dt if s==side else dt
        side = s
        if s and held>=.30 and (not sides or sides[-1]!=s):
            sides.append(s)
    if k==0 and longest<2.1:
        return 'Mở miệng như đang ngáp, giữ đến tiếng trầm.'
    if k==1 and longest>.4:
        return 'Giữ miệng khép tự nhiên.'
    if k==2 and not .22<=longest<=1.65:
        return 'Chỉ mở miệng khoảng 1 giây rồi khép lại.'
    if k==3 and sides not in ([1,-1,1],[-1,1,-1]):
        return 'Cần 3 lần quay xen kẽ. Mỗi tiếng bíp đổi bên, giữ khoảng 1 giây.'
    if k==4 and (len(sides)!=1 or abs(good[-1][1][0]-x0)>.10):
        return 'Quay một bên khoảng 2 giây, sau đó nhìn thẳng.'
    if k==5 and sides:
        return 'Giữ đầu nhìn thẳng trong suốt lượt.'
    return ''


def score(index,samples,elapsed,reference,trace):
    k = PLAN[index]
    title,seconds,pos = TASKS[k]
    kind = 'Yawning' if k<3 else 'RepeatedHeadTurns'
    alarms = [round(t,3) for t,face,dark,alarm in samples if alarm]
    code = ('TP' if alarms else 'FN') if pos else ('FP' if alarms else 'TN')
    return dict(luot=index+1,hanh_vi=NAMES[kind],thao_tac=title,du_kien=int(pos),
                ket_qua=code,so_bao=len(alarms),moc_bao_s=' | '.join(map(str,alarms)),
                hieu_lenh_s=round(elapsed,3),khung=len(samples),thay_mat=sum(s[1] for s in samples))


def totals(rows):
    for name in NAMES.values():
        group = [r for r in rows if r['hanh_vi']==name]
        a = summary(group)
        n = a['TP']+a['FN']
        extra = sum(max(0,r['so_bao']-1) for r in group)
        den = 2*a['TP']+a['FP']+extra+a['FN']
        yield {'Hành vi':name,'Lượt':len(group),**a,
               'Tỷ lệ bỏ sót':f"{100*a['FN']/n:.2f}%" if n else '—',
               'Báo dư':extra,'F1 sự kiện theo hiệu lệnh':f"{200*a['TP']/den:.2f}%" if den else '—'}


def save(folder,rows,cfg,repeats,*,turn_summary=None):
    import xlsxwriter
    folder.mkdir(parents=True,exist_ok=True)
    tables = [('TongHop',list(totals(rows))),('ChiTiet',rows)]
    target=30 if turn_summary else 60
    if turn_summary:
        tables=[('TongHop',[turn_summary]),('ChiTiet',[{k:v for k,v in r.items() if k!='angles'} for r in rows]),
                ('GocQuay',[dict(luot=r['luot'],giay=t,yaw=y,lech_mui=x,so_ben_dang_dem=n)
                            for r in rows for t,y,x,n in r['angles']])]
    for name,data in tables:
        path = folder/(name+'.tmp')
        with path.open('w',newline='',encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f,fieldnames=list(data[0]))
            writer.writeheader()
            writer.writerows(data)
        path.replace(folder/(name+'.csv'))
    if len(rows)==target:
        tmp = folder/'report.tmp'
        with xlsxwriter.Workbook(str(tmp)) as book:
            header = book.add_format(dict(bold=True,bg_color='#283C80',font_color='white'))
            percent = book.add_format(dict(num_format='0.00%'))
            for name,data in tables:
                ws = book.add_worksheet(name)
                ws.freeze_panes(1,1)
                ws.write_row(0,0,list(data[0]),header)
                ws.set_row(0,26)
                for i,row in enumerate(data,1):
                    for j,v in enumerate(row.values()):
                        if isinstance(v,str) and v.endswith('%'):
                            ws.write_number(i,j,float(v[:-1].replace(',','.'))/100,percent)
                        else:
                            ws.write(i,j,v)
                ws.autofit()
            ws = book.add_worksheet('Phương pháp')
            ws.set_column(0,0,125)
            ws.write(0,0,f'Windows • Webcam • {target} lượt hợp lệ • '+folder.name,header)
            ws.write_column(1,0,[
                'Mỗi hành vi có 15 lượt dương và 15 lượt đối chứng. Chỉ chấm hành vi được giao trong lượt.',
                'Cửa sổ tính từ tiếng bắt đầu đến 0,6 giây sau tiếng kết thúc. Tách trạng thái giữa các lượt.',
                'TP, FP, FN, TN và các tỷ lệ theo lượt. F1 sự kiện ghép tối đa 1 báo mỗi lượt dương, báo dư tính thêm vào FP.',
                'Kiểm tra thao tác và phát hiện cùng dùng Face Mesh. Kết quả phụ thuộc người thử và điều kiện webcam.',
                'Không suy ra F1 trên video tự nhiên. Không lưu ảnh hoặc âm thanh.',
                f'Số lần tạm dừng hoặc làm lại: {repeats}',
                f"MAR {cfg['mar']} | Ngáp {cfg['confirm_seconds']['Yawning']} s | Quay {cfg['head_turn_count']} lần trong {cfg['head_turn_window']} s | Góc {cfg['yaw']}°"])
            if turn_summary:
                ws.write(9,0,'Bản mới kết hợp góc và độ lệch mũi theo má, giữ mỗi bên ít nhất 0,32 giây. Chỉ đếm đổi bên.')
        tmp.replace(folder/'BaoCao.xlsx')
    tmp = folder/'phien.tmp'
    tmp.write_text(json.dumps(dict(rows=rows,settings=cfg,repeats=repeats),ensure_ascii=False),encoding='utf8')
    tmp.replace(folder/'phien.json')
