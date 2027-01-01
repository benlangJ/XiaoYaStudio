"""骨长使用桌宠的逻辑像素。身体、头和四肢分别插值，手指跟随道具局部坐标。"""
from math import sin,cos,hypot,atan2,pi
from dataclasses import dataclass
from functools import lru_cache
from PyQt5.QtCore import QPointF as P,QRectF as R
from PyQt5.QtGui import QPixmap,QImage,QTransform,QPolygonF
import doll

@dataclass(frozen=True)
class Build:
    hip:float
    spine:float
    head:float
    chest:float
    shoulder:float
    arm:float
    fore:float
    thigh:float
    shin:float
    sleeve:float
    leg:float
    hand:float
    shoe:float

BUILD={"classic":Build(142,47,69,33,15,25,23,50,51,15,22,13,23),
       "forest":Build(124,70,43,32,18,35,32,59,60,15,23,16,27),
       "yu":Build(122,75,39,39,23,38,34,61,60,18,25,18,29)}
def ease(x):
    x=min(1,max(0,x))
    return x*x*(3-2*x)
def mix(a,b,f):return a+(b-a)*f
def lerp(a,b,f):return mix(a[0],b[0],f),mix(a[1],b[1],f)
def joint(a,c,L,M,side):
    dx,dy=c[0]-a[0],c[1]-a[1]
    r=max(.1,hypot(dx,dy))
    u=(r*r+L*L-M*M)/(2*r)
    v=side*max(0,L*L-u*u)**.5
    return a[0]+(dx*u+dy*v)/r,a[1]+(dy*u-dx*v)/r

@lru_cache(9)
def turn(i):
    im=QImage(str(doll.ROOT/"turn39.png")).convertToFormat(QImage.Format_RGBA8888)
    n,m=divmod(i,3)
    a=doll.array(im)[n*418:(n+1)*418,m*418:(m+1)*418]
    x,y,r,b=doll.bounds(a[:,:,3]>100)
    return QPixmap.fromImage(doll.image(a[y:b,x:r]))

def ribbon(p,tex,a,b,c,w0,w1,lo=0,hi=1):
    # 像素按到骨骼中心线的距离采样。外弯处按极角补间，内弯处取最近的骨段。
    import numpy as np
    src=_cloth_pixels(tex)
    pad=max(w0,w1)*.54+1
    x0,y0=min(a[0],b[0],c[0])-pad,min(a[1],b[1],c[1])-pad
    w,h=max(a[0],b[0],c[0])+pad-x0,max(a[1],b[1],c[1])+pad-y0
    scale=1.65 if p.device().devicePixelRatio()>1 else 1.14
    x=(np.arange(round(w*scale),dtype=np.float32)[None,:]+.5)/scale+x0-b[0]
    y=(np.arange(round(h*scale),dtype=np.float32)[:,None]+.5)/scale+y0-b[1]
    l=max(.01,hypot(b[0]-a[0],b[1]-a[1]))
    m=max(.01,hypot(c[0]-b[0],c[1]-b[1]))
    ax,ay=(b[0]-a[0])/l,(b[1]-a[1])/l
    cx,cy=(c[0]-b[0])/m,(c[1]-b[1])/m
    u=x*ax+y*ay;v=x*cx+y*cy
    s=x*ay-y*ax;r=x*cy-y*cx
    first=u+v<=0
    outer=(u>=0)&(v<=0)
    lateral=np.where(first,s,r)
    lateral[outer]=np.copysign(np.sqrt((x*x+y*y)[outer]),ax*cy-ay*cx)
    z=np.where(first,u,v)
    z[outer]=0
    t=(z+l)/(l+m)
    width=w0+(w1-w0)*t
    fx=.5+lateral/np.maximum(1,width)
    inside=(fx>=0)&(fx<1)&(t>=0)&(t<=1)
    out=np.zeros((*t.shape,4),np.uint8)
    out[inside]=src[((lo+(hi-lo)*t[inside])*(len(src)-1)).astype(int),(fx[inside]*(src.shape[1]-1)).astype(int)]
    p.drawImage(R(x0,y0,w,h),doll.image(out))

_pixels={}
def _cloth_pixels(tex):
    key=tex.cacheKey()
    if key not in _pixels:
        if len(_pixels)>48:_pixels.clear()
        im=tex.toImage().convertToFormat(QImage.Format_RGBA8888)
        _pixels[key]=doll.array(im).copy()
    return _pixels[key]
SIDE=("走路","攀爬","窗沿","桌边","浇水","卧床")
def target(act,d):
    return (d*(2 if act=="背面" else 1 if act in SIDE else 0),
            float(act in ("窗沿","桌边","卧床")),float(act=="攀爬"),float(act=="走路"),
            float(act=="桌边"),float(act=="浇水"),float(act=="卧床"))

class Transition:
    def __init__(self):
        self.dst=None
    def sample(self,act,d,now):
        goal=target(act,d)
        if self.dst is None:
            self.dst=self.src=goal;self.start=now;self.span=.001
        if abs(goal[0])==2 and self.dst[0]<0:goal=(-2,)+goal[1:]
        if goal!=self.dst:
            self.src=self.value(now);self.dst=goal;self.start=now
            self.span=max(.45*abs(goal[0]-self.src[0]),.74 if goal[1]!=self.src[1] else .39)
            if goal[6]!=self.src[6]:self.span=1.55
        return self.value(now)
    def value(self,now):
        f=(now-self.start)/self.span
        entering=self.dst[1]>self.src[1]
        leaving=self.dst[1]<self.src[1]
        turning=abs(self.src[0]-self.dst[0])>.5
        out=[]
        for i,(a,b) in enumerate(zip(self.src,self.dst)):
            start,end=0.,1.
            if i==0:
                if entering:end=.43
                if leaving:start=.55
            if i==1:
                start=.36 if entering and turning else .06
                end=.68 if self.dst[6] else .57 if leaving and turning else 1.
                if self.src[6]:start=.36;end=.85
            if i in (4,5):
                if b>a:start=.52 if turning else .23
                else:end=.47
            if i==6:
                if b>a:start=.46
                else:end=.5
            out.append(mix(a,b,ease((f-start)/(end-start))))
        return tuple(out)

def animate(track,skin,act,t,phase,direction,selected,custom,scale,frame,hit):
    from stride import walk
    from PyQt5.QtGui import QPainter
    state=track.sample(act,direction,t)
    if act not in SIDE and act!="背面" and max(abs(i) for i in state)<.001:
        track.front=frame
        return frame,hit
    if act not in SIDE and act!="背面":track.front=frame
    if act in SIDE and state==target(act,direction):return frame,hit
    pic,mask=walk(skin,phase,direction,selected,custom,scale,act,t,state)
    front=getattr(track,"front",None)
    if front is not None and abs(state[0])<.33:
        blend=ease(abs(state[0])/.33)
        painter=QPainter(pic)
        painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        from PyQt5.QtGui import QColor
        painter.fillRect(R(0,0,220,260),QColor(0,0,0,round(255*blend)))
        painter.setCompositionMode(QPainter.CompositionMode_Plus)
        painter.setOpacity(1-blend)
        painter.drawPixmap(R(0,0,220,260),front,R(front.rect()))
        painter.end()
    return pic,mask
