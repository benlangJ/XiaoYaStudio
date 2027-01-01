import os,unittest,time,sys
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace
from PyQt5.QtWidgets import QApplication,QWidget
from PyQt5.QtTest import QTest
from mind42.orchestrator import Mind
from mind42.panel import Center
from mind42.net44 import fit,unpack,initialize,np
from corpus import Editor

class Learning44(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.p=p=QWidget();p.mind=self.m=Mind(":memory:");self.k=k="forest"
        p.touch=SimpleNamespace(skin=k);self.s=self.m.s;self.l=self.m.learn
        self.q="松果星球的暗号是什么";self.a="山间落雪"
        self.w=Center(p);self.t=p.trainer;self.t.timer.stop()
    def tearDown(self):
        self.t.close();self.p.deleteLater();self.s.db.close()
    def wait(self):
        timeout=time.monotonic()+20
        while self.t.job and time.monotonic()<timeout:QTest.qWait(15)
        self.assertIsNone(self.t.job)
    def test_review(self):
        l,k,q,a=self.l,self.k,self.q,self.a
        self.m.event(k,"消息",q);self.m.event(k,"消息","应该回答："+a)
        self.assertFalse(l.approved(k))
        self.w.refresh();self.w.review()
        self.assertEqual(self.m.event(k,"消息",q+"？").reply,a)
        self.assertFalse(l.exact("yu",q))
        l.collect(k,q,"新答案","纠错");l.collect(k,q,"","未知")
        self.assertEqual(l.exact(k,q),a);self.assertEqual(l.samples(k)[0]["answer"],"新答案")
        self.p.brain=SimpleNamespace(character=k,directory=Path(__file__).parent)
        e=Editor(self.p);e.search.setText("审核 · "+q);e.items.setCurrentRow(0)
        self.assertEqual(e.answers.toPlainText(),a)
        e.answers.setPlainText("新暗号");e.save()
        self.assertEqual(l.exact(k,q),"新暗号")
    def test_gradients(self):
        r,b=fit({self.q:[self.a,1]},[],None,lambda x:None)
        w,meta=unpack(b);initial=initialize(len(meta["vocab"])+1,2)
        self.assertGreater(r["curve"][0][1],r["curve"][-1][1])
        self.assertGreater(sum(not np.array_equal(w[n],initial[n]) for n in w),3)
    def test_train(self):
        l,k,q,a=self.l,self.k,self.q,self.a
        l.approve(k,q,a);self.w.train();self.wait()
        self.assertEqual(self.s.get(k,"network"),1,self.w.training.status.text())
        self.assertEqual(self.m.event(k,"消息",q+"呀").reply,a)
        self.assertFalse(l.infer(k,"你好")[0])
        self.s.set(k,"checks44",[["请问"+q,"错误的期望"]])
        self.t.start(k);self.wait()
        self.assertFalse(self.s.get(k,"last44")["passed"])
        self.assertEqual(self.s.get(k,"network"),1)
        self.s.set(k,"checks44",[]);self.t.start(k);self.wait()
        self.assertEqual(self.s.get(k,"network"),2)
        self.t.rollback(k);self.assertEqual(self.s.get(k,"network"),1)
        l.drop(k,q);self.assertFalse(l.infer(k,q+"呀")[0])
        self.assertFalse(l.exact(k,q))
    def test_stale(self):
        self.l.approve(self.k,self.q,self.a);self.w.train()
        self.s.forget(self.k);self.wait()
        self.assertFalse(self.l.blob(self.k));self.assertFalse(self.s.get(self.k,"last44"))
    @patch("mind42.trainer44.idle")
    def test_idle(self,idle):
        t=self.t;self.l.approve(self.k,self.q,self.a)
        idle.return_value=30;t.poll();self.assertIsNone(t.job)
        idle.return_value=301;t.poll();self.assertIsNotNone(t.job)
        idle.return_value=0;t.poll();self.wait();self.assertFalse(self.l.blob(self.k))
        idle.return_value=301;t.delay=0;t.poll();self.wait()
        self.assertTrue(self.l.blob(self.k));t.poll();self.assertIsNone(t.job)

    def test_conflicting_check(self):
        from PyQt5.QtCore import QTimer
        k=self.k;self.l.approve(k,self.q,self.a)
        original=[[self.q+"？","另一个回答"]]
        self.s.set(k,"checks44",original)
        self.w.refresh()
        self.assertIn("预期回答不同",self.w.training.status.text())
        self.w.training.go.click()
        self.assertIsNone(self.t.job)
        self.assertFalse(self.w.training.skip_issue.isHidden())
        self.w.training.skip_issue.click();self.wait()
        self.assertEqual(self.s.get(k,"checks44"),original)
        self.assertEqual(self.s.get(k,"last44")["skipped_checks"],[1])
        self.assertTrue(self.s.get(k,"last44")["passed"])
        with patch("mind42.training_ui.QInputDialog.getMultiLineText",return_value=("请问"+self.q+" | "+self.a,True)):
            self.w.training.edit_issue.click()
        self.wait()
        self.assertEqual(self.s.get(k,"last44")["skipped_checks"],[])
        self.assertTrue(self.s.get(k,"last44")["passed"])
