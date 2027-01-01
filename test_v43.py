import os,sys,shutil,tempfile,unittest
os.environ['QT_QPA_PLATFORM']='offscreen'
from pathlib import Path
from unittest.mock import patch
from PyQt5.QtCore import Qt,QPoint,QTimer,QEventLoop,QProcess
from PyQt5.QtGui import QContextMenuEvent
from PyQt5.QtWidgets import QApplication,QWidget,QLineEdit,QTabWidget,QMessageBox
from PyQt5.QtTest import QTest
import oc,studio,brain,dictation40

class Fixes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
    def test_masks(self):
        app=self.app;old=Path.cwd();real=brain.Brain
        with tempfile.TemporaryDirectory(dir=old) as d,patch.object(real,"train",lambda s:None):
            os.chdir(d)
            try:
                for f in ("兴趣.json","语料.txt","forest.png","xiaoya.png","sleep.png"):
                    shutil.copy2(old/f,d)
                with patch.object(oc,"Brain",lambda:real(Path(d))):p=oc.DesktopPet()
                p.show();app.processEvents()
                results=[]
                def check():
                    win=app.activeModalWidget()
                    try:
                        for _ in range(8):p.motion.animate()
                        win.findChild(QTabWidget).setCurrentIndex(1)
                        app.processEvents()
                        shot=win.view.grab()
                        before=win.view.mask.copy()
                        QTest.mousePress(win.view,Qt.LeftButton,pos=QPoint(10,35))
                        QTest.mouseMove(win.view,QPoint(75,94))
                        QTest.mouseRelease(win.view,Qt.LeftButton,pos=QPoint(75,94))
                        color=win.view.mask.pixelColor(15,30).name()
                        with patch.object(QMessageBox,"information"):win.savemask(True)
                        win.undo()
                        results.append((not shot.isNull(),color,win.view.mask==before,Path("mask_"+p.touch.skin+".png").is_file()))
                    finally:win.close()
                for k in ("forest","classic","yu"):
                    p.select_skin(k);p.motion.animate()
                    for target in ("互动规则","蒙版编辑器"):
                        QTimer.singleShot(80,check)
                        with patch("ring.pick",side_effect=lambda a,b,c,g:next(x for x in g["互动"] if hasattr(x,"text") and target in x.text())):
                            p.contextMenuEvent(QContextMenuEvent(QContextMenuEvent.Mouse,QPoint(90,40)))
                self.assertEqual(results,[(True,studio.COLORS[0],True,True)]*6)
                p.close()
            finally:os.chdir(old)
    def test_dictation(self):
        p=QWidget();p.input_edit=QLineEdit(p);p.busy=False
        p.config={"auto_asr":False,"asr_terms":"小雅=小芽"}
        m=dictation40.Dictation(p)
        m.active=True;m.old="";m.started=True;m.data="READY\r\r\nTEXT\r\r\n小雅你好\r\r\n".encode()
        m.finish(0,0)
        self.assertEqual(p.input_edit.text(),"小芽你好")
        self.assertFalse(m.send.isActive())
        p.config["auto_asr"]=True
        p.input_edit.clear();m.active=True;m.finish(0,0)
        self.assertTrue(m.send.isActive())
        p.input_edit.textEdited.emit("改字")
        self.assertFalse(m.send.isActive())
        m.close()
    @unittest.skipUnless((Path(__file__).parent/"sense43/验收/1.wav").exists(),"需要本地测试录音")
    def test_offline(self):
        import listen43 as engine,numpy as np
        self.assertEqual(len(engine.speech([np.zeros(16000,dtype=np.float32)])),0)
        p=QWidget();p.input_edit=QLineEdit(p);p.busy=False;p.config={"auto_asr":False}
        m=dictation40.Dictation(p);m.active=True;m.old="";m.started=False;m.data=b""
        proc=m.proc;loop=QEventLoop();proc.finished.connect(loop.quit)
        proc.start(str(Path(sys.executable).with_name("pythonw.exe")),["-B",str(engine.ROOT/"listen43.py"),str(engine.DATA/"验收"/"1.wav")])
        QTimer.singleShot(22000,loop.quit);loop.exec_()
        self.assertEqual(proc.state(),QProcess.NotRunning)
        self.assertIn("提醒我拿快递",p.input_edit.text())
        m.close()
