import os,sys,subprocess,tempfile,unittest
os.environ["QT_QPA_PLATFORM"]="offscreen"
from pathlib import Path
from PyQt5.QtWidgets import QApplication
import doll,tailor
class Everyday(unittest.TestCase):
    def test_directions(self):
        app=QApplication.instance() or QApplication([])
        for skin in ("classic","forest","yu"):
            for act in ("背面","走路","窗沿","攀爬","待机"):
                def frame(t,d):return doll.render(skin,act,t,t,d,[12,0,0,0,0],{})[0].toImage()
                self.assertNotEqual(frame(.1,1),frame(.7,1))
                if act in ("走路","窗沿","攀爬"):
                    self.assertNotEqual(frame(.1,1),frame(.1,-1))
        for name,count in [("daily",16),("side",9),("rear",9)]:
            for i in range(count):self.assertFalse(tailor.sprite38(name,i).isNull())

    def test_actual_exit(self):
        code="""
import os,shutil,sys
from pathlib import Path
from unittest.mock import patch
import oc,brain
root=Path.cwd()
sys.path.insert(0,str(root))
os.chdir(sys.argv[1])
for name in ("语料.txt","兴趣.json","forest.png","xiaoya.png","sleep.png"):
    shutil.copy2(root/name,name)
app=oc.QApplication([])
app.setQuitOnLastWindowClosed(False)
with patch.object(oc,"Brain",lambda:brain.Brain(Path.cwd())),patch.object(brain.Brain,"train",lambda s:None):
    p=oc.DesktopPet()
    p.owns_event_loop=True
    app.aboutToQuit.connect(p.shutdown)
    p.show()
    p.config["ensemble"]=True
    p.sync_partners()
    p.open_room()
    p.pet_say("退出测试")
    assert len(p.partners)==2
    oc.QTimer.singleShot(400,p.close)
    app.exec_()
    assert not p.tts_worker._thread.is_alive() and not p.partners
    assert not p.room.isVisible() and not p.bubble.isVisible()
    assert not p.motion.timer.isActive()
    print("closed")
"""
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            run=subprocess.run([sys.executable,"-B","-c",code,d],timeout=35,capture_output=True)
            self.assertEqual(run.returncode,0,run.stderr[-600:])
            self.assertIn(b"closed",run.stdout)
