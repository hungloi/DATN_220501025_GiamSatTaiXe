"""Compare live results to a replay of rounded scalar samples; no camera access."""
from pathlib import Path
import json
import csv
import sys
from app.monitoring.attention_tracker import AttentionTracker
from app.monitoring.event_processor import EventProcessor
from training.eye_trials import summary
from training.turn_trials import INDICES, PLAN, TASKS
from app.config import ROOT

OLD = ROOT/"dist/NgapQuay60/20261222-195122-455900/phien.json"


def replay(row,cfg):
    tracker=AttentionTracker(cfg)
    processor=EventProcessor(cfg['confirm_seconds'],cfg['release_seconds'])
    alarms=[]
    for t,yaw,x,_ in row['angles']:
        signals={}
        if x is None or yaw is None:
            tracker.update(None,None,t)
        else:
            tracker.update_turns(signals,t,yaw,x)
        if list(processor.update(signals,t)):
            alarms.append(t)
    return alarms


def report(folder):
    session=json.loads((folder/'phien.json').read_text(encoding='utf8'))
    rows=session['rows']
    old=json.loads(OLD.read_text(encoding='utf8'))['rows']
    before=[old[i] for i in INDICES]
    details=[]
    for i,r in enumerate(rows):
        assert r['thao_tac']==before[i]['thao_tac']==TASKS[PLAN[i]][0]
        alarms=replay(r,session['settings'])
        expected=bool(r['du_kien'])
        assert expected==TASKS[PLAN[i]][2]
        code=('T' if bool(alarms)==expected else 'F')+('P' if alarms else 'N')
        details.append(dict(luot=i+1,thao_tac=r['thao_tac'],live=r['ket_qua'],ket_qua=code,moc_bao_s=alarms))
    groups=[('Trước',before),('Webcam mới',rows),('Phát lại toàn bộ',details),
            ('Phát lại lượt 1–14',details[:14]),('Phát lại từ lượt 15',details[14:])]
    stats=[{'Phép đo':label,'Lượt':len(group),**summary(group)} for label,group in groups]
    for s in stats:
        print(s)
    if len(rows)==30:
        for name,data in [('PhatLai.csv',details),('SoSanh.csv',stats)]:
            with (folder/name).open('w',encoding='utf-8-sig',newline='') as f:
                w=csv.DictWriter(f,fieldnames=list(data[0]))
                w.writeheader()
                w.writerows(data)


if __name__=='__main__':
    report(Path(sys.argv[1]))
