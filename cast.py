"""三位角色共用状态机。原画按格加载，配色只处理服装色相。"""
from sprite import *
from PyQt5.QtGui import QImage
import numpy as np
NAMES={"classic":"小芽","forest":"森林学者","yu":"屿川"}
DYES=["原画","莓果红","远山蓝","暮光紫","琥珀金","薄荷青"]
def pixels(im):
    ptr=im.bits()
    ptr.setsize(im.byteCount())
    return np.frombuffer(ptr,np.uint8).reshape(im.height(),im.width(),4)
def atlas(name,cols,rows):
    im=QImage(str(ROOT/name)).convertToFormat(QImage.Format_RGBA8888)
    if im.isNull():return []
    a=pixels(im)
    a[:,:,3][a[:,:,3]<90]=0
    w,h=im.width()//cols,im.height()//rows
    if name=="ledge.png":
        return [QPixmap.fromImage(im.copy(i*w,top,w,bottom-top)) for top,bottom in ((0,438),(438,1024)) for i in range(3)]
    return [QPixmap.fromImage(im.copy(i%cols*w+2,i//cols*h+1,w-4,h-2)) for i in range(cols*rows)]
def tint(frame,dye,skin):
    if not dye or dye>=len(DYES):return frame
    im=frame.toImage().convertToFormat(QImage.Format_RGBA8888)
    a=pixels(im)
    r,g,b=a[:,:,:3].astype(np.int16).transpose(2,0,1)
    mask=((b>r+2)&(b>g)) if skin=="yu" else ((g>r-5)&(g>b+3))
    mask&=a[:,:,3]>40
    tone=np.array([(1,1,1),(1.48,.72,.85),(.65,1.04,1.55),(1.25,.78,1.6),(1.45,1.06,.48),(.54,1.33,1.22)][dye])
    light=(r[mask]+2*g[mask]+b[mask])/4
    a[mask,:3]=np.clip(light[:,None]*tone,0,255)
    return QPixmap.fromImage(im)

class Cast:
    def __init__(self):
        self.yu=atlas("yuchuan.png",4,3)
        self.ledge=atlas("ledge.png",3,2)
    def frame(self,skin,t,act,phase,direction,age,blink=0,mouth=0):
        step=int(phase*2)%4
        if skin=="yu":
            idx={"挥手":1,"思考":2,"歪头":2,"欢呼":3,"跳跃":3,"笑眼":1,"鼓腮":2,"眨单眼":1,
                 "走路":4+step,"窗沿":8,"睡觉":9,"攀爬":10+int(t*5)%2,"读书":8,"翻阅":8,
                 "提起":3,"腾空":3,"落地":8,"撒娇":1,"害羞":2,"律动":1,"摇尾":1}.get(act,0)
            pix=self.yu[idx]
        elif self.ledge:
            pix=self.ledge[(3 if skin=="forest" else 0)+(1+int(t*5)%2 if act=="攀爬" else 0)]
        else:return None
        canvas=QPixmap(220,260)
        canvas.fill(Qt.transparent)
        p=QPainter(canvas)
        p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
        jump=abs(sin(age*4)) if act in ("跳跃","欢呼") else 0
        travel=act in ("走路","攀爬")
        p.translate(110,254-22*jump-(4*abs(sin(t*8)) if travel else 0))
        p.scale(direction if travel else 1,1+.009*sin(3*t))
        sway={"律动":5,"摇尾":4,"提起":6,"腾空":8,"挥手":2,"歪头":2,"窗沿":1.2}.get(act,.65)
        p.rotate(sway*sin(t*(5 if sway>1 else 2)))
        h=234 if jump or act in ("跳跃","欢呼") else 255
        w=min(244,h*pix.width()/pix.height())
        if skin=="yu" and act=="待机":
            # 原画从领口分层，颈部保留少量交叠。
            y=h*.165
            src=pix.height()*.165
            p.drawPixmap(R(-w/2,-h+y-1,w,h-y+1),pix,R(0,src-1,pix.width(),pix.height()-src+1))
            p.save();p.translate(0,-h+y);p.rotate(2.5*sin(t*1.35))
            p.drawPixmap(R(-w/2,-y,w,y+1),pix,R(0,0,pix.width(),src+1))
            p.restore()
        else:p.drawPixmap(R(-w/2,-h,w,h),pix,R(pix.rect()))
        if act in ("撒娇","害羞","欢呼","笑眼","眨单眼"):heart(p,52,-190-28*(t%1),7)
        if act=="睡觉":
            p.setPen(C("#4f928e"))
            p.drawText(P(60,-130-36*(t%1)),"Z z")
        if skin=="yu" and idx==0:
            if mouth>.1:
                p.setPen(Qt.NoPen);p.setBrush(C("#923c34"))
                p.drawEllipse(P(7,-213),3,2*mouth)
            if blink>.55:
                stroke(p,C("#55382e"),1.5)
                for x in (1,12):p.drawLine(P(x-3,-224),P(x+3,-224))
        p.end()
        return canvas

