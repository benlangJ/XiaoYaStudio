import os,time,unittest,tempfile,shutil,json
from datetime import datetime,timedelta
from pathlib import Path
from unittest.mock import patch
os.environ["QT_QPA_PLATFORM"]="offscreen"
from mind42.orchestrator import Mind
from mind42.personality import get_personality
from mind42.panel import Center
from mind42.learning import predict
import oc,brain

class Journey(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2027,1,1,18)
        self.m=Mind(":memory:",lambda:self.now.timestamp())
        self.k="forest"
    def tearDown(self):self.m.s.db.close()
    def say(self,t):return self.m.event(self.k,"消息",t).reply
    def test_14_days(self):
        k=self.k;s=self.m.s;person=get_personality(k)
        self.say("明天我要参加一个重要的面试，有点紧张。")
        self.assertEqual(s.rows(k,"情景")[0]["due"],"2027-01-02")
        self.now+=timedelta(days=1)
        self.assertIsNone(self.m.decide(k,60,True))
        self.assertEqual(self.m.decide(k,60)[0],"回访")
        self.say("面试结束了，感觉还不错。")
        self.assertEqual(s.rows(k,"情景")[0]["status"],"完成")
        self.assertIn("顺利",self.say("你还记得上次面试吗"))
        self.say("我喜欢猫咪")
        self.say("我喜欢猫咪")
        self.assertEqual(len(s.rows(k,"用户偏好")),1)
        for i in range(12):
            self.now+=timedelta(days=1)
            self.m.event(k,"活动","读书")
            a=self.m.decide(k,90)
            if a:self.assertNotEqual(a[0],"回访")
            if i==1:self.assertEqual(s.get(k,"feedback")["estimate"],.5)
            self.assertEqual(get_personality(k),person)
        self.assertLess(s.get(k,"feedback")["estimate"],.5)
        self.say("我不再喜欢猫咪了")
        self.assertNotIn("猫咪",self.say("我喜欢什么"))
    def test_update_delete(self):
        self.say("明天我要去实验室做核磁共振实验，希望这次能成功。")
        self.say("改到后天了")
        r=self.m.s.rows(self.k,"情景")
        self.assertEqual(len(r),1);self.assertEqual(r[0]["due"],"2027-01-03")
        self.m.s.forget(self.k,r[0]["id"])
        self.now+=timedelta(days=2)
        self.assertNotIn("实验",self.say("还记得我的核磁共振实验吗"))
        self.say("如果我明天面试怎么办")
        self.assertFalse(self.m.s.rows(self.k,"情景"))
    def test_emotion(self):
        k=self.k;b=self.m.pad(k)
        self.say("我成功了");p=self.m.pad(k)
        self.say("我成功了");q=self.m.pad(k)
        self.assertLess(q[0]-p[0],p[0]-b[0])
        self.now+=timedelta(minutes=15)
        self.assertTrue(b[0]<self.m.pad(k)[0]<p[0])
        self.now+=timedelta(days=2)
        self.assertAlmostEqual(self.m.pad(k)[0],b[0],places=4)
    def test_privacy(self):
        self.say("我叫小林")
        self.say("记住小树是我的猫")
        self.assertIn("我的猫",self.say("小树是什么"))
        self.say("纠正小树是我的狗")
        self.assertIn("我的狗",self.say("小树是什么"))
        self.k="yu"
        self.assertNotIn("小林",self.say("我叫什么"))
        self.assertNotIn("我的狗",self.say("小树是什么"))
        self.say("别打扰我");self.assertIsNone(self.m.decide(self.k,800))
        self.say("恢复主动聊天")
        self.assertFalse(self.m.quiet(self.k))
        self.now=self.now.replace(hour=23)
        self.assertTrue(self.m.quiet(self.k))
    def test_learning(self):
        self.say("松果星球的暗号是什么")
        self.say("应该回答：山间落雪")
        p=self.m.learn
        r=p.samples(self.k)[0]
        self.assertEqual(r["status"],"待审核")
        self.assertFalse(p.current(self.k))
        p.review(self.k,r["id"],r["answer"])
        p.evaluate(self.k,[("松果星球的暗号是什么呀","山间落雪")])
        self.assertEqual(predict(p.current(self.k),"松果星球的暗号是什么"),"山间落雪")
        p.rollback(self.k);self.assertFalse(p.current(self.k))
    def test_negative_and_timed_request(self):
        b=self.m.pad(self.k)
        self.say("我今天很不开心")
        self.assertLess(self.m.pad(self.k)[0],b[0])
        self.assertIn("十分钟",self.say("怎么办"))
        self.say("明天上午9点提醒我拿快递")
        self.assertFalse(self.m.reminder(self.k))
        self.now=datetime(2027,1,2,9,0)
        self.assertIn("拿快递",self.m.reminder(self.k))
        self.assertFalse(self.m.reminder(self.k))
    def test_single_start(self):
        app=oc.QApplication.instance() or oc.QApplication([])
        old=Path.cwd();real=brain.Brain
        with tempfile.TemporaryDirectory(dir=old) as d,patch.object(real,"train",lambda s:None):
            try:
                os.chdir(d)
                for name in ("兴趣.json","语料.txt","forest.png","xiaoya.png","sleep.png"):shutil.copy2(old/name,d)
                Path("config.json").write_text('{"ensemble":true,"skin":"yu"}',encoding="utf8")
                with patch.object(oc,"Brain",lambda:real(Path(d))):p=oc.DesktopPet()
                p.show();app.processEvents()
                self.assertEqual(p.touch.skin,"yu");self.assertFalse(p.config["ensemble"])
                self.assertFalse(p.partners)
                p.open_room();self.assertEqual(p.room.house.inhabitants(),["yu"])
                p.room.close()
                p.config["ensemble"]=True;p.sync_partners()
                self.assertEqual(len(p.partners),2)
                p.config.update(chatter=False,autonomy=True,duets41=True)
                p.duet.next=0;p.duet.tick()
                self.assertEqual(len(p.duet.pair),3)
                for actor,goal in zip(p.duet.pair,p.duet.goals):actor.move(goal)
                p.duet.tick()
                for actor in p.duet.pair:
                    self.assertTrue(p.mind.s.rows(actor.touch.skin,"虚拟经历"))
                p.duet.stop()
                oc.save_json("config.json",p.config)
                self.assertFalse(json.loads(Path("config.json").read_text("utf8"))["ensemble"])
                p.input_edit.setText("明天我要面试");p.handle_user_input()
                self.assertEqual(len(p.mind.s.rows("yu","情景")),1)
                center=Center(p);center.show();app.processEvents()
                self.assertGreater(center.mem.count(),0)
                center.close();p.close()
            finally:os.chdir(old)
