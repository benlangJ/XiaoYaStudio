"""小芽骨架。原画坐标 1024×1536，关节局部旋转，脚步相位来自桌面位移。"""
from math import sin, cos, pi
from pathlib import Path
from PyQt5.QtCore import Qt, QPointF as P, QRectF as R
from PyQt5.QtGui import (QColor as C, QPainter, QPainterPath as Path2,
                         QPen, QPixmap, QPolygonF, QRadialGradient)

ROOT=Path(__file__).resolve().parent
INK=C("#4b211d")

def polygon(*points):
    a=Path2()
    a.addPolygon(QPolygonF([P(*p) for p in points]))
    a.closeSubpath()
    return a

def hinge(p,x,y,angle):
    p.translate(x,y)
    p.rotate(angle)
    p.translate(-x,-y)

def stroke(p,color,width):
    p.setPen(QPen(color,width,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))

def glow(p,x,y,r,color):
    g=QRadialGradient(x,y,r)
    g.setColorAt(0,C(color))
    c=C(color)
    c.setAlpha(0)
    g.setColorAt(1,c)
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawEllipse(P(x,y),r,r)

def heart(p,x,y,size):
    p.save()
    p.translate(x,y)
    p.scale(size,size)
    shape=Path2(P(0,1))
    shape.cubicTo(-2,-.25,-.65,-1.6,0,-.65)
    shape.cubicTo(.65,-1.6,2,-.25,0,1)
    stroke(p,C("#fff4cd"),.12)
    p.setBrush(C("#f46b74"))
    p.drawPath(shape)
    p.restore()


