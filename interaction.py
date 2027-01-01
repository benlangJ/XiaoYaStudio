"""用户规则使用纯数据，按优先级匹配，绝不执行导入包中的代码。"""
from pathlib import Path
import json, time, random, math
from PyQt5.QtCore import Qt, QPoint, QTimer, QRectF, QPointF
from PyQt5.QtGui import QImage, QPixmap, QPainter, QColor, QPen
from PyQt5.QtWidgets import QApplication, QMessageBox
from motion import ACTIONS
from sprite import heart

ZONES=["头顶","耳朵","脸颊","手掌","尾巴","书本","鞋子","衣袖"]
COLORS=["#ed6246","#eaaf28","#e375af","#269a78","#6866cf","#498bd1","#805438","#79ad45"]
from body import PARTS,legacy
BUILTIN=8
def install_parts():
    for i,name in enumerate(PARTS):
        if name not in ZONES:
            ZONES.append(name)
            COLORS.append(QColor.fromHsv(i*139%360,132,212).name())
install_parts()
LABELS=["轻点","抚摸","长按"]
PERIOD=["全天","早晨","白天","夜晚"]
MOOD=["不限","低落","平稳","愉快"]
ROOT=Path(__file__).resolve().parent
# 站姿的参考区域，采用 220×260 逻辑坐标。自定义 PNG 可替换。
BOXES={
 "forest":[(93,4,17,17),(87,0,36,12),(92,19,25,23),(50,31,24,30),(140,78,59,78),(115,103,26,32),(85,225,39,33),(0,0,220,260)],
 "classic":[(84,4,38,37),(58,13,78,27),(83,42,39,43),(55,55,28,37),(137,85,53,78),(97,97,34,39),(72,207,56,52),(0,0,220,260)]}

BOXES["yu"]=[(91,2,40,17),(88,17,46,9),(95,26,33,24),(47,74,37,58),(136,124,40,48),(114,58,36,49),(68,211,84,49),(0,0,220,260)]

def atomic(file,data):
    file=Path(file)
    tmp=file.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")
    tmp.replace(file)

def defaults():
    rows=[]
    def add(zone,event,act,msg,low=0,high=100,period="全天",mood="不限",seconds=0):
        rows.append(dict(zone=zone,event=event,act=act,msg=msg,low=low,high=high,
                         period=period,mood=mood,seconds=seconds,gain=1,cool=60))
    add("头顶","抚摸","睡觉","再摸一会儿，我就要睡着啦。",seconds=6)
    add("头顶","抚摸","笑眼","唔，今天也辛苦啦。",seconds=3)
    add("头顶","轻点","歪头","今天有点没精神，陪我坐一会儿吧。",mood="低落")
    add("头顶","轻点","挥手","早安，叶子上还挂着露珠呢！",period="早晨")
    add("头顶","长按","睡觉","晚安，明天见。",period="夜晚")
    for zone in ZONES:
        if zone not in PARTS or zone in ZONES[:8] or zone in CUSTOM:rows.extend(zone_rules(zone))
    return rows

