import random
"""只读取外窗位置。窗口移动时跟随，最小化或关闭即脱离。"""
import math,time,os,random,struct,io,wave
import win32gui as gui,win32process
from PyQt5.QtCore import QPoint,QRect
from PyQt5.QtWidgets import QApplication
from PyQt5.QtMultimedia import QSoundEffect
from PyQt5.QtCore import QUrl
from pathlib import Path

class Impacts:
    def __init__(self,p):
        self.p=p
        self.last=0
        self.sounds=[]
        for i in range(3):
            f=Path(__file__).with_name(f"tap{i}.wav")
            s=QSoundEffect(p)
            s.setSource(QUrl.fromLocalFile(str(f)))
            self.sounds.append(s)
    def play(self,speed,wall=False):
        if speed<4 or time.monotonic()-self.last<.105 or not self.p.config.get("impact",True):return
        self.last=time.monotonic()
        s=self.sounds[2 if wall else int(speed>15)]
        s.setVolume(min(.48,.09+speed*.013))
        s.play()

def make_sounds():
    for i,freq in enumerate((235,146,385)):
        with wave.open(str(Path(__file__).with_name(f"tap{i}.wav")),"wb") as w:
            w.setparams((1,2,24000,0,"NONE","not compressed"))
            for n in range(4500):
                t=n/24000
                ph=2*math.pi*freq*(t+.006*(1-math.exp(-100*t)))
                x=math.exp(-29*t)*(1-math.exp(-1200*t))*(math.sin(ph)+.35*math.sin(ph*2.72))
                w.writeframesraw(struct.pack("<h",int(19500*x)))
if __name__=="__main__":make_sounds()

