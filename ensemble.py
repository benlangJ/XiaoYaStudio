"""同屏伙伴复用主窗口的资源、好感和语音线程，不重复训练模型或打开摄像头。"""
import time
from PyQt5.QtCore import Qt,QPoint
from PyQt5.QtWidgets import QWidget,QLabel,QLineEdit,QMenu
from motion import Motion
from interaction import Touch
from behavior import Companion
from ledge import Ledge
from cast import NAMES
import voice_lines

class Partner(QWidget):
    def __init__(self,owner,skin,offset):
        super().__init__(owner,Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint)
        self.owner=owner
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(220,260)
        self.config=dict(owner.config,skin=skin,animated=True,windows=False,document=False)
        self.mind=owner.mind
        self.brain=owner.brain
        self.impacts=owner.impacts
        self.image_label=QLabel(self)
        self.image_label.setFixedSize(220,260)
        self.image_label.setAlignment(Qt.AlignCenter)
        self.input_edit=QLineEdit(self)
        self.input_edit.hide()
        self.is_dragging=self.is_sleeping=self.busy=self.is_speaking=False
        self.last_user_activity=time.time()
        self.mood_value=60
        self.mood_state="平静"
        self.bubble=type(owner.bubble)()
        self.bubble.finished_all.connect(self.stop_speech)
        self.ledge=Ledge(self)
        self.companion=Companion(self)
        self.motion=Motion(self,owner.motion)
        self.touch=Touch(self)
        self.mind.sync(self)
        self.setToolTip(NAMES[skin]+" · 右键可切换主角")
        area=owner.screen().availableGeometry()
        x=owner.x()+offset
        if x<area.left():x=owner.x()+abs(offset)
        if x>area.right()-220:x=owner.x()-abs(offset)
        self.move(max(area.left(),min(area.right()-220,x)),max(area.top(),min(area.bottom()-260,owner.y())))
        import together
        together.resize(self)
        self.show()
        self.motion.animate()

    def stop_speech(self):self.is_speaking=False
    def update_character_image(self,key):self.motion.animate()
    def refresh_score(self):self.owner.refresh_score()
    def _update_bubble_position(self):
        area=self.screen().availableGeometry()
        self.bubble.move(max(area.left(),min(area.right()-285,self.x())),max(area.top(),self.y()-110))
    def pet_say(self,text):
        self.is_speaking=True
        self._update_bubble_position()
        self.bubble.speak(text)
    def _speak_ai_reply(self,text,shift=0,action=None,score=None,mood=None):
        if not self.owner.tts_enabled:return
        cfg=dict(self.owner.config.get("cast_voices",{}).get(self.touch.skin,{}))
        if not cfg:cfg=dict(engine="vits",voice={"forest":"vits:41","classic":"vits:45","yu":"vits:21"}[self.touch.skin],sapi_rate=165)
        self.owner.tts_worker.speak(text,shift,cfg)
    def say_action(self,act):
        text,shift=voice_lines.reply(act,self.mind.tone(self.touch.skin),self.mood_value)
        self.pet_say(text)
        self._speak_ai_reply(text,shift)
    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton:self.touch.press(e)
    def mouseMoveEvent(self,e):self.touch.move(e)
    def mouseReleaseEvent(self,e):
        if e.button()==Qt.LeftButton:self.touch.release(e)
    def wheelEvent(self,e):
        import together
        together.wheel(self,e)
    def contextMenuEvent(self,e):
        menu=QMenu(self)
        swap=menu.addAction("切换为主角 · "+NAMES[self.touch.skin])
        swap.setEnabled(not self.owner.busy)
        climb=menu.addAction("攀爬窗口")
        sit=menu.addAction("侧坐到窗沿")
        front=menu.addAction("正坐到窗沿")
        size=menu.addAction("调整角色大小")
        hide=menu.addAction("暂时离开")
        action=menu.exec_(e.globalPos())
        if action==swap:self.owner.select_skin(self.touch.skin)
        elif action==front:
            if not self.ledge.start("窗沿"):self.motion.preview("正坐")
            self.ledge.front=True
        elif action in (climb,sit):
            if not self.ledge.start("攀爬" if action==climb else "窗沿"):self.pet_say("需要给窗口留出一些空间哦。")
        elif action==size:
            import together
            together.size_dialog(self)
        elif action==hide:
            self.owner.duet.stop()
            self.owner.partners.remove(self)
            self.close()
        menu.deleteLater()
    def closeEvent(self,e):
        self.motion.timer.stop()
        self.companion.stop()
        self.touch.timer.stop()
        self.bubble.close()
        self.bubble.deleteLater()
        self.deleteLater()
        e.accept()

