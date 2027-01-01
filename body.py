"""所有移动部件用同一组局部坐标。画面与部位图在同一帧里生成。"""
from math import atan2,degrees,hypot,sin
from pathlib import Path
from functools import lru_cache
from PyQt5.QtCore import Qt,QRectF as R,QPointF as P
from PyQt5.QtGui import QImage,QPixmap,QPainter,QColor as C,QTransform
import numpy as np
ROOT=Path(__file__).resolve().parent
PARTS=["头","头发","脸","左耳","右耳","胸部","腰","胯","尾巴"]+[d+b for b in ("肩膀","上臂","前臂","手","大腿","膝盖","小腿","脚") for d in ("左","右")]
LAYERS=["部件","衣物","配件"]
# 左右按画面方向命名，镜像后仍跟随原来的关节。
def legacy(name):
    for key,old in [("耳","耳朵"),("头","头顶"),("脸","脸颊"),("手","手掌"),("脚","鞋子"),("尾巴","尾巴")]:
        if key in name:return old
    return "衣袖"

@lru_cache(maxsize=12)
def atlas(kind):
    img=QImage(str(ROOT/(kind+"34.png"))).convertToFormat(QImage.Format_RGBA8888)
    if img.isNull():raise FileNotFoundError(kind)
    buf=img.bits();buf.setsize(img.byteCount())
    data=np.frombuffer(buf,np.uint8).reshape(img.height(),img.width(),4)
    if kind=="arms":
        light=data[:,:,:3].min(axis=2).astype(float)
        data[:,:,3]=np.minimum(data[:,:,3],np.clip((244-light)*12,0,255))
    data[:,:,3][data[:,:,3]<65]=0
    bounds={"arms":([0,112,207,304,400,510],[0,102,204]),
            "coats":([0,111,207,306,402,510],[0,126,255]),
            "pins":([0,129,255,383,510],[0,129,253,372,510])}
    xs,ys=bounds[kind]
    xs=[round(x*img.width()/xs[-1]) for x in xs]
    ys=[round(y*img.height()/ys[-1]) for y in ys]
    frames=[]
    for top,bottom in zip(ys,ys[1:]):
        for left,right in zip(xs,xs[1:]):
            block=data[top:bottom,left:right,3]>120
            yy,xx=np.where(block)
            if not len(xx):raise ValueError("贴图空白")
            frames.append(QPixmap.fromImage(img.copy(int(left+xx.min()),int(top+yy.min()),int(np.ptp(xx))+1,int(np.ptp(yy))+1)))
    return frames

@lru_cache(maxsize=96)
def texture(name):
    if Path(name).name!=name or not name.lower().endswith(".png"):return QPixmap()
    return QPixmap(str(ROOT/"部件贴图"/name))

def rect(x,y,w,h,angle=0):return (x,y,w,h,angle)
def bone(a,b,w,extra=6):
    x,y=a;u,v=b
    return ((x+u)/2,(y+v)/2,w,hypot(u-x,v-y)+extra,-degrees(atan2(u-x,v-y)))
def skeleton(skin,act,t,phase,rig):
    small=skin=="classic"
    sit=act in ("窗沿","读书","翻阅","睡觉","落地")
    climb=act=="攀爬"
    stride=sin(phase*2.3) if act=="走路" else sin(t*8) if climb else 0
    n=84 if small else 47
    hip=161 if small else 143
    cx=110 if rig else {"classic":101,"forest":105,"yu":117}[skin]
    hh=72 if small else 43
    if not rig and sit:n=102 if small else 82
    if not rig and climb:n=69;cx=105
    if not rig and act=="睡觉":n=157
    if not rig and act in ("跳跃","欢呼"):n+=12
    w=74 if small else (44 if skin=="forest" else 35)
    waist=(n+hip)*.5+4
    parts={"尾巴":rect(158,120,56,76,-16),"头":rect(cx,n-hh*.5,w,hh),
      "头发":rect(cx,n-hh*.71,w,hh*.56),"脸":rect(cx,n-hh*.29,w*.60,hh*.48),
      "胸部":rect(110,n+(waist-n)*.5,54,waist-n+3),"腰":rect(110,waist+8,52,19),
      "胯":rect(110,waist+18+(hip-waist-10)/2,64,hip-waist-7)}
    for d,side in [("左",-1),("右",1)]:
        parts[d+"耳"]=rect(cx+side*w*.39,n-hh*(.41 if skin=="yu" else .76),w*.23,hh*.32,side*13)
        sh=(110+side*22,n+9);el=(110+side*32+stride*side*6,n+34)
        hand=(110+side*36+stride*side*17,n+65)
        if not rig and side<0 and skin!="yu" and act in ("待机","挥手","说话","眨单眼","歪头","笑眼"):
            hand=(67,n-3);el=(73,n+22)
        if act in ("欢呼","跳跃","提起","腾空") or (act in ("挥手","撒娇") and side<0):
            el=(110+side*40,n+7);hand=(110+side*(48+8*sin(8*t)),n-20+5*sin(8*t))
        if climb:el=(110+side*27,n+25);hand=(151,n+8+side*39*stride)
        if act in ("读书","翻阅","害羞","睡觉"):hand=(110+side*15,n+33)
        parts[d+"肩膀"]=rect(*sh,21,18)
        parts[d+"上臂"]=bone(sh,el,20)
        parts[d+"前臂"]=bone(el,hand,18)
        parts[d+"手"]=rect(*hand,17,19)
        knee=(110+side*13+side*stride*17+(20 if climb else 0),hip+(17 if sit else 38)-max(0,stride*side)*19)
        foot=(110+side*14+side*stride*32,(211+side*6*sin(3*t) if sit else 238)-max(0,stride*side)*(38 if climb else 13))
        parts[d+"大腿"]=bone((110+side*13,hip-7),knee,25)
        parts[d+"膝盖"]=rect(*knee,20,18)
        parts[d+"小腿"]=bone(knee,foot,19)
        parts[d+"脚"]=rect(*foot,26,23)
    return parts

def draw(p,img,box,mirror=False,params=None):
    if img.isNull():return
    x,y,w,h,ang=box
    p.save();p.translate(x,y);p.rotate(ang)
    if params:
        p.translate(params.get("x",0),params.get("y",0))
        p.rotate(params.get("angle",0))
        w*=params.get("width",100)/100;h*=params.get("height",100)/100
    if mirror:p.scale(-1,1)
    p.drawPixmap(R(-w/2,-h/2,w,h),img,R(img.rect()))
    p.restore()

def mapping(parts,trans,skin):
    from interaction import COLORS,ZONES
    im=QImage(220,260,QImage.Format_ARGB32)
    im.fill(Qt.transparent)
    q=QPainter(im);q.setPen(Qt.NoPen);q.setTransform(trans)
    for part in ["尾巴","左大腿","右大腿","左小腿","右小腿","胸部","腰","胯","左脚","右脚","左膝盖","右膝盖","左上臂","右上臂","左前臂","右前臂","左肩膀","右肩膀","头","头发","脸","左耳","右耳","左手","右手"]:
        if part=="尾巴" and skin=="yu":continue
        x,y,w,h,angle=parts[part]
        q.save();q.translate(x,y);q.rotate(angle)
        q.setBrush(C(COLORS[ZONES.index(part)]))
        q.drawRoundedRect(R(-w*.55,-h*.55,w*1.1,h*1.1),3,3)
        q.restore()
    q.end()
    return im