class Ledge:
    def __init__(self,p):
        self.pet=p
        self.front=False
        self.state=""
        self.window=None
        self.hold=None
        self.recent=None
        self.next=time.monotonic()+random.uniform(6,12)
        self.approaching=False
        self.scale=1
        self.side=1
    def rect(self,h):
        try:
            if not h or not gui.IsWindowVisible(h) or gui.IsIconic(h):return
            if win32process.GetWindowThreadProcessId(h)[1]==os.getpid():return
            if gui.GetClassName(h) in ("Progman","WorkerW","Shell_TrayWnd","#32768"):return
            l,t,r,b=gui.GetWindowRect(h)
            if r-l<90 or b-t<48:return
            return QRect(l,t,r-l,b-t)
        except Exception:return
    def stop(self):
        self.front=False
        self.state=""
        self.window=None
        self.hold=None
        self.approaching=False
        self.next=time.monotonic()+random.uniform(18,38)
    def bars(self,h,r):
        # 仅使用系统公开的横向控件边界。浏览器等自绘界面补充局部水平边缘。
        bars=[]
        def collect(c,_):
            if gui.IsWindowVisible(c):
                x,y,right,bottom=gui.GetWindowRect(c)
                if right-x>130 and 3<=bottom-y<=75 and r.contains(x,y):
                    bars.append(QRect(x,y,right-x,bottom-y))
            return len(bars)<30
        try:gui.EnumChildWindows(h,collect,None)
        except Exception:pass
        return bars

    def lines(self,area,near=None):
        if not self.pet.config.get("windows",False):return []
        import numpy as np
        from PyQt5.QtGui import QImage
        y=area.top()+85 if near is None else max(area.top(),near.y()-38)
        x=area.left() if near is None else max(area.left(),near.x()-280)
        w=area.width() if near is None else min(560,area.right()-x+1)
        h=area.height()-105 if near is None else min(77,area.bottom()-y+1)
        if w<140 or h<3:return []
        shot=self.pet.screen().grabWindow(0,x,y,w,h)
        if shot.isNull():return []
        im=shot.toImage().scaled(w,h).convertToFormat(QImage.Format_Grayscale8)
        bits=im.bits();bits.setsize(im.byteCount())
        rows=np.frombuffer(bits,np.uint8).reshape(h,im.bytesPerLine())[:,:w:5]
        edges=np.abs(np.diff(rows.astype(np.int16),axis=0))>30
        hits=[]
        for j in np.flatnonzero(edges.sum(axis=1)>30)[:160]:
            splits=np.flatnonzero(np.diff(np.r_[False,edges[j],False]))
            for a,b in zip(splits[::2],splits[1::2]):
                if b-a>=30:hits.append(QRect(int(x+5*a),int(y+j+1),int(5*(b-a)),2))
        return hits

    def snap(self,point,automatic=False):
        p=self.pet
        area=p.screen().availableGeometry()
        candidates=[]
        def offer(rect,h,mode,side,delta):
            if delta<=42:candidates.append((abs(delta),rect,h,mode,side))
        for side,edge in ((-1,area.left()),(1,area.right())):
            offer(area,None,"攀爬",side,abs(point.x()-edge))
        if abs(area.bottom()-point.y())<=22:offer(QRect(area.left(),area.bottom(),area.width(),1),None,"窗沿",1,0)
        for h in self.visible():
            r=self.rect(h)
            if not r or not area.intersects(r) or not r.adjusted(-45,-44,45,44).contains(point):continue
            if r.left()-15<=point.x()<=r.right()+15:
                offer(r,h,"窗沿",1,abs(point.y()-r.top()))
                for bar in self.bars(h,r): 
                    if bar.left()<=point.x()<=bar.right():offer(bar,h,"窗沿",1,abs(point.y()-bar.top()))
            if r.top()+16<=point.y()<=r.bottom()+20:
                for side,edge in ((1,r.left()),(-1,r.right())):offer(r,h,"攀爬",side,abs(point.x()-edge))
            if r.contains(point):break
        if not candidates:
            for bar in self.lines(area,point):
                if bar.left()-30<=point.x()<=bar.right()+30:offer(bar,None,"窗沿",1,abs(point.y()-bar.top()))
        if not candidates:return False
        _,r,h,mode,side=min(candidates,key=lambda c:c[0])
        return self.attach(r,h,mode,side,point,automatic)

    def attach(self,r,h,mode,side,point,auto=False):
        p=self.pet
        self.hold=QRect(r)
        self.window=h
        self.offset=QPoint()
        if h:
            parent=self.rect(h)
            if not parent:return False
            self.offset=r.topLeft()-parent.topLeft()
        self.side=side
        self.state=mode
        self.front=bool(random.getrandbits(1))
        self.started=time.monotonic()
        self.until=self.started+(random.uniform(15,28) if auto else 180)
        self.origin=p.pos()
        self.approach=.85 if auto else .12
        self.seat=point.x()-r.left()
        self.distance=max(0,point.y()-r.top()) if mode=="攀爬" else 0
        self.approaching=auto
        self.scale=1
        p.companion.target=None
        p.is_sleeping=False
        self.tick(self.started)
        return True

    def follow(self,now):
        p=self.pet
        r=QRect(self.hold)
        if self.window:
            parent=self.rect(self.window)
            if not parent:self.stop();return False
            r.moveTopLeft(parent.topLeft()+self.offset)
        if now>self.until or not p.config.get("animated",True):self.stop();return False
        area=p.screen().availableGeometry()
        age=now-self.started
        t=max(0,age-self.approach)
        d=max(0,self.distance-t*88)
        if self.state=="攀爬" and d<2:
            self.seat=65 if (self.side==1)==bool(self.window) else r.width()-65
            self.state="窗沿"
        self.approaching=age<self.approach and self.approach>.2
        if self.state=="窗沿":
            center=r.left()+max(12,min(self.seat,r.width()-12))
            self.scale=min(1,max(.48,(r.top()-area.top())/(166*getattr(p,"zoom",1))))
            y=r.top()-166*getattr(p,"zoom",1)*self.scale
        else:
            edge=(r.left() if self.side==1 else r.right()) if self.window else (r.right() if self.side==1 else r.left())
            center=edge-self.side*55*getattr(p,"zoom",1)
            y=r.top()+d-136*getattr(p,"zoom",1)+2*math.sin(t*12)
        x=center-p.width()//2
        ease=min(1,age/self.approach)
        pos=self.origin+(QPoint(round(x),round(y))-self.origin)*(ease*ease*(3-2*ease))
        if self.approaching:p.motion.step(pos.x()-p.x(),pos.y()-p.y())
        else:p.motion.direction=self.side
        p.move(max(area.left()-round(49*getattr(p,"zoom",1)),min(pos.x(),area.right()-p.width()+round(51*getattr(p,"zoom",1)))),max(area.top()-20,min(pos.y(),area.bottom()-round(165*getattr(p,"zoom",1)*self.scale))))
        p._update_bubble_position()
        return True

    def start(self,mode="攀爬",auto=False):
        p=self.pet
        if p.touch.falling or p.touch.active:return False
        self.hold=None
        area=p.screen().availableGeometry()
        owner=getattr(p,"owner",p)
        taken={(a.ledge.window,a.ledge.side) for a in [owner]+getattr(owner,"partners",[]) if a is not p and a.ledge.state}
        for h in dict.fromkeys([gui.GetForegroundWindow(),self.recent]+self.visible()):
            r=self.rect(h)
            if not r or not area.contains(r.center()) or r.top()-area.top()<90:continue
            choices=[d for d in (1,-1) if (h,d) not in taken]
            if not choices:continue
            scale=min(1.,(r.top()-area.top()-4)/(166*getattr(p,"zoom",1)))
            available=[d for d in choices if (r.left()-area.left() if d==1 else area.right()-r.right())>=p.width()/2+58*getattr(p,"zoom",1)*scale]
            if mode=="攀爬" and not available:continue
            self.side=min(available or choices,key=lambda d:abs(p.x()-(r.left() if d==1 else r.right())))
            self.window=h
            self.state=mode
            self.front=auto and bool(random.getrandbits(1))
            self.scale=scale
            self.origin=p.pos()
            self.started=time.monotonic()
            self.distance=max(0,min(r.height()-40,area.bottom()-r.top()-p.height()+166*getattr(p,"zoom",1)*scale,300)) if mode=="攀爬" else 0
            if mode=="攀爬" and self.distance<36:
                self.stop()
                continue
            self.approaching=True
            self.approach=min(2.2,.45+abs(r.center().x()-p.x())/700)
            self.until=self.started+self.approach+random.uniform(15,23)
            p.companion.target=None
            p.is_sleeping=False
            self.tick(self.started)
            return True
        if mode=="攀爬":
            side=1 if p.x()>area.center().x() else -1
            return self.attach(area,None,mode,side,area.center(),True)
        return self.attach(QRect(area.left(),area.bottom(),area.width(),1),None,mode,1,area.center(),True)

    def visible(self):
        items=[]
        gui.EnumWindows(lambda h,_:items.append(h) or True,None)
        return items

    def tick(self,now):
        p=self.pet
        if self.hold is not None and self.state:return self.follow(now)
        if not self.state:
            if now>=self.next and p.config.get("explore",True) and p.config["autonomy"] and p.config.get("animated",True) and time.time()-p.last_user_activity>7 and not p.underMouse() and not p.is_sleeping and not p.busy and not p.is_speaking and not p.input_edit.text() and not (QApplication.activePopupWidget() or QApplication.activeModalWidget()):
                self.next=now+random.uniform(6,10)
                if p.config.get("windows",False) and random.random()<.4:
                    area=p.screen().availableGeometry()
                    bars=[b for b in self.lines(area) if b.top()>area.top()+165 and not b.intersects(p.geometry())]
                    if bars:
                        bar=random.choice(bars)
                        return self.attach(bar,None,"窗沿",1,bar.center(),True)
                return self.start("攀爬",True) or self.start("窗沿",True)
            return False
        r=self.rect(self.window)
        area=p.screen().availableGeometry()
        if not r or r.top()<area.top()+86 or now>self.until or not p.config.get("animated",True):
            self.stop()
            return False
        self.scale=min(1.,(r.top()-area.top()-4)/(166*getattr(p,"zoom",1)))
        age=max(0,now-self.started)
        self.approaching=age<self.approach
        elapsed=max(0,age-self.approach)
        duration=self.distance/106
        progress=min(1,elapsed/max(.01,duration))
        if self.distance==0 or progress>=1:self.state="窗沿"
        # 每次抓住窗框再发力，攀爬节奏与换手同步。
        d=self.distance*(1-progress)+2.5*math.sin(elapsed*10*math.pi) if self.state=="攀爬" else 0
        side=self.side
        edge=r.left() if side==1 else r.right()
        x=edge-p.width()//2-side*56*getattr(p,"zoom",1)*self.scale
        y=r.top()-166*getattr(p,"zoom",1)*self.scale+d
        if self.state=="窗沿":
            u=min(1,max(0,elapsed-duration)/.65) if self.distance else 1
            x+=side*(min(115,r.width()*.28)+56*getattr(p,"zoom",1)*self.scale)*u*u*(3-2*u)
            y-=min(27,r.top()-area.top()-166*getattr(p,"zoom",1)*self.scale)*math.sin(math.pi*u)
        if self.approaching:
            u=age/self.approach
            ease=u*u*(3-2*u)
            x=self.origin.x()+(x-self.origin.x())*ease
            y=self.origin.y()+(y-self.origin.y())*ease-22*math.sin(math.pi*u)
            p.motion.step(x-p.x(),y-p.y())
        else:p.motion.direction=side
        p.move(max(area.left(),min(round(x),area.right()-p.width()+1)),max(area.top(),min(round(y),area.bottom()-p.height()+1)))
        p._update_bubble_position()
        return True
