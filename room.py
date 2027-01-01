"""四季小屋。家具位置统一使用室内归一化坐标。"""
from pathlib import Path
import math,time,random
from PyQt5.QtCore import Qt,QTimer,QRectF,QPointF
from PyQt5.QtGui import QPainter,QPixmap,QColor,QPen,QPolygonF,QRadialGradient
from PyQt5.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QWidget,QLabel,QComboBox,QPushButton
import frames40
from cast import NAMES
from interaction import atomic

ROOT=Path(__file__).resolve().parent
ZONES={"书桌":(.165,.704,"桌边"),"花盆":(.429,.665,"浇水"),"窗边":(.554,.645,"背面"),
       "地毯":(.518,.766,"律动"),"床铺":(.819,.574,"卧床"),"床头灯":(.917,.704,"挥手")}
VERBS={"书桌":"翻书","花盆":"浇花","窗边":"赏景","地毯":"跳舞","床铺":"睡觉","床头灯":"调灯"}
CYCLE={"classic":["花盆","地毯","窗边","床铺"],"forest":["花盆","书桌","窗边","床铺"],"yu":["书桌","窗边","地毯","床铺"]}
SEASONS=["随月份","春 · 樱花","夏 · 绿林","秋 · 红枫","冬 · 初雪"]
def season_index(index,month):
    return index-1 if index else ((month-3)%12)//3

