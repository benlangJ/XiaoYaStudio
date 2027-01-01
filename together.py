"""独立大小、悬停帮助、同屏双人动作。"""
import time,random
from PyQt5.QtCore import Qt,QEvent,QObject,QTimer,QPoint
from PyQt5.QtWidgets import QToolTip,QApplication,QInputDialog
from PyQt5.QtGui import QCursor
from cast import NAMES

class Hint(QObject):
    def eventFilter(self,b,e):
        if e.type()==QEvent.Enter:QToolTip.showText(QCursor.pos(),b.toolTip(),b)
        if e.type()==QEvent.Leave:QToolTip.hideText()
        return False

def hints(p):
    p.hints=Hint(p)
    for name,desc in {"语料":"编辑当前角色的问答，教我新的说法。","房间":"打开四季小屋，选角色后点家具安排活动。",
       "配饰":"选择内置饰品，也能导入自己的透明 PNG。","语音":"语音输入 · "+(p.dictation.key or "快捷键已被占用，点击开始")+"\n说完稍停即可转文字，再按一次可取消。"}.items():
        b=p.quick[name];b.setToolTip(desc);b.installEventFilter(p.hints)
    p.image_label.setToolTip("按住 Ctrl 滚动鼠标滚轮，调整我的大小")

def resize(p,value=None,save=False):
    owner=getattr(p,"owner",p)
    sizes=owner.config.setdefault("sizes41",{})
    k=p.touch.skin
    area=p.screen().availableGeometry()
    if value is None:value=sizes.get(k,100)
    main=p is owner
    extra=(132 if p.tts_enabled else 104) if main else 0
    v=max(35,min(300,int(value),int((area.height()-extra)*100/260)))
    foot=p.y()+p.image_label.height()
    cx=p.geometry().center().x()
    p.zoom=v/100
    w,h=round(220*p.zoom),round(260*p.zoom)
    p.image_label.setScaledContents(True)
    p.image_label.setFixedSize(w,h)
    if main:
        p.main_layout.setAlignment(p.image_label,Qt.AlignHCenter)
        p.setFixedSize(max(220,w),h+extra)
        p.main_layout.activate()
    else:p.setFixedSize(w,h)
    if save:
        sizes[k]=v
        from oc import save_json,CONFIG_FILE
        save_json(CONFIG_FILE,owner.config)
    p.move(max(area.left(),min(cx-p.width()//2,area.right()-p.width()+1)),
           max(area.top(),min(foot-h,area.bottom()-p.height()+1)))
    p._update_bubble_position()

def size_dialog(p):
    v,ok=QInputDialog.getInt(p,"角色大小",NAMES[p.touch.skin]+" · 百分比（Ctrl + 滚轮也可调整）",round(p.zoom*100),35,300)
    if ok:resize(p,v,True)

def wheel(p,e):
    if e.modifiers()&Qt.ControlModifier and e.angleDelta().y():
        resize(p,round(p.zoom*100)+(5 if e.angleDelta().y()>0 else -5),True);e.accept()
    else:e.ignore()

DUOS=[
 ("送心意","收心意","这份小礼物给你，猜猜里面是什么？","听声音像一盒松子。我能现在拆吗？"),
 ("问好","回应","早就看见你啦，这边！","来啦，刚好有件趣事想讲给你听。"),
 ("运动","跳绳","我做深蹲，你来跳绳，轮流数数吧！","好呀，一、二、三，记得呼吸。"),
 ("正坐","侧坐","这里还能坐一个人，来吗？","好，我坐你旁边。一起看会儿风景吧。"),
 ("听歌","律动","分你一只耳机，听听这一段。","这个节拍我会，跟我一起摇摆！"),
 ("放气球","庆祝","气球升起来啦，快许愿！","许好了。这次先不告诉你。"),
 ("赏花","读书","接到了一片花瓣。","放在这一页吧，正好缺一枚书签。"),
 ("喝茶","看星星","要不要来杯热茶？","谢谢！快看，刚才那颗星星眨眼了。")]
TRIOS=[
 ("侧坐","正坐","侧坐","这边可以看到晚霞。","我坐中间，给你们留了位置。","快看，天边那一小朵云变红了。"),
 ("问好","庆祝","回应","大家都到了吗？","到齐了，今天是我们的小聚会。","那就从一个好消息开始吧！"),
 ("运动","跳绳","听歌","我来做热身示范。","我来跳绳，帮我数十下。","我给你们打拍子，一二一！"),
 ("赏花","读书","喝茶","风把花吹到书页上了。","这一片留着当书签吧。","歇一下，茶刚好泡好了。")]
class Duet:
    def __init__(self,p):
        self.p=p;self.pair=[];self.next=time.monotonic()+24;self.last=None
        self.timer=QTimer(p);self.timer.timeout.connect(self.tick);self.timer.start(50)
    def stop(self):
        for pet in self.pair:
            pet.paired=False;pet.companion.target=None
            if pet.motion.pose in self.scene[:len(self.pair)]:pet.motion.until=0
        self.pair=[];self.next=time.monotonic()+random.uniform(65,140)
    def free(self,p):
        return (p.isVisible() and p.config.get("animated",True) and not p.is_sleeping and not p.is_speaking
            and not p.busy and not p.is_dragging and not p.touch.active and not p.touch.falling and not p.ledge.state)
    def start(self,manual=False):
        if self.pair:self.stop()
        p=self.p
        pets=[x for x in [p]+p.partners if self.free(x) and x.screen()==p.screen()]
        if len(pets)<2:
            if manual:p.pet_say("请让至少两个空闲的动态角色在同一屏幕上。")
            self.next=time.monotonic()+10;return
        if len(pets)>=3 and (manual or getattr(self,"prefer_trio",True) or random.random()<.45):
            group=pets[:3];self.prefer_trio=False
        elif len(pets)>=3:
            group=random.sample(pets,2);self.prefer_trio=True
        elif manual and p in pets:group=[p,random.choice([x for x in pets if x!=p])]
        else:group=random.sample(pets,2)
        self.pair=sorted(group,key=lambda x:x.geometry().center().x())
        scenes=TRIOS if len(group)==3 else DUOS
        if not manual:
            energy=sum(p.mind.pad(x.touch.skin)[1] for x in group)/len(group)
            if energy<-.18:scenes=[scene for scene in scenes if scene[0] not in ("运动","放气球")]
            self.next=0
        self.scene=random.choice([x for x in scenes if x!=self.last]);self.last=self.scene
        area=p.screen().availableGeometry()
        offsets=[0]
        for a,b in zip(self.pair,self.pair[1:]):
            offsets.append(offsets[-1]+round(79*(a.zoom+b.zoom)))
        origin=round(sum(x.geometry().center().x() for x in group)/len(group)-offsets[-1]/2)
        origin=max(area.left()+self.pair[0].width()//2,min(area.right()-self.pair[-1].width()//2-offsets[-1],origin))
        floor=min(area.bottom()-max(x.height()-x.image_label.height() for x in group),max(x.y()+x.image_label.height() for x in group))
        self.goals=[]
        for x,offset in zip(self.pair,offsets):
            x.paired=True;x.companion.target=None;x.motion.until=0
            self.goals.append(QPoint(max(area.left(),min(area.right()-x.width(),origin+offset-x.width()//2)),max(area.top(),floor-x.image_label.height())))
        self.since=None;self.spoken=0;self.deadline=time.monotonic()+18
    def tick(self):
        now=time.monotonic();p=self.p
        blocked=p.busy or p.input_edit.text() or p.dictation.active or QApplication.activeModalWidget() or QApplication.activePopupWidget()
        if not self.pair:
            if p.partners and not blocked and not p.input_edit.hasFocus() and p.config.get("autonomy") and p.config.get("duets41",True) and now>=self.next:self.start()
            return
        if blocked or any(x.touch.active or x.is_dragging or x.ledge.state or not x.isVisible() for x in self.pair):
            self.stop();return
        count=len(self.pair)
        if self.since is None:
            if now>self.deadline:self.stop();return
            moving=False
            for x,goal in zip(self.pair,self.goals):
                delta=goal-x.pos();dist=delta.manhattanLength()
                if dist>3:
                    step=delta*min(1,10/dist);x.move(x.pos()+step);x.motion.step(step.x(),step.y());moving=True
            if moving:return
            self.since=now
            for j,x in enumerate(self.pair):
                x.motion.direction=-1 if j==count-1 else 1
                x.motion.walk_until=0
                x.motion.play(self.scene[j],count*3.6)
                others="、".join(NAMES[y.touch.skin] for y in self.pair if y!=x)
                p.mind.event(x.touch.skin,"伙伴","和"+others+"一起"+self.scene[j],"同屏互动")
                p.mind.sync(x)
        if self.spoken<count and now-self.since>=self.spoken*3.6:
            x=self.pair[self.spoken]
            if p.config.get("chatter",True) and not p.mind.quiet(p.touch.skin) and not p.mind.quiet(x.touch.skin):
                text=self.scene[count+self.spoken]
                x.pet_say(text);x._speak_ai_reply(text)
            self.spoken+=1
        if now-self.since>=count*3.6:self.stop()