# 每个部位依次为初识、熟悉、亲近。每档分别对应轻点、抚摸、长按。
LINES={
"头顶":[("叶子歪了吗？","轻一点，发卡会松。","你发现什么了？"),
       ("帮我看看有没有落叶？","梳到耳后就好，谢啦。","手好暖，借我挡会儿风。"),
       ("闭着眼我也能猜到是你！","往左一点。对，就是那里。","再靠一会儿，我们都歇歇。")],
"耳朵":[("刚才是你碰了我的耳尖？","痒，耳朵要竖起来了。","我还得听林子里的脚步呢。"),
       ("嘘，听见鸟叫了吗？","耳朵跟着你的手在转。","说吧，秘密我会保管好。"),
       ("听到你来，我就醒了。","你摸左边，右边还在偷听。","靠近些，今天想听你说话。")],
"脸颊":[("脸上沾了墨吗？","不用擦啦，那是雀斑。","怎么啦，我在听。"),
       ("猜猜我刚偷吃了什么？","刚从外面回来，脸还有点凉。","对视挑战？我可要笑了。"),
       ("又被你逗笑了。","今天的烦恼都被揉散了。","再看下去，我要先脸红了。")],
"手掌":[("你好，我是小芽。","掌心有点粗，常爬树嘛。","要我带路吗？"),
       ("来，击个掌！","看，手心里有颗种子。","一起去找棵树乘凉？"),
       ("老规矩，先击掌再出发！","把今天的好运分你一半。","握紧啦，下一站你选。")],
"尾巴":[("当心，尾巴会扫到你。","要顺着毛梳哦。","等等，我要失去平衡了。"),
       ("它好像在跟你打招呼。","这根小树枝藏得真深。","是不是很像一条围巾？"),
       ("我一高兴它就藏不住。","梳得好蓬松，换我帮你吧。","冷吗？分你一半尾巴。")],
"书本":[("这是我的植物图鉴。","小心别碰掉书签。","你想看哪一页？"),
       ("这页画的是蕨类。","纸上还有松木的香气。","我念一段，你来猜名字。"),
       ("你上次喜欢的那页，我折了角。","这片叶子送你当书签。","今天的观察笔记，写我们俩。")],
"鞋子":[("鞋带松了吗？","谢谢，刚踩过泥。","这里有串小脚印。"),
       ("要比赛谁先到吗？","鞋底还粘着一片红叶。","走累啦？陪你坐会儿。"),
       ("你带路，我跟上！","靴子亮了，今天适合远行。","慢慢走，等你一起。")],
"衣袖":[("袖口勾到树枝了吗？","花纹是手绣的。","找我有事吗？"),
       ("拉拉袖子我就知道啦。","这片蕨叶绣了整整一晚。","走，带你去看萤火虫。"),
       ("不用拉，我也会等你的。","下次给你绣一片一样的。","想让我留下？好，陪着你。")]}
def zone_rules(zone):
    out=[]
    lines=LINES.get(zone,[(f"你发现了我的{zone}呀。","轻轻的就好。","想看仔细一点？"),
        ("又来找我啦？","有点痒，慢慢来。","陪我聊会儿吧。"),
        ("一猜就是你！","嗯，还是你最懂我。","今天也留一点时间给我吧。")])
    for i,(lo,hi) in enumerate(((0,29),(30,74),(75,100))):
        for j,event in enumerate(LABELS):
            acts=[["歪头","鼓腮","思考"],["眨单眼","笑眼","挥手"],["欢呼","撒娇","害羞"]]
            act=acts[i][j]
            if zone=="书本" and j!=1:act=("读书","思考","翻阅")[i]
            if zone=="鞋子" and j==0:act=("歪头","律动","跳跃")[i]
            if zone=="手掌" and j==0:act=("挥手","眨单眼","欢呼")[i]
            out.append(dict(zone=zone,event=event,act=act,msg=lines[i][j],low=lo,high=hi,
                            period="全天",mood="不限",seconds=0,gain=1,cool=60))
    return out

CUSTOM=[]
REGISTRY=Path("自定义区域.json")
def zone_name(name):
    if not isinstance(name,str) or not 1<=len(name.strip())<=18 or not name.isprintable():
        raise ValueError("请输入 1 到 18 个可见字符")
    name=name.strip()
    if name in ZONES or name=="擦除":raise ValueError("区域名已存在，请换一个")
    if len(CUSTOM)>=64:raise ValueError("最多添加 64 个区域")
    return name

def register(name,save=True):
    name=zone_name(name)
    n=len(CUSTOM)
    color=QColor.fromHsv((193+137*n)%360,185,220-35*(n%3)).name()
    if save:atomic(REGISTRY,CUSTOM+[name])
    CUSTOM.append(name)
    ZONES.append(name)
    COLORS.append(color)

