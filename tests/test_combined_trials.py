import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from training import combined_trials as c
from app.config import load_settings


class CombinedTest(unittest.TestCase):
    def test_turn_only_trace_and_plan(self):
        from training import turn_trials as turn
        self.assertEqual(len(turn.PLAN),30)
        self.assertEqual(turn.PLAN.count(3),15)
        reference=[(0,0,1,.02)]*30
        for k in (3,4,5):
            trace=[]
            for i in range(198):
                x=0
                if k==3:
                    x=.2 if i<60 or i>=120 else -.2
                elif k==4 and i<60:
                    x=.2
                trace.append((i/30,(x,0,20,.15,0)))
            self.assertFalse(turn.check(k,6,reference,trace))
            self.assertTrue(turn.check(k,6,reference,[(0,None)]))

    def test_full_run(self):
        rows = []
        for i,k in enumerate(c.PLAN):
            _,duration,pos = c.TASKS[k]
            trace = []
            for j in range(duration*20+12):
                t = j/20
                x = (.2 if t<2 or t>=4 else -.2) if k==3 else .2 if k==4 and t<2 else 0
                gap = .2 if k==0 or k==2 and t<1 else 0
                trace.append((t,(x,gap)))
            self.assertFalse(c.check(k,duration,[(0,0)]*20,trace))
            self.assertTrue(c.check(k,duration,[],trace))
            rows.append(c.score(i,[(2,True,False,pos)],duration,[],trace))
        for a in c.totals(rows):
            self.assertEqual((a['TP'],a['TN'],a['Lượt']),(15,15,30))
        rows[0]=c.score(0,[],4,[],[])
        rows[2]=c.score(2,[(2,True,False,True)]*2,4,[],[])
        a=next(c.totals(rows))
        self.assertEqual((a['FN'],a['FP'],a['Báo dư']),(1,1,1))
        with TemporaryDirectory(dir='build') as tmp:
            c.save(Path(tmp),rows,load_settings(),1)
            with ZipFile(Path(tmp)/'BaoCao.xlsx') as z:
                self.assertIsNone(z.testzip())

    def test_reject_missing_action(self):
        for k in (0,2,3,4):
            d=c.TASKS[k][1]
            self.assertTrue(c.check(k,d,[(0,0)]*20,[(i/20,(0,0)) for i in range(d*20+12)]))
