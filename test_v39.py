import os, unittest
os.environ["QT_QPA_PLATFORM"]="offscreen"
from PyQt5.QtWidgets import QApplication
import kinetic,stride,doll
class Movement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
    def test_motion_cycle(self):
        for skin in kinetic.BUILD:
            driver=kinetic.Transition()
            time=0
            for act,d in (("待机",1),("走路",1),("背面",1),("走路",-1),("桌边",1),("走路",1),("卧床",1),("走路",-1),("浇水",-1),("攀爬",1),("窗沿",1),("待机",1)):
                before=driver.value(time) if driver.dst else None
                first=driver.sample(act,d,time)
                if before:self.assertEqual(first,before)
                for n in range(11):
                    now=time+n*.1*driver.span
                    state=driver.sample(act,d,now)
                    pix,hit=stride.walk(skin,now*3,d,[12,0,0,0,0],{},1,act,now,state)
                    self.assertFalse(pix.isNull())
                    self.assertIn("左手",hit.boxes)
                    self.assertIn("右膝盖",hit.boxes)
                time+=driver.span+.01
                for a,b in zip(driver.value(time),driver.dst):self.assertAlmostEqual(a,b)
    def test_body_geometry(self):
        for key in ("spine","arm","shoulder","thigh","hand"):
            self.assertEqual(len({getattr(b,key) for b in kinetic.BUILD.values()}),3)
        for skin in kinetic.BUILD:
            for act in ("浇水","桌边"):
                pts=[]
                for t in (0,.75,1.25):
                    _,hit=stride.walk(skin,0,1,[12,0,0,0,0],{},1,act,t)
                    pts.append(hit.boxes["左手"][:2])
                self.assertEqual(len(set(pts)),3)