def load_zones():
    CUSTOM.clear()
    del ZONES[8:]
    del COLORS[8:]
    install_parts()
    if REGISTRY.exists():
        names=json.loads(REGISTRY.read_text("utf-8-sig"))
        if not isinstance(names,list):raise ValueError("区域列表损坏")
        for name in names:
            if name in PARTS and name not in ZONES[:8]:
                i=ZONES.index(name)
                ZONES.pop(i);COLORS.pop(i)
            register(name,False)

def validate(rows):
    if not isinstance(rows,list) or len(rows)>2000:
        raise ValueError("规则包格式不正确或超过 2000 条")
    for r in rows:
        for k,choices in zip(("zone","event","act","period","mood"),(ZONES,LABELS,ACTIONS,PERIOD,MOOD)):
            if r[k] not in choices: raise ValueError("未知选项 "+k)
        for k,limit in zip(("low","high","seconds","gain","cool"),(100,100,60,5,3600)):
            if type(r[k])!=int or not 0<=r[k]<=limit: raise ValueError("数值越界 "+k)
        if r["low"]>r["high"] or not isinstance(r["msg"],str) or len(r["msg"])>500:
            raise ValueError("检查表达强度范围或台词长度")
    return rows

def choose(rows,zone,ev,duration,score,mood,hour):
    period="早晨" if 6<=hour<10 else "白天" if 10<=hour<19 else "夜晚"
    feeling="低落" if mood<40 else "愉快" if mood>=80 else "平稳"
    match=next((r for r in rows if r["zone"]==zone and r["event"]==ev and
        r["low"]<=score<=r["high"] and r["mood"] in ("不限",feeling) and
        r["period"] in ("全天",period) and duration>=r["seconds"]),None)
    if match is None and zone in PARTS and legacy(zone)!=zone:
        return choose(rows,legacy(zone),ev,duration,score,mood,hour)
    return match

def mask_for(skin):
    file=Path("mask_"+skin+".png")
    if file.exists():
        im=QImage(str(file))
        if im.size().width()==220 and im.height()==260: return im
    im=QImage(220,260,QImage.Format_ARGB32)
    im.fill(Qt.transparent)
    q=QPainter(im)
    for idx in reversed(range(len(BOXES[skin]))):
        q.fillRect(*BOXES[skin][idx],QColor(COLORS[idx]))
    q.end()
    return im

YU_LINES={
"头顶":("发梢上有纸屑吗？","风把我的头发吹乱了，帮我理理？","一碰就知道是你。今天过得好吗？"),
"耳朵":("我在听，你说吧。","要说悄悄话吗？","你小声讲，我会替你保密。"),
"脸颊":("眼镜歪了？","是墨水吗？我刚画完星图。","别笑啦，今天已经第三次沾到墨了。"),
"手掌":("你好，我是屿川。","这只手一天要翻几百页书呢。","走吧，带你去看我的秘密书架。"),
"尾巴":("这是我的围巾。","这条围巾跟我去过很多地方。","风有点凉，围巾分你一半。"),
"书本":("这是馆藏的星图。","翻到第七页，看看北斗七星。","这颗小星星，由你来命名。"),
"鞋子":("刚从旧书库回来，沾了点灰。","要去散步吗？","走慢些，我想再陪你一段。"),
"衣袖":("袖口的金线是星轨。","拉住袖口就不会走散了。","好，我不走，陪你把故事听完。")}
def character_line(skin,r,score):
    if skin!="yu" or r["zone"] not in YU_LINES or r not in defaults():return r["msg"]
    text=YU_LINES[r["zone"]][0 if score<30 else 1 if score<75 else 2]
    if r["event"]=="抚摸":text="慢一点。"+text
    if r["event"]=="长按":text="找我吗？"+text
    return text

