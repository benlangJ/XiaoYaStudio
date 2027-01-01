"""成年森林学者外观。分离手臂和尾巴，脸部根据打字节奏绘制。"""
from sprite import *
from PyQt5.QtGui import QImage
import numpy as np

def sheet(index):
    im=QImage(str(ROOT/f"forest{index}.png")).convertToFormat(QImage.Format_RGBA8888)
    if im.isNull():return []
    buf=im.bits()
    buf.setsize(im.byteCount())
    pixels=np.frombuffer(buf,np.uint8).reshape(im.height(),im.width(),4)
    if index:
        light=pixels[:,:,:3].min(axis=2)
        pixels[:,:,3]=np.minimum(pixels[:,:,3],np.clip((245-light.astype(float))*10,0,255))
    w,h=im.width()//3,im.height()//2
    return [QPixmap.fromImage(im.copy(i%3*w+4,i//3*h+5,w-8,h-10)) for i in range(6)]


class Forest:
    def __init__(self):
        self.walk=sheet(0)
        self.poses=sheet(1)
        self.speed=0
        original=QPixmap(str(ROOT/"forest.png"))
        left=polygon((120,160),(310,160),(320,290),(280,342),(222,376),(135,340))
        tail=polygon((698,728),(746,680),(742,438),(1024,420),(1024,975),(756,961),(686,873),(665,788))
        full=Path2()
        full.addRect(0,0,1024,1536)
        self.parts=[]
        for path in [tail,full.subtracted(left.united(tail)),left]:
            pix=QPixmap(512,768)
            pix.fill(Qt.transparent)
            p=QPainter(pix)
            p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
            p.scale(.5,.5)
            p.setClipPath(path)
            p.drawPixmap(0,0,original)
            p.end()
            self.parts.append(pix)

    def frame(self,t,style,emotion,blink,mouth,phase,direction,bond,age):
        out=QPixmap(220,260)
        out.fill(Qt.transparent)
        p=QPainter(out)
        p.setRenderHints(QPainter.SmoothPixmapTransform|QPainter.Antialiasing)
        pose={"读书":0,"翻阅":0,"欢呼":1,"跳跃":1,"害羞":2,"落地":3,"腾空":4,"睡觉":5}.get(style)
        if style=="走路" and self.walk:
            step=phase*2.25
            frame=self.walk[int(step)%6]
            p.translate(110,263-3*abs(sin(step*pi/3)))
            p.scale(direction,1)
            p.rotate(1.3*sin(step*pi/3))
            p.drawPixmap(R(-85,-255,170,255),frame,R(frame.rect()))
            p.end()
            return out
        if pose is not None and self.poses:
            frame=self.poses[pose]
            p.save()
            breath=sin(t*(1.75 if pose==5 else 3))
            y,rot,scale=263,0,1
            if pose==0:
                rot=1.8*sin(age*3)
                if style=="翻阅":rot+=3*sin(age*7)*sin(age*2)
            elif pose==1:
                jump=abs(sin(age*(4.5 if style=="跳跃" else 3.6)))
                scale=.9
                y-=24*jump
                rot=4*sin(age*3)
            elif pose==2:rot=2.6*sin(age*4)
            elif pose==3:
                y-=7*sin(min(1,age/.56)*pi)
                scale=1-.07*sin(min(1,age/.56)*pi)
            elif pose==4:
                y=244
                scale=.92
                rot=14*sin(t*6)-self.speed*.55
            elif pose==5:rot=1.1*breath
            p.translate(110,y-122*scale)
            p.rotate(rot)
            p.scale(scale,scale*(1+.016*breath))
            p.drawPixmap(R(-84,-128,168,250),frame,R(frame.rect()))
            if style=="翻阅":
                u=(age*1.25)%1
                p.setPen(QPen(C("#96704b"),1))
                p.setBrush(C("#fff2cc"))
                p.drawPolygon(QPolygonF([P(109-110,-19),P(-1+26*cos(pi*u),-26-9*sin(pi*u)),P(-1+26*cos(pi*u),-5-9*sin(pi*u)),P(-1,2)]))
            p.restore()
            if pose==5:
                stroke(p,C("#68a8ad"),2)
                for i in range(3):
                    u=(t*.55+i/3)%1
                    p.drawText(P(154+8*sin(u*6),85-u*64),"z" if i else "Z")
            if pose in (1,2):
                for i in range(1+(bond>=30)+(bond>=75)):
                    heart(p,154+14*i,62-40*((t+i*.28)%1),6)
            p.end()
            return out
        p.save()
        p.translate(110,258)
        p.scale(1/6,1/6)
        p.translate(-512,-1536)
        if style=="鼓腮":p.translate(10*sin(age*18)*max(0,1-age),0)
        angle={"歪头":3,"思考":2,"害羞":-2,"提起":3*sin(6*t),"律动":3*sin(5*t),"睡觉":3,"读书":2}.get(style,0)
        angle+=.75*sin(t*1.75)+(.9*sin(age*5) if style=="歪头" else 0)
        hinge(p,486,1390,angle)
        p.translate(0,1460)
        p.scale(1,1+.005*sin(2.7*t))
        p.translate(0,-1460)
        p.translate(0,-6*(1+sin(2.7*t)))
        for i,pix in enumerate(self.parts):
            p.save()
            if i==0:hinge(p,730,804,(14 if style=="摇尾" else 5)*sin(t*(6 if style=="摇尾" else 2.6)))
            if i==2:hinge(p,250,345,16*sin(9*t) if style in ("挥手","欢呼","撒娇","律动") else 2*sin(t*3))
            p.drawPixmap(R(0,0,1024,1536),pix,R(pix.rect()))
            p.restore()
        for i,(x,y) in enumerate(((453,160),(521,154))):
            if blink>.4 or style in ("笑眼","睡觉","害羞") or style=="眨单眼" and i==0:
                p.setPen(Qt.NoPen)
                p.setBrush(C("#ffdab5"))
                p.drawEllipse(P(x,y),24,14)
                stroke(p,INK,5)
                arc=Path2(P(x-19,y))
                arc.quadTo(x,y+12,x+19,y-2)
                p.setBrush(Qt.NoBrush)
                p.drawPath(arc)
            if style in ("害羞","撒娇") or emotion in ("害羞","欢喜"):
                glow(p,x,y+17,24,"#caee8068")
        if mouth>.15:
            stroke(p,INK,3)
            p.setBrush(C("#a94942"))
            p.drawEllipse(P(491,202),14,10*mouth)
        p.restore()
        if style in ("撒娇","笑眼","眨单眼","害羞","欢呼"):
            for i in range(1+(bond>=30)+(bond>=75)):
                heart(p,132+i*15,49-25*((t+i*.3)%1),6)
        p.end()
        return out

