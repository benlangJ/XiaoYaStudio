"""只保留活动分类，不保存标题、文档文字和光标位置。"""
import os, re, random, subprocess, threading, time
from pathlib import Path
from motion import SCENES
import win32gui,win32process
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer,QPoint
from PyQt5.QtGui import QCursor

WORDS={
 "error":("报错啦？先看最后一行，我陪你一起找原因。","先把出错的那一步单独跑跑看？"),
 "code":("你写代码，我去旁边守着。调通了记得告诉我！","变量名起好了吗？我最喜欢叫 sprout。"),
 "paper":("读到论文啦，我去边上给你腾点地方。","我在旁边看着呢，读完这段一起歇会儿？"),
 "music":("这首适合摇尾巴吗？","给你的歌单留一个位置，我想听点轻快的。"),
 "game":("找到宝箱记得分我一颗糖！","你玩，我负责在旁边加油。"),
 "video":("我去角落坐好，不挡字幕。",),
 "sheet":("看了这么多格子，眼睛也要休息一下呀。",)}
def classify(title):
    for name,pattern in [
        ("private",r"银行|验证码|密码|隐私|无痕|登录|password|inprivate|incognito|支付|钱包|密钥|sign in|邮件|微信"),
        ("error",r"traceback|syntaxerror|编译失败|exception"),
        ("code",r"visual studio|pycharm|\.py\b|\.cpp\b|vscode|代码|github|codex"),
        ("paper",r"论文|核磁|页岩|\.pdf|\.docx|word\b|zotero|文献"),
        ("game",r"steam|游戏|unity"),("music",r"音乐|music|spotify"),
        ("video",r"bilibili|哔哩哔哩|youtube|播放器"),("sheet",r"excel|\.xlsx")]:
        if re.search(pattern,title,re.I):
            return name
    return ""

