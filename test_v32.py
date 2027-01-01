import os,unittest,tempfile,shutil
os.environ["QT_QPA_PLATFORM"]="offscreen"
from pathlib import Path
from unittest.mock import patch
import oc,neural,cast,corpus,brain
from PyQt5.QtCore import QRect
from PyQt5.QtWidgets import QApplication,QMessageBox

class Update(unittest.TestCase):
    def test_ensemble(self):
        app=QApplication.instance() or QApplication([])
        root=Path.cwd()
        with tempfile.TemporaryDirectory(dir=root) as d,patch.object(brain.Brain,"train",lambda s:None):
            os.chdir(d)
            try:
                for f in ("语料.txt","兴趣.json","forest.png","xiaoya.png","sleep.png"):shutil.copy2(root/f,d)
                with patch.object(oc,"Brain",lambda:brain.Brain(Path(d))):
                    p=oc.DesktopPet()
                p.show()
                p.config["ensemble"]=True
                for skin in cast.NAMES:
                    p.select_skin(skin)
                    app.processEvents()
                    self.assertEqual(len(p.partners),2)
                    self.assertEqual(p.tts_worker.get_settings()["engine"],"vits")
                    self.assertIn(cast.NAMES[skin],p.brain.respond("你叫什么")[0])
                    for actor in [p]+p.partners:
                        actor.motion.animate()
                        self.assertFalse(actor.image_label.pixmap().isNull())
                        l=actor.ledge
                        with patch.object(l,"rect",return_value=QRect(245,200,305,300)),patch.object(l,"visible",return_value=[]):
                            self.assertTrue(l.start())
                            actor.motion.animate()
                            self.assertEqual(actor.motion.state,"攀爬")
                            l.tick(l.started+6)
                            actor.motion.animate()
                            self.assertEqual(actor.motion.state,"窗沿")
                        with patch.object(l,"rect",return_value=None):
                            self.assertFalse(l.tick(l.started+8))
                editor=corpus.Editor(p)
                editor.select("")
                editor.title.setText("自定义短句")
                editor.questions.setPlainText("夜航约定")
                editor.answers.setPlainText("第一句\n第二句")
                editor.save()
                self.assertEqual(p.brain.respond("夜航约定")[0],"第一句")
                self.assertEqual(p.brain.respond("夜航约定")[0],"第二句")
                p.brain.reload("classic")
                self.assertNotIn("自定义短句",p.brain.answers)
                p.brain.reload("yu")
                self.assertIn("自定义短句",p.brain.answers)
                with patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):editor.remove()
                self.assertNotIn("自定义短句",p.brain.answers)
                editor.close()
                p.bubble.close()
                p.close()
                app.processEvents()
            finally:os.chdir(root)
    def test_tts(self):
        self.assertEqual(len(neural.voices()),174)
        self.assertTrue(neural.synth("晚上好。","vits:41").startswith(b"RIFF"))

