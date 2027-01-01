import os,unittest
os.environ["QT_QPA_PLATFORM"]="offscreen"
from types import SimpleNamespace
from PyQt5.QtCore import Qt,QPoint
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication,QWidget
import oc,wardrobe,doll,body
class Test35(unittest.TestCase):
    def test_closet(self):
        app=QApplication.instance() or QApplication([])
        p=QWidget();p.motion=oc.Motion(p);p.touch=SimpleNamespace(skin="forest");p.config={}
        dlg=wardrobe.Closet(p)
        dlg.freeze.setChecked(True)
        for i in (0,1):
            dlg.tabs.setCurrentIndex(0)
            dlg.boxes[0].setCurrentIndex(i)
            dlg.show_art()
            QTest.mouseClick(dlg.art,Qt.LeftButton,pos=QPoint(193,180))
            self.assertEqual(dlg.tabs.currentIndex(),1)
        dlg.part.setCurrentText("左前臂")
        dlg.change_style(2)
        dlg.show_art()
        self.assertFalse(dlg.template().isNull())
        p.config={"layers":{"forest":dlg.selection()},"part_textures":{"forest":dlg.textures}}
        dlg.accept()
        saved=wardrobe.Closet(p)
        saved.part.setCurrentText("左前臂")
        self.assertEqual(saved.style_box.currentIndex(),2)
        saved.base_only.setChecked(True)
        saved.show_art()
        self.assertEqual(saved.selection()[0],12)  # 旧套装迁移到自由搭配
        saved.reset()
        self.assertEqual(p.config["part_textures"]["forest"]["左前臂"]["款式"],2)
        saved.reject()
    def test_all_outfits(self):
        app=QApplication.instance() or QApplication([])
        for skin in ("forest","classic","yu"):
            for i in range(1,12):
                pix,hit=doll.render(skin,"攀爬",.35,.7,1,[i,0,0,0,0],{})
                self.assertEqual(hit.size(),pix.size())
                self.assertIn("脸",hit.boxes)
                if i==11:
                    self.assertEqual(hit.copy().size(),pix.size())
                    self.assertEqual(set(body.PARTS)-set(hit.boxes),{"尾巴"} if skin=="yu" else set())

