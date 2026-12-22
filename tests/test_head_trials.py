import tempfile
import unittest
from pathlib import Path
from training.head_trials import TASKS, PLAN, check, save, score, summary
from app.config import load_settings


class TestHeadTrials(unittest.TestCase):
    def test_control(self):
        ref=[(0,.4,0,0)]*40
        self.assertTrue(check(0,4,ref,[(i/20,None) for i in range(92)]))
        self.assertTrue(check(0,4,ref,[(i/20,(-.2,.4,0,0)) for i in range(92)]))
        self.assertTrue(check(2,4,ref,[(i/20,ref[0]) for i in range(92)]))
        self.assertTrue(check(5,4,ref,[(i/20,(.2,.4,0,0)) for i in range(92)]))

    def test_both_outcomes_with_correct_action(self):
        rows=[]
        for i,kind in enumerate(PLAN):
            title,duration,pos=TASKS[kind]
            ref=[(0,.4,0,0)]*40
            x=[.2,-.2,0,.2,-.2,0][kind]
            trace=[(j/20,(x,.5 if kind==2 else .4,0,0)) for j in range(int(20*duration)+12)]
            self.assertEqual(check(kind,duration,ref,trace),'')
            samples=[(t,True,False,(pos if i>=2 else not pos) and t==1) for t,_ in trace]
            rows.append(score(i,samples,duration,ref,trace))
        stats=summary(rows)
        self.assertEqual([stats[k] for k in ('TP','FN','FP','TN')],[29,1,1,29])
        with tempfile.TemporaryDirectory() as d:
            save(Path(d),rows,load_settings(),1)
            self.assertIn('96,67%',(Path(d)/'BaoCao.html').read_text(encoding='utf8'))
