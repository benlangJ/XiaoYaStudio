import os,time,unittest
os.environ["QT_QPA_PLATFORM"]="offscreen"
from PyQt5.QtWidgets import QApplication,QWidget
from PyQt5.QtCore import QRect
from unittest.mock import patch
from types import SimpleNamespace
import neural,wardrobe,room,multitask,ledge,oc

class Features(unittest.TestCase):
    def test_render(self):
        app=QApplication.instance() or QApplication([])
        p=QWidget()
        p.config={"layers":{}}
        p.touch=SimpleNamespace(skin='classic',falling=False,active=False)
        p.motion=oc.Motion(p)
        for skin in wardrobe.NAMES:
            for i in range(1,11):
                for action in ("待机","攀爬","走路","窗沿","挥手","睡觉"):
                    pix=wardrobe.render(p.motion,skin,action,.45,p.config,[i,i%6,i%5,i%4,i%4])
                    self.assertFalse(pix.isNull())
        r=room.Room(p)
        r.show()
        r.house.go("classic","床铺")
        r.house.live()
        self.assertTrue(r.house.folk["classic"]["moving"])
        r.close()
        self.assertFalse(r.house.clock.isActive())
        p.config.update(explore=True,autonomy=True,animated=True)
        p.last_user_activity=0
        p.is_sleeping=p.busy=p.is_speaking=False
        p.companion=SimpleNamespace(target=None)
        p.input_edit=SimpleNamespace(text=lambda:"")
        p._update_bubble_position=lambda:None
        p.resize(220,360)
        p.ledge=ledge.Ledge(p)
        p.ledge.next=0
        with patch.object(p.ledge,"rect",return_value=QRect(230,105,280,320)),patch.object(p.ledge,"visible",return_value=[100]):
            self.assertTrue(p.ledge.tick(time.monotonic()))
            self.assertTrue(p.ledge.approaching)
            self.assertEqual(p.ledge.state,"攀爬")
            p.ledge.tick(p.ledge.started+8)
            self.assertEqual(p.ledge.state,"窗沿")
            self.assertLess(p.ledge.scale,1)
            self.assertGreaterEqual(p.y(),0)
    def test_heads(self):
        self.assertEqual(multitask.choose("跳起来",("好奇","歪头"))[0][1],"跳跃")
        self.assertEqual(multitask.choose("跳起来",("开心","挥手"))[0][1],"挥手")
        self.assertIsNone(multitask.predict("?!"))
    def test_pronunciation(self):
        self.assertEqual(neural.pronounce("AI模型","AI=人工智能"),"人工智能模型")
        self.assertEqual(len(neural.bilingual()),103)