class House(QWidget):
    def __init__(self,dialog,pet):
        super().__init__(dialog)
        self.dialog=dialog;self.pet=pet
        self.setMinimumSize(680,382)
        self.setCursor(Qt.PointingHandCursor)
        self.season=None
        self.change_season(dialog.season.currentIndex())
        self.folk={}
        from kinetic import Transition
        self.tracks={k:Transition() for k in NAMES}
        self.start=self.last=time.monotonic()
        self.growth=0
        for i,k in enumerate(NAMES):
            place=["地毯","花盆","书桌"][i]
            x,y,_=ZONES[place]
            self.folk[k]=dict(x=x,y=y,act=place,next=self.start+9+i*5,face=1,step=0,arrival=self.start,moving=False)
        self.clock=QTimer(self)
        self.clock.timeout.connect(self.live)
    def change_season(self,i):
        s=season_index(i,time.localtime().tm_mon)
        if self.season!=s:
            self.season=s
            self.art=QPixmap(str(ROOT/["spring.png","cottage.png","autumn.png","winter.png"][s]))
            self.update()
    def inhabitants(self):
        return list(NAMES) if self.dialog.all.isChecked() else [self.dialog.who.currentData()]
    def go(self,k,place):
        actor=self.folk[k]
        now=time.monotonic()
        for who,b in self.folk.items():
            if who!=k and b["act"]==place:
                b.update(act=actor["act"],arrival=None,moving=True,next=now+18)
        actor.update(act=place,next=now+random.uniform(18,30),arrival=None,moving=True)
        self.update()
    def live(self):
        now=time.monotonic()
        dt=min(.1,now-self.last)
        self.last=now
        if not self.dialog.season.currentIndex():self.change_season(0)
        for k in self.inhabitants():
            a=self.folk[k]
            if self.dialog.auto.isChecked() and now>=a["next"]:
                used={b["act"] for b in self.folk.values()}
                choices=[z for z in CYCLE[k] if z not in used]
                if time.localtime().tm_hour in range(0,6) and "床铺" in choices:place="床铺"
                else:place=random.choice(choices or [z for z in ZONES if z not in used])
                self.go(k,place)
            x,y,_=ZONES[a["act"]]
            dx=x-a["x"];dy=y-a["y"]
            dist=math.hypot(dx,dy*.57)
            a["moving"]=dist>.003
            if a["moving"]:
                track=self.tracks[k]
                if track.dst and (track.dst[1] or track.value(now)[1]>.04):
                    continue
                ratio=min(1,dt*min(.22,.07+dist)/dist)
                a["x"]+=dx*ratio;a["y"]+=dy*ratio
                if abs(dx)>.005:a["face"]=1 if dx>0 else -1
                a["step"]+=ratio*dist*15
            elif a["arrival"] is None:
                a.update(x=x,y=y,arrival=now)
                if hasattr(self.pet,"mind"):self.pet.mind.event(k,"房间",VERBS[a["act"]],"虚拟小屋")
                if a["act"]=="床头灯":self.dialog.night.toggle()
            elif a["act"]=="花盆":
                self.growth=min(1,self.growth+dt*.23)
        self.dialog.status.setText("   ".join(NAMES[k]+" · "+("走向"+self.folk[k]["act"] if self.folk[k]["moving"] else VERBS[self.folk[k]["act"]]) for k in self.inhabitants()))
        self.update()
    def mousePressEvent(self,e):
        x=e.x()/self.width();y=e.y()/self.height()
        if x<.285:z="书桌"
        elif .285<=x<.395 and y>.37 or .59<x<.7 and .39<y<.63:z="花盆"
        elif x>.91 and y<.55:z="床头灯"
        elif x>.705:z="床铺"
        else:z="窗边" if y<.59 else "地毯"
        self.go(self.dialog.who.currentData(),z)
    def weather(self,p,t):
        p.save()
        p.setClipRect(QRectF(332,82,327,164))
        colors=["#ffbacc","#f4ffac","#d05a21","#ffffff"]
        for i in range(40):
            u=(i*.347+t*(.048 if self.season==1 else .13))%1
            x=348+((i*79+13*math.sin(i+t)+t*5)%298)
            y=83+165*(1-u if self.season==1 else u)
            p.setBrush(QColor(colors[self.season]))
            p.setOpacity(.53+.36*math.sin(i+t))
            p.save();p.translate(x,y);p.rotate(120*u+i)
            p.drawEllipse(QPointF(0,0),2.3,2.3 if self.season==3 else 4.3)
            p.restore()
        p.restore()
    def furniture(self,p,z,x,y,age,scale):
        p.save();p.translate(x,y);p.scale(scale,scale)
        def oval(x,y,w,h,c):
            p.setPen(Qt.NoPen);p.setBrush(QColor(c));p.drawEllipse(QPointF(x,y),w,h)
        def line(x,y,u,v,c,w=2):
            p.setPen(QPen(QColor(c),w,Qt.SolidLine,Qt.RoundCap));p.drawLine(QPointF(x,y),QPointF(u,v))
        def patch(c,*points):
            p.setPen(Qt.NoPen);p.setBrush(QColor(c));p.drawPolygon(QPolygonF([QPointF(*xy) for xy in points]))
        if z=="地毯":
            for j in range(3):
                u=(age*.6+j*.31)%1
                xx=55*math.sin(j*4+age);yy=-110-u*67
                oval(xx,yy,4,3,"#ffdc82");line(xx+3,yy,xx+3,yy-12,"#ffdc82")
        elif z=="窗边":
            p.setPen(QColor("#fff4c0"))
            p.drawText(QPointF(28,-164+3*math.sin(age)),["春风","夏荫","秋叶","初雪"][self.season])
        elif z=="床铺":
            p.setPen(QColor("#fcf3cf"))
            for j in range(3):p.drawText(QPointF(64+j*10,-65-30*((age*.5+.32*j)%1)),"z")
        p.restore()
    def paintEvent(self,e):
        p=QPainter(self)
        p.setRenderHints(QPainter.SmoothPixmapTransform|QPainter.Antialiasing)
        p.scale(self.width()/960,self.height()/540)
        p.drawPixmap(0,0,960,540,self.art)
        t=time.monotonic()-self.start
        p.setPen(Qt.NoPen);self.weather(p,t)
        for j in range(round(self.growth*7)):
            p.setBrush(QColor(["#ffd8c6","#fff1b0","#ea9951","#d9ebff"][self.season]))
            p.drawEllipse(QPointF(315+22*math.sin(j*2.8),232+10*math.cos(j)),5,4)
        for k in sorted(self.inhabitants(),key=lambda key:self.folk[key]["y"]):
            a=self.folk[k];z="" if a["moving"] else a["act"]
            act="走路" if not z else ZONES[z][2]
            age=max(0,time.monotonic()-(a["arrival"] or time.monotonic()))
            import stride,kinetic,tailor
            now=time.monotonic()
            direction=1 if z in ("书桌","床铺") else -1 if z=="花盆" else a["face"]
            track=self.tracks[k]
            state=track.sample(act,direction,now)
            custom=self.pet.config.get("part_textures",{}).get(k,{})
            i,side=frames40.pose(k,act,t,a["step"]*4,direction,state,age)
            tilt=4*math.sin(t*5) if z=="地毯" else 0
            pix,_=frames40.paint(k,i,side,t,custom,tilt,state[6],hit=False)
            x,y=a["x"]*960,a["y"]*540
            scale={"classic":.87,"yu":1.08,"forest":1.01}[k]*(1+.5*(a["y"]-.68))
            height=193*scale
            unit=height/260
            sit,lie=state[1],state[6]
            # 椅面高度不随身高变化。座骨在画布第 153 行，衣服下缘再低 13 像素。
            feet=y+sit*(306+(260-166)*unit-y)
            if lie>0:
                x=kinetic.mix(x,739+(kinetic.BUILD[k].spine+kinetic.BUILD[k].head*.42)*unit,lie)
                feet=kinetic.mix(feet,259+107*unit,lie)
            p.setPen(Qt.NoPen)
            if sit<.95:
                p.setBrush(QColor(47,30,20,int(66*(1-sit))));p.drawEllipse(QPointF(x,y-2),height*.19,height*.03)
            p.save()
            if lie>.6:
                # 被褥压住膝腿，露出靠枕上的头和肩。
                from PyQt5.QtGui import QPainterPath
                edge=960-190*kinetic.ease((lie-.6)/.4)
                mask=QPainterPath()
                mask.addPolygon(QPolygonF([QPointF(0,0),QPointF(edge+42,0),
                    QPointF(edge+24,227),QPointF(edge,252),QPointF(edge+7,540),QPointF(0,540)]))
                p.setClipPath(mask)
            p.drawPixmap(QRectF(x-110*unit,feet-height,220*unit,height),pix,QRectF(pix.rect()))
            p.restore()
            if lie>.04:
                q=kinetic.ease((lie-.16)/.84)
                p.save();p.translate(897,348);p.shear(-.06,.18)
                width=32+133*q
                p.setOpacity(kinetic.ease(lie*4))
                rise=1.4*math.sin(2.15*t)
                stride.blit(p,tailor.sprite38("rear",8),-width,-98+rise,width,98-rise)
                p.restore()
            if z=="床铺" and lie<.85:continue
            self.furniture(p,z,x,y,age,scale)
        if self.dialog.night.isChecked():
            p.fillRect(QRectF(0,0,960,540),QColor(16,25,69,115))
            for x,y in ((918,221),(167,248)):
                g=QRadialGradient(x,y,170)
                g.setColorAt(0,QColor(255,208,117,155));g.setColorAt(1,QColor(255,204,126,0))
                p.fillRect(QRectF(0,0,960,540),g)
        p.end()