class Sprite:
    def __init__(self):
        art=QPixmap(str(ROOT/"xiaoya.png"))
        track=QPixmap(str(ROOT/"walk.png"))
        self.steps=[track.copy(i%3*512,i//3*512,512,512) for i in range(6)]
        sheet=QPixmap(str(ROOT/"poses.png"))
        self.poses={"睡觉":QPixmap(str(ROOT/"sleep.png"))}
        for i,name in enumerate(["读书","欢呼","害羞","鼓腮"]):
            self.poses[name]=sheet.copy(i%2*627,i//2*627,627,627)
        # 每个部件在内存中只裁一次。原始 PNG 保持不变。
        tail=polygon((586,778),(630,790),(713,769),(713,700),(754,652),(643,442),(1000,407),
                     (1024,995),(728,988),(668,911))
        paw=polygon((130,330),(263,348),(282,373),(309,382),(303,421),(316,455),
                    (299,513),(276,545),(208,547),(158,517))
        left=polygon((248,1097),(310,1120),(328,1118),(344,1106),(353,1104),(375,1095),
                     (404,1105),(428,1109),(425,1130),(449,1190),(448,1536),(230,1536))
        right=polygon((451,1140),(474,1130),(492,1120),(506,1134),(542,1134),(558,1130),
                      (622,1150),(642,1536),(450,1536))
        full=Path2()
        full.addRect(0,0,1024,1536)
        self.parts={}
        for name,path in [("tail",tail),("paw",paw),("left",left),("right",right),
                          ("body",full.subtracted(tail.united(paw).united(left).united(right)))]:
            pix=QPixmap(512,768)
            pix.fill(Qt.transparent)
            painter=QPainter(pix)
            painter.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
            painter.scale(.5,.5)
            painter.setClipPath(path)
            painter.drawPixmap(0,0,art)
            painter.end()
            self.parts[name]=pix

    def part(self,p,name):
        p.drawPixmap(R(0,0,1024,1536),self.parts[name],R(0,0,512,768))

    def face(self,p,blink,mouth,emotion,style):
        blush=emotion in ("害羞","欢喜","撒娇") or style=="眨单眼"
        if blush:
            for x,y in [(422,362),(540,335)]:
                glow(p,x,y,41,"#bfff6e64")
        for i,(x,y) in enumerate([(409,330),(541,301)]):
            b=1 if (style=="眨单眼" and not i) or style=="笑眼" else blink
            if b<=0: continue
            p.save()
            p.translate(x,y)
            p.rotate(-12)
            # 上眼睑合下，最后一帧仅留弯曲的睫毛。
            path=Path2(P(-44,-9))
            path.cubicTo(-32,-42,23,-45,38,-9)
            path.lineTo(34,23)
            path.quadTo(0,44,-32,19)
            path.closeSubpath()
            p.save()
            p.setClipRect(R(-55,-45,110,82*b))
            p.fillPath(path,C("#ffe4c9"))
            p.restore()
            line=Path2(P(-37,12*b-14))
            curve=-24 if style in ("眨单眼","笑眼") or blush else 19
            line.quadTo(0,-40*(1-b)+curve*b,34,12*b-14)
            stroke(p,INK,8)
            p.setBrush(Qt.NoBrush)
            p.drawPath(line)
            p.restore()
        # 覆盖原画中固定的张嘴笑容，按打字节奏画下颌、口腔与舌头。
        glow(p,488,379,45,"#ffffe5ce")
        p.save()
        p.translate(491,379)
        p.rotate(-12)
        p.setPen(Qt.NoPen)
        p.setBrush(C("#ffe5cc"))
        p.drawEllipse(P(0,0),33,26)
        sad=emotion in ("心疼","委屈")
        stroke(p,INK,5)
        if mouth<.15:
            line=Path2(P(-19,-1))
            line.quadTo(0,-14 if sad else 16,19,-1)
            p.setBrush(Qt.NoBrush)
            p.drawPath(line)
        else:
            w=14+mouth*12
            h=mouth*33
            lip=Path2(P(-w,-h*.45))
            lip.quadTo(0,-h*.63,w,-h*.45)
            lip.cubicTo(w*.9,h,-w*.9,h,-w,-h*.45)
            p.setBrush(C("#8c3931"))
            p.drawPath(lip)
            p.setClipPath(lip)
            p.setPen(Qt.NoPen)
            p.setBrush(C("#ff9782"))
            p.drawEllipse(P(0,h*.48),w*.9,h*.5)
        p.restore()
        if emotion=="心疼":
            p.setPen(Qt.NoPen)
            p.setBrush(C("#a2dff7"))
            p.drawEllipse(P(564,333),7,11)

    def frame(self,t,style="待机",emotion="平静",blink=0,mouth=0,phase=0,direction=1,bond=0,age=0):
        canvas=QPixmap(220,260)
        canvas.fill(Qt.transparent)
        p=QPainter(canvas)
        p.setRenderHints(QPainter.SmoothPixmapTransform|QPainter.Antialiasing)
        try:
            wave=sin(t*3)
            if style=="落地":
                p.translate(110,255)
                p.scale(1+.06*sin(pi*min(age/.56,1)),1-.18*sin(pi*min(age/.56,1)))
                p.translate(-110,-255)
            if style=="腾空":
                p.translate(110,130)
                p.rotate(15*sin(t*7))
                p.scale(.9,.9)
                p.translate(-110,-130)
                style="提起"
            if style=="走路":
                # 每移动 20 个逻辑像素推进一帧。对齐六张原画的肩膀和地面。
                index=int(phase*2.25)%6
                p.translate(110,0)
                p.scale(direction,1)
                x=[-140,-128,-120,-140,-128,-120][index]
                p.drawPixmap(R(x,12-3*abs(sin(phase*pi/3)),244,244),self.steps[index],R(0,0,512,512))
                return canvas
            if style in self.poses:
                img=self.poses[style]
                height={"睡觉":205,"读书":226,"欢呼":228}.get(style,247)
                width=height*img.width()/img.height()
                jump=0
                if style=="欢呼":
                    f=(age*1.55)%1
                    jump=108*f*(1-f)
                if style=="鼓腮":
                    p.translate(3*sin(17*age)*max(0,1-age),0)
                p.drawPixmap(R((220-width)/2,258-height-jump-1.3*(1+wave),width,height),img,R(img.rect()))
                if style=="睡觉":
                    stroke(p,C("#518c89"),2)
                    for i in range(3):
                        y=103-18*i-3*sin(2*t+i)
                        x=175+8*i
                        p.drawPolyline(QPolygonF([P(x,y),P(x+8,y),P(x,y+8),P(x+8,y+8)]))
            else:
                drag=style=="提起"
                happy=emotion in ("欢喜","撒娇","害羞")
                p.save()
                p.translate(110,254)
                p.scale(.155,.155)
                p.translate(-512,-1536)
                for sign,name,x in [(-1,"left",384),(1,"right",510)]:
                    p.save()
                    if drag:
                        hinge(p,x,1130,sign*10*sin(t*7))
                    stroke(p,C("#ffdabd"),67)
                    p.drawLine(P(x,1040),P(x,1140))
                    self.part(p,name)
                    p.restore()
                p.translate(0,-4*wave)
                lean=0
                if style=="歪头": lean=4*sin(min(age*3,pi/2))
                if style=="律动": lean=6*sin(t*6)
                if style=="挥手": lean=2*sin(t*5)
                if drag: lean=4*sin(t*7)
                hinge(p,456,1050,lean)
                p.save()
                hinge(p,640,840,(6 if happy else 3)*sin(t*(5 if happy else 2.4)))
                self.part(p,"tail")
                p.restore()
                self.part(p,"body")
                # 前臂与手套关节下方的袖口衬底
                stroke(p,C("#efd3ae"),52)
                p.drawLine(P(237,502),P(237,553))
                p.save()
                gesture=style in ("挥手","撒娇","律动") or drag
                hinge(p,235,516,(-10+14*sin(10*t)) if gesture else 3*wave)
                self.part(p,"paw")
                p.restore()
                self.face(p,blink,mouth,emotion,style)
                p.restore()
            if style in ("害羞","撒娇","眨单眼","欢呼","笑眼") or emotion=="撒娇" and style=="待机":
                for i in range(1+(bond>=30)+(bond>=75)):
                    f=(t*.82+i*.37)%1
                    heart(p,32+i*13+5*sin(6*f),105-65*f,7*sin(pi*f)+.2)
            if style in ("思考","歪头"):
                for i in range(3):
                    p.setPen(Qt.NoPen)
                    p.setBrush(C("#e2aa44"))
                    p.drawEllipse(P(168+i*10,33-4*sin(t*6-i)),3,3)
        finally:
            p.end()
        return canvas

