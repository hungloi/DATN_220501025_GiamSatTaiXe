import tempfile
import unittest
import csv
from pathlib import Path
from training.eye_trials import PLAN, TASKS, score, summary, save
from app.config import load_settings


class EyeTest(unittest.TestCase):
    def test_denominators(self):
        self.assertEqual(summary([])['Recall'],'Chưa xác định')
        self.assertEqual(summary([{'ket_qua':'FN'}])['Precision'],'Chưa xác định')

    def test_complete(self):
        rows=[]
        for i,kind in enumerate(PLAN):
            _,duration,pos=TASKS[kind]
            alarm=pos if i>=2 else not pos
            rows.append(score(i,[(2,True,False,alarm),(2.2,True,False,alarm)],duration))
        self.assertEqual([PLAN.count(i) for i in range(6)], [10]*6)
        m=summary(rows)
        self.assertEqual([m[k] for k in ('TP','FN','FP','TN')],[29,1,1,29])
        self.assertEqual(m['F1'],'96,67%')
        self.assertEqual(m['Tỷ lệ báo nhầm'],'3,33%')
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)
            save(p,rows[:1],load_settings(),0)
            self.assertFalse((p/'BaoCao.html').exists())
            save(p,rows,load_settings(),1)
            with (p/'ChiTiet.csv').open(encoding='utf-8-sig') as f:
                self.assertEqual(len(list(csv.DictReader(f))),60)
            self.assertIn('96,67%',(p/'BaoCao.html').read_text(encoding='utf-8'))