class Room(QDialog):
    def __init__(self,pet):
        super().__init__(pet)
        self.setWindowTitle("小芽  /  四季小屋")
        self.resize(980,650)
        self.setStyleSheet("QDialog{background:#f8f3e7} QWidget{color:#284b41;font:10pt 'Microsoft YaHei'} QPushButton,QComboBox{border:1px solid #c4d1bd;border-radius:7px;padding:6px;background:#fffdf5} QPushButton:checked{background:#276353;color:white} QPushButton:hover{border:1px solid #468675}")
        box=QVBoxLayout(self)
        row=QHBoxLayout();box.addLayout(row)
        self.who=QComboBox()
        for k,n in NAMES.items():self.who.addItem(n,k)
        self.who.setCurrentIndex(self.who.findData(pet.touch.skin))
        row.addWidget(self.who)
        self.season=QComboBox();self.season.addItems(SEASONS)
        self.season.setCurrentIndex(pet.config.get("season",0))
        row.addWidget(self.season)
        self.status=QLabel();row.addWidget(self.status,1)
        self.all,self.auto,self.night=[QPushButton(n) for n in ("三人同住","自主生活","夜灯")]
        for b in (self.all,self.auto,self.night):
            b.setCheckable(True);row.addWidget(b)
        self.all.setChecked(bool(pet.config.get("ensemble",False)));self.auto.setChecked(True)
        self.night.setChecked(not 6<=time.localtime().tm_hour<19)
        self.house=House(self,pet);box.addWidget(self.house,1)
        self.season.currentIndexChanged.connect(self.house.change_season)
        self.season.activated.connect(self.save_season)
        bar=QHBoxLayout();box.addLayout(bar)
        bar.addWidget(QLabel("选角色，点家具"))
        for z in ZONES:
            b=QPushButton(z+" · "+VERBS[z]);bar.addWidget(b)
            b.clicked.connect(lambda checked=False,place=z:self.house.go(self.who.currentData(),place))
    def save_season(self,i):
        self.house.pet.config["season"]=i
        from oc import save_json,CONFIG_FILE
        save_json(CONFIG_FILE,self.house.pet.config)
    def showEvent(self,e):
        self.house.live()
        self.house.clock.start(45)
        super().showEvent(e)
    def hideEvent(self,e):
        self.house.clock.stop()
        super().hideEvent(e)

