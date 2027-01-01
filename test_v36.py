import os,unittest
os.environ["QT_QPA_PLATFORM"]="offscreen"
from PyQt5.QtWidgets import QApplication,QWidget
from types import SimpleNamespace
import oc,wardrobe,doll,tailor
class Test36(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
    def test_mixing(self):
        p=QWidget();p.motion=oc.Motion(p);p.touch=SimpleNamespace(skin="classic");p.config={}
        dlg=wardrobe.Closet(p)
        dlg.set36(1)
        dlg.items36[2].setCurrentIndex(4)
        self.assertEqual(dlg.textures["成衣"],[1,1,4,1,1])
        self.assertEqual(dlg.selection()[0],12)
        dlg.base_only.setChecked(True);dlg.show_art()
        self.assertFalse(dlg.template().isNull())
        p.config={"layers":{"classic":dlg.selection()},"part_textures":{"classic":dlg.textures}}
        dlg.accept()
        dlg=wardrobe.Closet(p)
        self.assertEqual([w.currentIndex() for w in dlg.items36],[1,1,4,1,1])
        dlg.set36(0)
        self.assertEqual(p.config["part_textures"]["classic"]["成衣"],[1,1,4,1,1])
        dlg.reject()
    def test_pieces(self):
        for skin in ("classic","forest","yu"):
            for row in range(5):
                for col in range(1,len(tailor.LISTS[row])):
                    pieces=tailor.tailor(skin,row,col)
                    self.assertEqual(len(pieces),[1,4,6 if col>=3 else 1,2,2][row])
                    for group,pix,rect in pieces:
                        self.assertFalse(pix.isNull())
                        self.assertTrue(0<=rect.left()<rect.right()<=220)
            for act in ("挥手","走路","攀爬","待机"):
                def render(items,base=False):
                    pix,hit=doll.render(skin,act,.4,.8,-1,[12,0,0,0,0],{"成衣":items},base_only=base)
                    self.assertEqual(pix.size(),hit.size())
                    return pix.toImage()
                self.assertEqual(render([2,1,1,2,2],True),render([1,2,4,1,1],True))
                self.assertNotEqual(render([2,1,1,2,2]),render([1,2,4,1,1]))
