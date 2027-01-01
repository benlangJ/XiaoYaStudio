import os,unittest,tempfile
os.environ["QT_QPA_PLATFORM"]="offscreen"
from types import SimpleNamespace
from unittest.mock import patch
from PyQt5.QtWidgets import QApplication,QWidget,QLineEdit
from PyQt5.QtGui import QPainter,QPixmap
from PyQt5.QtCore import Qt,QEventLoop,QTimer
import custom_actions as ca,frames40 as f,dictation40,kinetic
from pathlib import Path

def example(k,path):
    pic=QPixmap(880,520);pic.fill(Qt.transparent)
    painter=QPainter(pic)
    for j,i in enumerate((0,1,2,3,4,3,2,1)):
        painter.drawPixmap(j%4*220,j//4*260,f.paint(k,i,hit=False)[0])
    painter.end()
    assert pic.save(str(path))

class Whole(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def test_frames(self):
        for k in f.ROWS:
            for i in range(32):
                pix,mask=f.paint(k,i)
                self.assertEqual(pix.size(),mask.size())
                self.assertFalse(pix.isNull())
            driver=f.Player()
            angles=[]
            for n in range(80):
                driver.frame(k,"拖拽",n/30,0,1,min(n*22,132),{})
                angles.append(driver.angle)
            self.assertGreater(max(angles),2);self.assertLess(min(angles),-1)
            self.assertLess(abs(angles[-1]),.1)
            for act in ("走路","背面","攀爬","窗沿","落地","卧床"):
                for d in (-1,1):
                    for j in range(9):
                        driver.frame(k,act,driver.last+.05,j,d,0,{})
                    self.assertEqual(f.pose(k,act,1,1,d,kinetic.target(act,d),0)[1],1 if act=="落地" else d)
    def test_custom(self):
        p=QWidget();p.config={};p.partners=[];p.touch=SimpleNamespace(skin="forest")
        with tempfile.TemporaryDirectory() as tmp,patch.object(ca,"ROOT",Path(tmp)),patch("oc.save_json"):
            path=Path(tmp)/"转身.png";example("forest",path)
            with self.assertRaises(ValueError):ca.decode("forest40.png")
            ui=ca.Actions(p);ui.file=ca.install(path);ui.name.setText("转身")
            ui.keys.setText("论文，Music");ui.titles.setChecked(True);ui.save()
            r=ca.match(ca.rows(p),"music player")
            self.assertEqual(r["name"],"转身")
            self.assertEqual(len(ca.frames(r["file"])),8)
            m=SimpleNamespace(p=p,play=lambda *args:None);p.companion=SimpleNamespace(target=None)
            self.assertTrue(ca.idle(m));self.assertFalse(ca.idle(m))
            with patch.object(ca.QMessageBox,"question",return_value=ca.QMessageBox.Yes):ui.remove()
            self.assertEqual(ca.rows(p),[]);ui.timer.stop();ca.frames.cache_clear()
    def test_speech(self):
        p=QWidget();p.input_edit=QLineEdit(p);p.busy=False
        result=[];p.handle_user_input=lambda:result.append(p.input_edit.text())
        mic=dictation40.Dictation(p)
        mic.active=True;mic.old="";mic.started=True;mic.data="READY\n0.6\n你好\n".encode()
        mic.finish(0,0);mic.submit()
        self.assertEqual(result,["你好"])
        mic.active=True;mic.finish(0,0);self.assertFalse(mic.send.isActive() and mic.pending)
        mic.close()
