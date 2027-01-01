import os,time,tempfile,unittest
os.environ['QT_QPA_PLATFORM']='offscreen'
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path
from PyQt5.QtCore import QRect,QPoint
from PyQt5.QtWidgets import QApplication,QWidget
import oc,wardrobe,body,tailor,doll,ledge,stride
class NewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
    def actor(self):
        p=QWidget();p.motion=oc.Motion(p);p.touch=SimpleNamespace(skin="classic")
        p.config={};p.resize(220,350);p.companion=SimpleNamespace(target=None)
        p._update_bubble_position=lambda:None
        return p
    def test_snap(self):
        p=self.actor();l=ledge.Ledge(p)
        with patch.object(l,"visible",return_value=[1]),patch.object(l,"rect",return_value=QRect(220,211,310,305)),patch.object(l,"bars",return_value=[]):
            self.assertTrue(l.snap(QPoint(320,218)))
            self.assertEqual(l.state,"窗沿")
            l.tick(l.started+2);self.assertEqual(p.y(),45)
            l.stop();self.assertTrue(l.snap(QPoint(529,363)))
            self.assertEqual(l.state,"攀爬")
            l.tick(l.started+4);self.assertEqual(l.state,"窗沿")
            l.stop();self.assertTrue(l.snap(QPoint(2,316)))
            self.assertEqual(l.state,"攀爬")
    def test_import(self):
        p=self.actor()
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp,patch.object(body,"ROOT",Path(tmp)):
            path=str(Path(tmp)/"test.png")
            self.assertTrue(stride.garment(0,2,"").save(path))
            c=wardrobe.Closet(p)
            c.add37(0,path)
            p.config["衣料库"]=c.library
            name=c.textures["裁片"]["上衣"]
            c.accept()
            for skin in ("classic","forest","yu"):
                p.touch.skin=skin
                dlg=wardrobe.Closet(p)
                dlg.items36[0].setCurrentIndex(3)
                self.assertEqual(dlg.textures["裁片"]["上衣"],name)
                for act in ("走路","挥手","攀爬","拖拽"):
                    dlg.demo.setCurrentText(act);dlg.show_art()
                    self.assertFalse(dlg.art.pixmap().isNull())
                dlg.reject()
            body.texture.cache_clear()
    def test_stride(self):
        for skin in ("classic","forest","yu"):
            def frame(t,d):return doll.render(skin,"走路",0,t,d,[12,0,0,0,0],{})[0].toImage()
            self.assertNotEqual(frame(0,1),frame(1.5,1))
            self.assertNotEqual(frame(0,1),frame(0,-1))
            self.assertEqual(tailor.settings(skin,{"成衣":[1,2,4,2]})[0],(1,2,4,2,0))