class Companion:
    def __init__(self,pet):
        self.pet=pet
        self.prev=QCursor.pos()
        self.target=None
        self.last_move=self.last_comment=self.last_mouse=time.monotonic()
        self.next_chat=time.monotonic()+85
        self.next_scan=0
        self.last_probe=0
        self.last_kind=""
        self.current=0
        self.probe=None
        self.stopping=False
        self.scene=None
        self.result=None
        self.timer=QTimer(pet)
        self.timer.timeout.connect(self.tick)
        self.timer.start(50)

    def stop(self):
        self.stopping=True
        self.timer.stop()
        proc=self.scene
        if proc is not None and proc.poll() is None:
            try:proc.kill();proc.wait(timeout=.5)
            except (OSError,subprocess.TimeoutExpired):pass
        if self.probe and self.probe.is_alive():self.probe.join(timeout=.6)

    def inspect(self,hwnd):
        if self.stopping:return
        try:
            with subprocess.Popen([str(Path(__file__).with_name("Scene.exe")),str(hwnd)],
                    stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW) as proc:
                self.scene=proc
                if self.stopping:proc.kill()
                try:out,_=proc.communicate(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill();proc.communicate();return
                key=out.decode("ascii","ignore").strip()
                if not self.stopping and key in WORDS:self.result=(hwnd,key)
        except OSError:pass
        finally:self.scene=None

    def inspect_terms(self,hwnd,terms):
        if self.stopping:return
        try:
            with subprocess.Popen([str(Path(__file__).with_name("Scene40.exe")),str(hwnd)],
                    stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW) as proc:
                self.scene=proc
                if self.stopping:proc.kill()
                try:out,_=proc.communicate("\n".join(terms).encode("utf8"),timeout=4)
                except subprocess.TimeoutExpired:
                    proc.kill();proc.communicate();return
                if out.isdigit() and int(out)<len(terms):
                    self.term_result=(hwnd,terms[int(out)],time.monotonic())
        except OSError:pass
        finally:self.scene=None

    def trigger(self,now):
        import custom_actions as actions
        p=self.pet
        if now<getattr(self,"next_term",0) or now<p.motion.until:return False
        self.next_term=now+2
        pref=p.config.get("triggers40",{}).get(p.touch.skin,{})
        items=actions.rows(p)
        if not items or not pref.get("title"):return False
        try:
            hwnd=win32gui.GetForegroundWindow()
            if not hwnd or win32process.GetWindowThreadProcessId(hwnd)[1]==os.getpid():return False
            title=win32gui.GetWindowText(hwnd)
            if classify(title)=="private":return False
            row=actions.match(items,title)
            if not row and pref.get("doc"):
                res=getattr(self,"term_result",None)
                self.term_result=None
                if res and res[0]==hwnd and now-res[2]<6:row=actions.match(items,res[1])
                terms=[w for r in items for w in r["keys"]]
                if not row and terms and now>=getattr(self,"doc_time",0) and not(self.probe and self.probe.is_alive()):
                    self.doc_time=now+12
                    self.probe=threading.Thread(target=self.inspect_terms,args=(hwnd,terms),daemon=True)
                    self.probe.start()
            if row and actions.play(p.motion,row):
                self.target=None;self.next_term=now+45
                return True
        except (OSError,win32gui.error):return False
        return False

    def window(self,now):
        p=self.pet
        if not p.config["windows"]:
            self.result=None
            return ""
        try:
            hwnd=win32gui.GetForegroundWindow()
            if not hwnd or win32process.GetWindowThreadProcessId(hwnd)[1]==os.getpid():
                return ""
            kind=classify(win32gui.GetWindowText(hwnd))
            if kind=="private":
                self.result=None
                return ""
            if p.config["document"]:
                if self.result:
                    h,k=self.result
                    self.result=None
                    if h==hwnd:
                        return k
                if (now>=self.next_scan or self.last_probe!=hwnd) and not (self.probe and self.probe.is_alive()):
                    self.next_scan=now+35
                    self.last_probe=hwnd
                    self.probe=threading.Thread(target=self.inspect,args=(hwnd,),daemon=True)
                    self.probe.start()
            return kind
        except Exception:
            return ""

    def tick(self):
        p=self.pet
        now=time.monotonic()
        cursor=QCursor.pos()
        speed=(cursor-self.prev).manhattanLength()
        self.prev=cursor
        if speed>4:
            self.last_mouse=now
        if p.is_sleeping and (speed>4 or time.time()-p.last_user_activity<2):
            p.is_sleeping=False
            p.update_character_image("normal1")
        if getattr(p,'paired',False):return
        if getattr(getattr(p,"dictation",None),"active",False):return
        if p.motion.pose.startswith("自定·") and now<p.motion.until:
            self.target=None;return
        if p.touch.active or p.touch.falling:
            self.target=None
            return
        if (now>=self.next_chat and p.config.get("chatter",True) and p.config.get("autonomy",True)
            and not (p.is_sleeping or p.busy or p.is_speaking or p.underMouse() or p.input_edit.text()
                     or QApplication.activeModalWidget() or QApplication.activePopupWidget())
            and time.time()-p.last_user_activity>35 and now-self.last_comment>55
            and getattr(p,"owner",p) is p):
            self.next_chat=now+15
            decision=p.mind.decide(p.touch.skin,time.time()-p.last_user_activity,
                p.input_edit.hasFocus() or speed>55 or p.ledge.state or now<p.motion.until)
            if decision:
                import talk41
                key,line,act=decision
                self.last_comment=now
                line=line or talk41.proactive(p)
                self.previous_line=line
                p.motion.play(act,4)
                p.pet_say(line);p._speak_ai_reply(line)
                return
        if now<p.motion.until and p.motion.pose in ("正坐","侧坐","泡泡浴","运动","跳绳","睡觉","喝茶") and not p.ledge.state:
            self.target=None;return
        if p.ledge.tick(now):return
        if (p.config.get("collision",False) and p.config["autonomy"] and speed>38 and
            now-p.touch.last_bump>4 and not (p.busy or p.is_speaking or p.input_edit.hasFocus() or
            QApplication.activeModalWidget() or QApplication.activePopupWidget()) and
            p.touch.hit(p.mapFromGlobal(cursor))):
            area=p.screen().availableGeometry()
            side=1 if p.geometry().center().x()<area.center().x() else -1
            p.move(p.x()+side*28,p.y())
            p.impacts.play(7,True)
            p.touch.last_bump=now
            p.motion.play("歪头",1.2)
            self.last_move=now
            self.target=None
            return
        if (not p.config["autonomy"] or p.is_dragging or p.busy or p.underMouse()
            or p.input_edit.text() or (p.isActiveWindow() and p.input_edit.hasFocus())
            or QApplication.activeModalWidget() or QApplication.activePopupWidget()
            or time.time()-p.last_user_activity<4):
            self.target=None
            return
        if p.is_speaking:
            return
        screen=p.screen().availableGeometry()
        left,right=screen.left(),max(screen.left(),screen.right()-p.width())
        top,bottom=screen.top(),max(screen.top(),screen.bottom()-p.height())
        def go(x,y):
            self.target=QPoint(max(left,min(right,x)),max(top,min(bottom,y)))
            self.last_move=now
        if now-self.last_mouse>120 and time.time()-p.last_user_activity>120:
            if not p.is_sleeping:
                p.is_sleeping=True
                p.update_character_image("normal5")
            return
        if p.is_sleeping:
            p.is_sleeping=False
            p.update_character_image("normal1")
        if self.trigger(now):return
        if p.config.get("chatter",True) and now-self.last_comment>90:
            self.last_comment=now
            kind=self.window(now)
            if kind and kind!=self.last_kind and not p.mind.quiet(p.touch.skin):
                self.last_kind=kind
                p.motion.play(SCENES[kind],4)
                import voice_lines
                text,shift=voice_lines.shade(random.choice(WORDS[kind]),p.mind.tone(p.touch.skin),p.mood_value,SCENES[kind])
                p.pet_say(text)
                p._speak_ai_reply(text,shift)
                go(left+15 if cursor.x()>screen.center().x() else right-15,
                   top+50 if kind=="video" else bottom-15)
                return
        if speed>60 and now-self.last_move>6 and screen.contains(cursor):
            go(cursor.x()+65 if cursor.x()<screen.center().x() else cursor.x()-p.width()-65,cursor.y()-140)
        elif now-self.last_move>24:
            go(random.choice([left+20,right-20]), random.randint(max(top,bottom-160),bottom))
        if self.target is not None:
            before=p.pos()
            d=self.target-before
            if d.manhattanLength()<7:
                p.move(self.target)
                self.target=None
            else:
                p.move(p.pos()+d*(7/d.manhattanLength()))

            delta=p.pos()-before
            if not delta.isNull():
                p.motion.step(delta.x(),delta.y())
