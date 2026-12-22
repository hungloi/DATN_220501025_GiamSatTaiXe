"""Cue compliance estimates. Never use detector alerts to decide whether to retry."""
from statistics import median
from math import isfinite


def reading(face):
    if face is None or not isfinite(face.ear):
        return None
    pts = face.points
    # Relative nose height increases when the head tilts down.
    eyes = (pts[33, 1] + pts[263, 1]) / 2
    return float(face.ear), float((pts[1, 1] - eyes) / max(1, pts[152, 1] - eyes))


def check(kind, duration, reference, trace):
    """trace contains relative timestamps and (EAR, nose height) or None."""
    if len(reference)<8 or not trace or len(trace)<duration*8:
        return 'Chưa đủ mẫu. Giữ mặt trong khung và kiểm tra ánh sáng.'
    base, nose = map(median,zip(*reference))
    if base < .12:
        return 'Chưa đo rõ mắt mở. Nhìn thẳng và mở mắt khi đếm ngược.'
    good=[(t,x) for t,x in trace if x is not None]
    times=[0]+[t for t,x in good]+[duration+.6]
    if len(good)<.85*len(trace) or max(b-a for a,b in zip(times,times[1:]))>.38:
        return 'Mất dấu khuôn mặt hoặc gián đoạn camera. Giữ mặt trong khung.'
    # Integrate time below a threshold relative to the participant's open eyes.
    runs=[]
    down=0
    for i,(t,(ear,y)) in enumerate(good):
        end=min(t+.12, times[i+2])
        if y-nose>.045 and ear>.45*base:
            down+=end-t
        if ear < .76*base:
            if runs and t-runs[-1][1] < .115:
                runs[-1][1]=end
            else:
                runs.append([t,end])
    start,end=max(runs,key=lambda r:r[1]-r[0],default=(0,0))
    length=end-start
    if kind<3:
        if start>.75 or length<duration-.55 or end<duration-.4:
            return 'Chưa thấy nhắm mắt đủ lâu. Nhắm ngay tiếng cao, mở khi nghe tiếng trầm.'
        if not any(t>duration+.1 and x[0]>=base*.8 for t,x in good):
            return 'Chưa thấy mở mắt lại. Mở ngay khi nghe tiếng trầm.'
    elif kind==3:
        if len([r for r in runs if r[0]<duration])!=1 or length>.55 or start>=duration:
            return 'Chưa thấy đúng một nhịp chớp. Chớp rõ một lần rồi mở mắt.'
    elif kind==4:
        if down<duration*.45:
            return 'Cúi nhẹ đầu để nhìn xuống, giữ mắt mở. Đừng chỉ đảo mắt.'
    elif length>.55 or sum(abs(x[1]-nose)>.05 for t,x in good)>.35*len(good):
        return 'Giữ đầu thẳng, mở mắt tự nhiên và nhìn vào webcam.'
    return ''

