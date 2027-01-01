import os, unittest, tempfile, time
from pathlib import Path
from unittest.mock import patch
os.environ["QT_QPA_PLATFORM"]="offscreen"
import oc
from motion import ACTIONS,reaction
from PyQt5.QtCore import QPoint

class MotionTests(unittest.TestCase):
    def test_reaction(self):
        self.assertEqual(reaction("我今天不开心",90,0),("心疼","歪头"))
        self.assertEqual(len({reaction("你真可爱",score,0) for score in [0,30,75]}),3)
        self.assertEqual(reaction("我成功了",0,0)[1],"欢呼")

    def test_live(self):
        app=oc.QApplication.instance() or oc.QApplication([])
        old=Path.cwd()
        with tempfile.TemporaryDirectory() as d,patch.object(oc.Brain,"train",lambda self:None):
            os.chdir(d)
            try:
                p=oc.DesktopPet()
                p.show()
                app.processEvents()
                m=p.motion
                for action in ACTIONS:
                    m.preview(action)
                    m.animate()
                    self.assertEqual(m.state,action)
                for score,action in [(0,"挥手"),(30,"眨单眼"),(75,"撒娇")]:
                    with patch.object(p.mind,"tone",return_value=score):m.touch()
                    self.assertEqual(m.pose,action)
                p.input_edit.setText("我成功了")
                p.handle_user_input()
                self.assertEqual(m.pose,"欢呼")
                p.bubble._step_typewriter()
                m.animate()
                self.assertEqual(m.state,"说话")
                p.bubble.is_typing=False
                m.animate()
                self.assertEqual(m.state,"欢呼")
                p.stop_mouth_anim()
                p.companion.target=p.pos()+QPoint(-80,0)
                p.last_user_activity=0
                with patch.object(p,"underMouse",return_value=False):
                    p.companion.tick()
                m.animate()
                self.assertEqual((m.state,m.direction),("走路",-1))
                p.is_dragging=True
                m.animate()
                self.assertEqual(m.state,"拖拽")
                p.is_dragging=False
                p.is_sleeping=True
                m.animate()
                self.assertEqual(m.state,"睡觉")
                p.last_user_activity=time.time()
                p.companion.tick()
                self.assertFalse(p.is_sleeping)
                self.assertTrue(all(not pix.isNull() for pix in m.sprite.steps+list(m.sprite.poses.values())))
                f=m.sprite.frame
                self.assertNotEqual(f(1).toImage(),f(1,blink=1).toImage())
                self.assertNotEqual(f(1).toImage(),f(1,mouth=1).toImage())
                p.bubble.close()
                p.close()
            finally:
                os.chdir(old)

