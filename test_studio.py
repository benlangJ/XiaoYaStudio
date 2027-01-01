import os, tempfile, unittest, time, shutil
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PyQt5.QtCore import Qt,QPoint
from PyQt5.QtTest import QTest
import oc
from interaction import defaults,choose,validate,ROOT

class StudioTest(unittest.TestCase):
    def test_selection(self):
        rows=validate(defaults())
        def get(ev,sec=0,score=10,mood=60,h=13):
            return choose(rows,"头顶",ev,sec,score,mood,h)["act"]
        self.assertEqual(get("轻点",h=7),"挥手")
        self.assertEqual(get("长按",h=22),"睡觉")
        self.assertEqual(get("抚摸",7),"睡觉")
        self.assertEqual(get("轻点",mood=10),"歪头")
        self.assertEqual(len({get("轻点",score=i) for i in (1,31,76)}),3)
        with self.assertRaises(ValueError):validate([dict(rows[0],gain=999)])

    def test_editor(self):
        app=oc.QApplication.instance() or oc.QApplication([])
        old=os.getcwd()
        with tempfile.TemporaryDirectory(dir=ROOT) as d,patch.object(oc.Brain,"train",lambda s:None):
            os.chdir(d)
            try:
                for f in ("兴趣.json","语料.txt","xiaoya.png","sleep.png","forest.png"):
                    shutil.copy2(ROOT/f,d)
                with patch.object(oc,"Brain",lambda:__import__("brain").Brain(Path(d))):
                    p=oc.DesktopPet()
                p.show()
                app.processEvents()
                p.motion.animate()
                self.assertEqual(p.touch.hit(QPoint(100,16)),"头顶")
                self.assertIsNone(p.touch.hit(QPoint(1,1)))
                win=oc.Studio(p)
                win.show()
                app.processEvents()
                win.msg.setPlainText("测试")
                win.fields["seconds"].setValue(0)
                win.fields["event"].setCurrentText("轻点")
                win.save()
                self.assertEqual(p.touch.rows[0]["msg"],"测试")
                win.simulate()
                if os.getenv("PREVIEW"):
                    win.grab().save(str(ROOT/"工坊预览.png"))
                    p.grab().save(str(ROOT/"外观预览.png"))
                win.close()
                QTest.mouseClick(p,Qt.LeftButton,Qt.NoModifier,QPoint(100,16))
                self.assertEqual(len(p.mind.s.rows(p.touch.skin,"互动")),1)
                QTest.mouseClick(p,Qt.LeftButton,Qt.NoModifier,QPoint(100,16))
                self.assertEqual(len(p.mind.s.rows(p.touch.skin,"互动")),1)
                p.move(10,5)
                p.touch.land(True)
                for _ in range(180):
                    if p.touch.falling:p.touch.drop()
                self.assertEqual(p.y(),p.touch.floor)
                self.assertFalse(p.touch.falling)
                p.bubble.close()
                p.close()
            finally:
                os.chdir(old)

