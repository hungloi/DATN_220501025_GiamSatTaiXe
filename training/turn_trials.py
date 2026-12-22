"""Repeat only the head-turn subset of the combined assessment."""
from training import combined_trials as original
from training.combined_trials import TASKS, NAMES

INDICES = [i for i,k in enumerate(original.PLAN) if k>=3]
PLAN = [original.PLAN[i] for i in INDICES]


def reading(face):
    v=original.reading(face)
    if v is None:
        return None
    from app.monitoring.head_pose import RelativePose
    m=RelativePose.measure(face)
    return (*v,round(m[2],2) if m else None,round(m[0],4) if m else None)


def check(k,duration,reference,trace):
    return original.check(k,duration,[r[:2] for r in reference],
                          [(t,v[:2] if v else None) for t,v in trace])


def score(index,samples,elapsed,reference,trace):
    r=original.score(INDICES[index],samples,elapsed,reference,trace)
    r['luot']=index+1
    r['angles']=[[round(t,3),*(v[2:] if v else [None,None,None])] for t,v in trace]
    return r


def save(folder,rows,cfg,repeats):
    current = next(item for item in original.totals(rows) if item['Hành vi']==NAMES['RepeatedHeadTurns'])
    original.save(folder,rows,cfg,repeats,turn_summary=current)
