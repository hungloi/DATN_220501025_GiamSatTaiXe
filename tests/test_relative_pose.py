import unittest
import numpy as np
from app.monitoring.attention_tracker import AttentionTracker
from app.monitoring.face_analysis import FaceObservation
from app.monitoring.event_processor import EventProcessor
from app.config import default_settings


def face(x=0, y=0, yaw=45, pitch=-10):
    points=np.zeros((468,2))
    points[234]=(-50,0)
    points[454]=(50,0)
    points[10]=(0,-50)
    points[152]=(0,50)
    points[4]=(x,y)
    return FaceObservation(.3,.1,yaw,pitch,points)


class HeadTest(unittest.TestCase):
    def setUp(self):
        self.tr=AttentionTracker(default_settings())
        for i in range(50):
            self.assertNotIn("HeadTurn",self.tr.update(face(),None,i/25))

    def test_geometry_and_flipped_pnp(self):
        for x,y in [(25,0),(-25,0),(0,17)]:
            for i in range(20):
                signals=self.tr.update(face(x,y,(-1)**i*70,150),None,2+i/25)
            self.assertIn("HeadTurn",signals)
            self.setUp()

    def test_pose_spike(self):
        self.assertNotIn("HeadTurn",self.tr.update(face(0,0,-75,-160),None,2))
        self.assertNotIn("HeadTurn",self.tr.update(face(34,0),None,2.04))

    def test_missing_reset(self):
        self.tr.update(None,None,5)
        self.assertNotIn('HeadTurn',self.tr.update(face(-30,0),None,5.1))
        self.assertIsNone(self.tr.pose.baseline)

    def test_gap_excluded(self):
        pr=EventProcessor({'HeadTurn':3},1.2)
        times=[]
        for i in range(36):
            for e in pr.update({} if i in (10,11) else {'HeadTurn':None},i/10):
                times.append(i)
        self.assertEqual(times,[32])

    def test_static_uses_absolute_pose(self):
        tr=AttentionTracker(default_settings(),continuous=False)
        self.assertIn('HeadTurn',tr.update(face(),None,0))


    def test_repeated_turns_require_stable_visits(self):
        for n in (6, 20):
            self.setUp()
            alerts=[]
            for i,x in enumerate([0]*10+[25]*n+[0]*12+[-25]*n+[0]*12+[25]*n):
                if "RepeatedHeadTurns" in self.tr.update(face(x,yaw=x*1.6),None,2+i/25):
                    alerts.append(i)
            self.assertEqual(len(alerts),int(n==20))

    def test_relative_motion_does_not_create_opposite_camera_directions(self):
        for i,x in enumerate([25]*20+[0]*12+[-25]*20+[0]*12+[25]*20):
            self.assertNotIn("RepeatedHeadTurns",self.tr.update(face(x,yaw=40),None,2+i/25))

    def test_alternating_moderate_yaw_with_brief_loss(self):
        for gap in (3,12):
            self.setUp()
            seq=[0]*8+[16]*20+[None]*gap+[-16]*20+[16]*20
            hits=0
            for i,x in enumerate(seq):
                obs=None if x is None else face(x,yaw=x*1.2)
                hits+=int("RepeatedHeadTurns" in self.tr.update(obs,None,2+i/25))
            self.assertEqual(hits,int(gap==3))

    def test_two_same_side_then_opposite_is_not_three_alternating(self):
        for i,x in enumerate([0]*8+[24]*20+[0]*10+[24]*20+[-24]*20):
            self.assertNotIn("RepeatedHeadTurns",self.tr.update(face(x,yaw=x*1.5),None,2+i/25))

    def test_profile_sign_flips_do_not_change_side(self):
        for sequence,expected in [([40,40,40],0),([40,-40,40],1)]:
            self.setUp()
            hits=0
            for i,x in enumerate([x for side in sequence for x in [side]*20]):
                obs=face(x,yaw=(-1)**i*70,pitch=145)
                hits+=int("RepeatedHeadTurns" in self.tr.update(obs,None,2+i/25))
            self.assertEqual(hits,expected)

