import os,unittest,tempfile,time
os.environ["QT_QPA_PLATFORM"]="offscreen"
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from PyQt5.QtWidgets import QApplication,QWidget
from PyQt5.QtGui import QPixmap,QColor
import oc,room,body,wardrobe,interaction
class Test34(unittest.TestCase):
    def test_parts(self):
        app=QApplication.instance() or QApplication([])
        p=QWidget();p.motion=oc.Motion(p);p.config={"layers":{"forest":[1,0,0,0,0]}}
        p.touch=SimpleNamespace(skin="forest")
        self.assertEqual(len(set(body.PARTS)),25)
        self.assertTrue(set(body.PARTS)<=set(interaction.ZONES))
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d,patch.object(body,"ROOT",Path(d)):
            for pack in ("coats","arms","pins"):
                import shutil
                shutil.copy2(Path.cwd()/(pack+"34.png"),d)
            dlg=wardrobe.Closet(p)
            dlg.part.setCurrentText("左手")
            im=QPixmap(80,80);im.fill(QColor(245,20,10,250))
            sample=str(Path(d)/"glove.png");im.save(sample)
            for i in range(3):
                dlg.level.setCurrentIndex(i);dlg.install(sample)
            self.assertEqual(len(dlg.textures["左手"]),3)
            dlg.nums["width"].setValue(170)
            self.assertEqual(dlg.item()["width"],170)
            dlg.tabs.setCurrentIndex(1)
            dlg.show_art()
            dlg.remove()
            self.assertEqual(set(dlg.textures["左手"]),{"部件","衣物"})
            dlg.reject()
            self.assertNotIn("part_textures",p.config)
            for name in ("classic","yu","forest"):
                a=body.skeleton(name,"待机",0,0,True)
                b=body.skeleton(name,"挥手",.3,0,True)
                self.assertNotEqual(a["左手"],b["左手"])
                self.assertEqual(set(a),set(body.PARTS))
                for pose in ("待机","走路","攀爬","窗沿","睡觉"):
                    pix=wardrobe.dress(im,name,pose,.3,2,1,p.config,p.motion,[5,2,3,1,2],dlg.textures)
                    self.assertFalse(pix.isNull())
                    self.assertEqual(p.motion.body_map.size(),pix.size())
            body.texture.cache_clear()
    def test_room(self):
        app=QApplication.instance() or QApplication([])
        p=QWidget();p.motion=oc.Motion(p);p.config={};p.touch=SimpleNamespace(skin="forest")
        r=room.Room(p)
        self.assertEqual(r.house.inhabitants(),["forest"])
        r.all.setChecked(True)
        self.assertEqual(len(r.house.inhabitants()),3)
        r.auto.setChecked(False);r.show()
        for idx in range(1,5):
            r.season.setCurrentIndex(idx)
            self.assertFalse(r.house.art.isNull())
            self.assertEqual(r.house.season,idx-1)
        self.assertEqual([room.season_index(0,m) for m in (3,6,9,12)],[0,1,2,3])
        for k in room.NAMES:
            for z in room.ZONES:
                prev=r.night.isChecked()
                r.house.go(k,z)
                for a in r.house.folk.values():a["x"],a["y"],_=room.ZONES[a["act"]]
                r.house.live()
                self.assertEqual(len({b["act"] for b in r.house.folk.values()}),3)
                if z=="床头灯":self.assertNotEqual(r.night.isChecked(),prev)
                self.assertFalse(r.house.grab().isNull())
        r.close()

