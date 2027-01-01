import os,tempfile,unittest,json,time,shutil,threading
from pathlib import Path
from unittest.mock import patch
from http.server import HTTPServer,BaseHTTPRequestHandler
os.environ["QT_QPA_PLATFORM"]="offscreen"
import oc
from brain import Brain
from behavior import classify
base=Path(__file__).parent.resolve()

class Tests(unittest.TestCase):
    def test_scene(self):
        self.assertEqual(classify("test.py - Visual Studio Code"),"code")
        self.assertEqual(classify("页岩文献.pdf"),"paper")
        self.assertEqual(classify("隐私 - music"),"private")

    def test_desktop(self):
        app=oc.QApplication.instance() or oc.QApplication([])
        with tempfile.TemporaryDirectory() as d:
            old=os.getcwd()
            os.chdir(d)
            try:
                for f in ("兴趣.json","语料.txt","xiaoya.png","sleep.png"):
                    shutil.copy2(base/f,d)
                with patch.object(oc,"Brain",lambda:Brain(Path(d))):
                    p=oc.DesktopPet()
                p.show()
                app.processEvents()
                self.assertFalse(p.image_label.pixmap().isNull())
                for text in ["你好","我今天不开心","聊聊像素游戏","科幻","你喜欢什么","我喜欢猫咪","写代码","Python"]:
                    p.input_edit.setText(text)
                    p.handle_user_input()
                    print(text,oc.load_json("chat_history.json",[])[-1]["content"],p.badge.text())
                b=Brain(Path(d))
                self.assertFalse(Path("friendship.json").exists())
                self.assertTrue(p.mind.s.rows(p.touch.skin,"用户偏好"))
                self.assertEqual(b.respond("猫咪")[1],0)
                self.assertEqual(b.respond("猫咪",time.time()+61)[1],0)
                p.stop_mouth_anim()
                p.input_edit.clearFocus()
                p.last_user_activity=0
                p.companion.last_move=0
                p.companion.last_comment=time.monotonic()
                with patch.object(p,"underMouse",return_value=False):
                    p.companion.tick()
                    self.assertIsNotNone(p.companion.target)
                    p.companion.last_comment=0
                    p.mind.s.set("*","quiet",[0,0])
                    with patch.object(p.companion,"window",return_value="code"):
                        p.companion.tick()
                    self.assertEqual(p.companion.last_kind,"code")
                class Handler(BaseHTTPRequestHandler):
                    def do_POST(self):
                        self.server.request_body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                        self.send_response(200)
                        self.end_headers()
                        self.wfile.write(json.dumps({"choices":[{"message":{"content":"接口测试通过"}}]}).encode())
                with HTTPServer(("127.0.0.1",0),Handler) as server:
                    server.timeout=5
                    threading.Thread(target=server.handle_request,daemon=True).start()
                    p.config.update(online=True,api_url=f"http://127.0.0.1:{server.server_port}/v1/chat/completions")
                    p.input_edit.setText("test")
                    p.handle_user_input()
                    for i in range(100):
                        app.processEvents()
                        if not p.busy: break
                        time.sleep(.05)
                    self.assertEqual(oc.load_json("chat_history.json",[])[-1]["content"],"接口测试通过")
                    self.assertEqual([m["role"] for m in server.request_body["messages"]],["system","user"])
                deadline=time.monotonic()+45
                while not p.brain.chat and time.monotonic()<deadline:
                    app.processEvents()
                    time.sleep(.1)
                self.assertTrue(p.brain.chat)
                p.bubble.close()
                p.close()
            finally:
                os.chdir(old)

