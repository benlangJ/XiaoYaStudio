import os,tempfile,unittest
os.environ["QT_QPA_PLATFORM"]="offscreen"
from pathlib import Path
from unittest.mock import patch
from PyQt5.QtCore import Qt,QPoint,QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication,QMenu
import oc,ring,interaction,voice_lines

class NewBehavior(unittest.TestCase):
    def test_v31(self):
        app=QApplication.instance() or QApplication([])
        old=Path.cwd()
        with tempfile.TemporaryDirectory(dir=old) as d,patch.object(oc.Brain,"train",lambda s:None):
            os.chdir(d)
            try:
                for name in ("兴趣.json","语料.txt","forest.png","xiaoya.png","sleep.png"):__import__("shutil").copy2(old/name,d)
                with patch.object(oc,"Brain",lambda:__import__("brain").Brain(Path(d))):
                    p=oc.DesktopPet()
                p.show()
                app.processEvents()
                t=p.touch
                p.motion.animate()
                with patch.object(t,"perform") as react:
                    for i in range(6):QTest.mouseClick(p,Qt.LeftButton,Qt.NoModifier,QPoint(100,16))
                    self.assertEqual(react.call_count,1)
                    t.last_tap-=.5
                    QTest.mouseClick(p,Qt.LeftButton,Qt.NoModifier,QPoint(100,16))
                    self.assertEqual(react.call_count,2)
                win=oc.Studio(p)
                with patch("studio.QInputDialog.getText",return_value=("发饰",True)):
                    win.add_zone()
                self.assertEqual(win.zone.currentText(),"发饰")
                self.assertEqual(sum(r["zone"]=="发饰" for r in t.rows),9)
                interaction.load_zones()
                self.assertEqual(interaction.ZONES[-1],"发饰")
                t.mask.setPixelColor(100,16,oc.QColor(interaction.COLORS[-1]))
                self.assertEqual(t.hit(QPoint(100,16)),"发饰")
                for vx,vy in ((30,-24),(-30,-24)):
                    t.bounds(p.pos())
                    p.move(t.right if vx>0 else t.left,t.top)
                    t.land(True,vx,vy)
                    t.drop()
                    self.assertLess(t.vx*vx,0)
                    self.assertGreater(t.v,0)
                    for i in range(200):t.drop()
                    self.assertFalse(t.falling)
                    self.assertEqual(p.y(),t.floor)
                p.config.setdefault("tts",{})["bindings"]={"挥手|2|0":"vits:41"}
                p.tts_enabled=True
                with patch.object(p.tts_worker,"speak") as speak:
                    p._speak_ai_reply("测试",-10,"挥手",80,10)
                    p.voice_bar.click()
                    self.assertEqual(speak.call_count,2)
                    self.assertEqual(speak.call_args.args[2]["voice"],"vits:41")
                menu=QMenu(p)
                a=menu.addAction("测试")
                def select():
                    popup=QApplication.activePopupWidget()
                    if isinstance(popup,ring.Ring):
                        QTest.mouseClick(popup,Qt.LeftButton,Qt.NoModifier,QPoint(166,55))
                        QTimer.singleShot(50,enter)
                def enter():
                    popup=QApplication.activePopupWidget()
                    if isinstance(popup,QMenu):
                        popup.setActiveAction(a)
                        QTest.keyClick(popup,Qt.Key_Return)
                QTimer.singleShot(50,select)
                guard=__import__("PyQt5.QtCore",fromlist=["QTimer"]).QTimer()
                guard.timeout.connect(lambda:QApplication.activePopupWidget() and QApplication.activePopupWidget().close())
                guard.start(2000)
                self.assertEqual(ring.pick(p,menu,p.pos(),{"互动":[a],"声音":[]}),a)
                guard.stop()
                win.close()
                p.bubble.close()
                p.close()
            finally:
                os.chdir(old)
                interaction.load_zones()
    def test_voice(self):
        for act in oc.ACTIONS:
            self.assertEqual(len({voice_lines.reply(act,n,60)[0] for n in (0,30,75)}),3)
