import os,tempfile,unittest,shutil
os.environ["QT_QPA_PLATFORM"]="offscreen"
from pathlib import Path
from unittest.mock import patch
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
import oc,body,brain,adorn,voice_lines,pastime,seated41,together,talk41

class Life(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def test_seated(self):
        for k in seated41.ORDER:
            for side in (False,True):
                seen=set()
                for n in range(8):
                    pic,mask=seated41.seat(k,side,0,{},frame=n)
                    im=pic.toImage()
                    self.assertEqual(im.size(),mask.size())
                    self.assertEqual(im.pixelColor(0,0).alpha(),0)
                    b=im.bits();b.setsize(im.byteCount());seen.add(hash(bytes(b)))
                self.assertEqual(len(seen),8)
            for act in pastime.SPECIAL:
                for t in (.1,.4,.7,3.8):
                    pic,mask=pastime.render(k,act,t,{},-1)
                    self.assertFalse(pic.isNull())
                    self.assertEqual(mask.size(),pic.size())
            for act in oc.ACTIONS:self.assertTrue(voice_lines.reply(act,46,52)[0])
    def test_company(self):
        old=Path.cwd()
        with tempfile.TemporaryDirectory(dir=old) as d,patch.object(brain.Brain,"train",lambda s:None):
            os.chdir(d)
            try:
                for name in ("兴趣.json","语料.txt","forest.png","xiaoya.png","sleep.png"):shutil.copy2(old/name,d)
                real=brain.Brain
                with patch.object(oc,"Brain",lambda:real(Path(d))):p=oc.DesktopPet()
                p.config=dict(p.config,ensemble=True,chatter=False)
                p.show();p.sync_partners()
                self.assertTrue(all(b.toolTip() for b in p.quick.values()))
                self.assertEqual(len(p.partners),2)
                for who,size in zip([p]+p.partners,[75,120,100]):
                    together.resize(who,size)
                    self.assertEqual(who.image_label.width(),round(220*who.zoom))
                dlg=adorn.Decor(p)
                for n in range(1,13):dlg.equip(n)
                dlg.demo.setCurrentText("正坐");dlg.preview();dlg.close()
                self.assertEqual(len({talk41.proactive(p) for _ in range(40)}),40)
                p.duet.start(True)
                self.assertEqual(len(p.duet.pair),3)
                for who,goal in zip(p.duet.pair,p.duet.goals):who.move(goal)
                p.duet.tick()
                for j,who in enumerate(p.duet.pair):
                    who.motion.animate()
                    self.assertEqual(who.motion.state,p.duet.scene[j])
                p.duet.stop()
                for who in p.partners: self.assertFalse(who.paired)
                p.partners[0].is_sleeping=True
                p.duet.start(True)
                self.assertEqual(len(p.duet.pair),2)
                p.close()
            finally:os.chdir(old)