class Touch:
    def __init__(self,p):
        self.pet=p
        self.skin=p.config.get("skin","forest")
        self.last_tap=-math.inf
        self.vx=self.v=0
        self.samples=[]
        try:load_zones()
        except Exception as exc:QMessageBox.warning(p,"区域读取失败",str(exc))
        self.rules=Path("互动规则.json")
        if not self.rules.exists(): atomic(self.rules,defaults())
        try: self.rows=validate(json.loads(self.rules.read_text("utf-8-sig")))
        except Exception as e:
            self.rows=defaults()
            QMessageBox.warning(p,"已临时使用默认规则",str(e))
        self.mask=mask_for(self.skin)
        self.dynamic=None
        self.active=False
        self.falling=False
        self.last_bump=0
        self.locked=False
        self.timer=QTimer(p)
        self.timer.timeout.connect(self.drop)
        self.timer.setInterval(16)
        p.setMouseTracking(True)
        p.image_label.setAttribute(Qt.WA_TransparentForMouseEvents,True)

    def hit(self,pos):
        p=self.pet
        point=p.image_label.mapFrom(p,pos)
        point=QPoint(int(point.x()*220/p.image_label.width()),int(point.y()*260/p.image_label.height()))
        pix=p.image_label.pixmap()
        if not pix or not self.mask.rect().contains(point): return None
        x,y=point.x(),point.y()
        px=x-(220-pix.width())//2
        py=y-(260-pix.height())//2
        if not pix.rect().contains(px,py) or pix.toImage().pixelColor(px,py).alpha()<60:return None
        ledge=getattr(p,"ledge",None)
        if ledge and ledge.state and not ledge.approaching:
            point=QPoint(round(110+(x-110)/ledge.scale),round(y/ledge.scale))
            if not self.mask.rect().contains(point):return None
        color=self.mask.pixelColor(point)
        if not color.alpha() or color.name() not in COLORS:
            if self.dynamic is not None and not Path("mask_"+self.skin+".png").exists():
                active=self.dynamic.pixelColor(point)
                if active.alpha() and active.name() in COLORS:return ZONES[COLORS.index(active.name())]
            return None
        if self.dynamic is not None and getattr(p.motion,"body_skin",None)==self.skin and not Path("mask_"+self.skin+".png").exists() and COLORS.index(color.name())<8:
            part=self.dynamic.pixelColor(point)
            if part.alpha() and part.name() in COLORS:
                name=ZONES[COLORS.index(part.name())]
                if name=="头发" and COLORS.index(color.name())==0 and not self.pet.config.get("layers",{}).get(self.skin,[0])[0]:return "头顶"
                return name
        return ZONES[COLORS.index(color.name())]

    def press(self,e):
        p=self.pet
        self.zone=self.hit(e.pos())
        if not self.zone or p.busy:return
        p.ledge.stop()
        self.active=True
        self.falling=False
        self.timer.stop()
        p.is_sleeping=False
        p.companion.target=None
        p.last_user_activity=time.time()
        self.start=self.prev=e.globalPos()
        self.when=time.monotonic()
        self.samples=[(self.when,self.start)]
        self.travel=0
        self.offset=e.globalPos()-p.pos()
        p.is_dragging=bool(e.modifiers()&Qt.ShiftModifier)
        self.locked=False
        p.setCursor(Qt.ClosedHandCursor)

    def move(self,e):
        p=self.pet
        if not self.active:
            p.setCursor(Qt.OpenHandCursor if p.config.get("hand",True) and self.hit(e.pos()) else Qt.ArrowCursor)
            return
        self.travel+=(e.globalPos()-self.prev).manhattanLength()
        self.prev=e.globalPos()
        distance=(self.prev-self.start).manhattanLength()
        if self.travel>=18 and self.travel>distance*1.4:
            self.locked=True
        if not self.locked and distance>36:
            p.is_dragging=True
        if p.is_dragging:
            self.sample(self.prev)
            self.bounds(self.prev)
            pos=self.prev-self.offset
            p.move(max(self.left,min(pos.x(),self.right)),max(self.top,min(pos.y(),self.floor)))
            p._update_bubble_position()
        elif self.travel>15 and time.monotonic()-self.when>.3:
            p.motion.play("笑眼",.45)

    def release(self,e):
        if not self.active:return
        p=self.pet
        self.active=False
        p.unsetCursor()
        p.last_user_activity=time.time()
        if p.is_dragging:
            p.is_dragging=False
            self.sample(e.globalPos())
            then,start=self.samples[0]
            now,end=self.samples[-1]
            scale=.016/max(.032,now-then)
            vel=end-start
            speed=math.hypot(vel.x(),vel.y())*scale
            scale*=min(1,42/max(1,speed))
            if speed<27 and p.config.get("animated",True):
                if p.ledge.snap(e.globalPos()):return
                seat=p.image_label.mapToGlobal(QPoint(p.image_label.width()//2,round(166*p.zoom)))
                if p.ledge.snap(seat):return
            self.land(p.config.get("gravity",True),vel.x()*scale,vel.y()*scale)
            return
        duration=time.monotonic()-self.when
        ev="抚摸" if self.travel>=15 else "长按" if duration>=.7 else "轻点"
        if ev=="轻点":
            now=time.monotonic()
            gap=now-self.last_tap
            self.last_tap=now
            if gap<.36:return
        r=choose(self.rows,self.zone,ev,duration,p.mind.tone(self.skin),p.mood_value,time.localtime().tm_hour)
        if r:self.perform(r)

    def perform(self,r,preview=False):
        p=self.pet
        mood=p.mood_value
        if not preview:
            p.mind.event(self.skin,"触摸",r["zone"]+"·"+r["event"],"触摸")
            p.mind.sync(p)
        tone=p.mind.tone(self.skin)
        p.motion.preview(r["act"])
        p.refresh_score()
        lines=character_line(self.skin,r,tone).splitlines()
        msg=random.choice(lines).strip() if lines else ""
        if msg:
            import voice_lines,talk41
            if not preview and r in defaults() and r["period"]=="全天" and not r["seconds"] and r["mood"]=="不限":
                msg=talk41.touch(self.skin,r,msg,tone)
            msg,shift=voice_lines.shade(msg,tone,mood,r["act"])
            p.pet_say(msg)
            if not preview:p._speak_ai_reply(msg,shift,r["act"],tone,mood)

    def sample(self,pos):
        now=time.monotonic()
        self.samples=[s for s in self.samples if now-s[0]<=.115]
        self.samples.append((now,pos))

    def bounds(self,pos):
        p=self.pet
        area=(QApplication.screenAt(pos) or p.screen()).availableGeometry()
        self.left,self.top=area.left(),area.top()
        self.right=max(self.left,area.right()-p.width()+1)
        self.floor=max(self.top,area.bottom()-p.height()+1)

    def land(self,gravity,vx=0,vy=0):
        p=self.pet
        self.bounds(p.frameGeometry().center())
        self.x=max(self.left,min(p.x(),self.right))
        self.y=max(self.top,min(p.y(),self.floor))
        p.move(self.x,self.y)
        self.vx,self.v=(vx,vy) if gravity else (0,0)
        self.thrown=abs(vx)+abs(vy)>9
        self.falling=gravity and (self.floor>self.y or abs(vx)+abs(vy)>1)
        if self.falling:self.timer.start()
        else:
            self.timer.stop()
            p.motion.play("落地",.56)

    def drop(self):
        if not self.falling:return
        p=self.pet
        self.v+=.82
        self.vx*=.994
        self.x+=self.vx
        self.y+=self.v
        if self.x<self.left or self.x>self.right:
            self.x=max(self.left,min(self.x,self.right))
            p.impacts.play(abs(self.vx),True)
            self.vx*=-.66
        if self.y<self.top:
            self.y=self.top
            p.impacts.play(abs(self.v),True)
            self.v*=-.56
        if self.y>=self.floor:
            self.y=self.floor
            p.impacts.play(self.v)
            self.v*=-.41
            self.vx*=.78
            if abs(self.v)<1.8:
                self.v=0
                if abs(self.vx)<.6:
                    self.vx=0
                    self.timer.stop()
                    self.falling=False
                    if self.thrown and not p.is_speaking:p.say_action("落地")
                    p.motion.play("落地",.56)
        p.move(round(self.x),round(self.y))
        p._update_bubble_position()
