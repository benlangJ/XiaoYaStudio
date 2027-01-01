"""完整坐姿的两套逐帧画稿。以原画中坐骨的坐标对齐窗沿，避免脚摆动时人物上下跳。"""
from functools import lru_cache
from math import sin,pi
from PyQt5.QtCore import Qt,QRectF,QPointF
from PyQt5.QtGui import QImage,QPainter,QPixmap,QTransform,QColor
import numpy as np
import body,doll,frames40
ORDER=("classic","forest","yu")
CUTS=(0,261,494,766,1017,1282,1536)
# 每行四格，分别是小芽、学者、屿川的正面与侧面。
HIPS=(
 ((170,202),(398,201),(628,197),(857,200)),
 ((153,437),(383,436),(620,431),(850,433)),
 ((155,684),(383,679),(623,677),(861,680)),
 ((140,934),(372,931),(612,925),(851,929)),
 ((156,1201),(386,1199),(624,1194),(864,1198)),
 ((133,1461),(360,1458),(602,1462),(842,1460)))
CALM=(
 ((158,202),(396,200),(629,201),(867,200)),
 ((140,437),(376,437),(614,437),(854,435)),
 ((153,682),(381,680),(623,682),(860,681)),
 ((138,931),(370,932),(610,930),(850,931)),
 ((150,1200),(379,1196),(622,1199),(855,1199)),
 ((125,1459),(353,1457),(590,1457),(837,1459)))
# 新画的静坐循环与抬手循环分开排帧，眨眼只短暂停留。
BEATS=((.48,0),(.3,1),(.18,0),(.14,2),(.36,3),(.28,0),(.45,4),(.48,5),
       (.25,4),(.42,6),(.27,4),(.45,7),(.26,4))
def index(t):
    z=t%sum(n for n,i in BEATS)
    for n,i in BEATS:
        if z<n:return i
        z-=n
    return 0

@lru_cache(3)
def atlas(name):
    im=QImage(str(body.ROOT/(name+".png"))).convertToFormat(QImage.Format_RGBA8888)
    if im.isNull():raise FileNotFoundError(name)
    a=doll.array(im)[:,:,3]
    # 压低半透明底雾，保留头发、尾巴、鞋带的边缘。
    a[:]=np.interp(a,[0,49,110,205,255],[0,0,68,205,255]).astype(np.uint8)
    return im

@lru_cache(72)
def tile(name,l,t,r,b):
    im=atlas(name).copy(l,t,r-l,b-t)
    a=doll.array(im)[:,:,3]
    # 图集底部两行间隔很窄，按透明间隔清除来自相邻格的少量边角。
    ys=np.flatnonzero((a>90).sum(axis=1)>3)
    xs=np.flatnonzero((a>90).sum(axis=0)>3)
    left=max(0,int(xs.min())-2);top=max(0,int(ys.min())-2)
    im=im.copy(left,top,min(im.width(),int(xs.max())+3)-left,min(im.height(),int(ys.max())+3)-top)
    return QPixmap.fromImage(im),l+left,t+top

def seat(k,side,t,custom,d=1,scale=1,frame=None):
    row=ORDER.index(k)*2+int(side)
    n=index(t) if frame is None else frame
    j=n%4
    ax,ay=(CALM if n<4 else HIPS)[row][j]
    edges=(0,266,526,749,1024)
    if row==3:edges=(0,265,528,749,1024)
    pix,x,y=tile("quiet41" if n<4 else "seat41",edges[j],CUTS[row],edges[j+1],CUTS[row+1])
    ratio=(.83,.85,.77,.79,.776,.79)[row]
    left=110+(x-ax)*ratio-(13 if row in (3,5) else 0);top=166+(y-ay)*ratio
    w=pix.width()*ratio;h=pix.height()*ratio
    left=min(218-w,max(2,left))
    out=QPixmap(220,260);out.fill(Qt.transparent)
    p=QPainter(out);p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.translate(110,0);p.scale(scale,scale);p.translate(-110,0)
    if side and d<0:p.translate(220,0);p.scale(-1,1)
    p.drawPixmap(QRectF(left,top,w,h),pix,QRectF(pix.rect()))
    parts=frames40.anchors(k,22,110,top,h)
    small=k=="classic"
    head=92 if small else 46
    cx=left+(ax-x)*ratio+(8 if side else 0)
    parts["头"]=body.rect(cx,top+.5*head,head*.95,head)
    parts["头发"]=body.rect(cx,top+.31*head,head*.82,head*.48)
    parts["脸"]=body.rect(cx+(.22*head if side else 0),top+.69*head,head*.6,head*.44)
    parts["胸部"]=body.rect(110,top+head+17,37,32)
    parts["腰"]=body.rect(110,140,38,18)
    parts["胯"]=body.rect(110,158,45,17)
    parts["尾巴"]=body.rect(67,146,32,34)
    for label,s in (("左",-1),("右",1)):
        parts[label+"耳"]=body.rect(cx+s*.37*head,top+head*(.55 if k=="yu" else .26),15,16)
        parts[label+"手"]=body.rect(110+(28 if side else s*10),143,14,14)
        if n==5 and s==1:parts[label+"手"]=body.rect(155,top+head+15,15,15)
    accessories(p,parts,custom,k)
    p.end()
    trans=QTransform()
    if side and d<0:trans.translate(220,0);trans.scale(-1,1)
    return out,body.mapping(parts,trans,k)

def accessories(p,parts,custom,k):
    for key,detail in (custom or {}).items():
        if key not in parts or (key=="尾巴" and k=="yu"):continue
        item=detail.get("配件",{})
        if not item:continue
        pin=item.get("pin")
        img=body.atlas("pins")[pin] if isinstance(pin,int) and 0<=pin<16 else body.texture(item.get("file",""))
        if img.isNull():continue
        x,y,w,h,a=parts[key]
        s=min(36,max(w,h))/max(img.width(),img.height())
        body.draw(p,img,(x,y,s*img.width(),s*img.height(),a),item.get("flip",False),item)

ART={"睡觉":1,"泡泡浴":2,"运动":3,"喝茶":4,"跳绳":5}
def daily(k,act,t,custom):
    i=ORDER.index(k);j=ART[act]
    phase=(t*1.15)%1
    if act=="运动":
        if phase<.28:return frames40.paint(k,0,1,t,custom)
        if phase<.47 or phase>.82:return frames40.paint(k,18,1,t,custom)
    xs=(0,251,543,809,1078,1335,1619)
    ys=(0,326,648 if j==5 else 641,971)
    pix,x,y=tile("art41",xs[j],ys[i],xs[j+1],ys[i+1])
    factor=min(209/pix.width(),(0,149,195,184,246,223)[j]/pix.height())
    w,h=pix.width()*factor,pix.height()*factor
    up=21*abs(sin(6*t)) if j==5 else 1.6*(1+sin(t*2))
    top=251-h-up
    out=QPixmap(220,260);out.fill(Qt.transparent);p=QPainter(out)
    p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
    p.drawPixmap(QRectF(110-w/2,top,w,h),pix,QRectF(pix.rect()))
    for n in range(4):
        a=(t*.39+n*.25)%1
        p.setOpacity(sin(a*pi))
        if j==1:
            p.setPen(QColor("#659f95"));p.drawText(QPointF(104+66*a,top+12-48*a),"z" if n else "Z")
        if j==2:
            p.setPen(QColor("#92cddd"));p.setBrush(QColor(173,234,251,60))
            p.drawEllipse(QPointF(110+(w*.36+sin(a*6)*7)*(-1 if n%2 else 1),top+h*(.53-.55*a)),4+4*a,4+4*a)
        if j==4:
            p.setPen(QColor("#bdbdbd"));p.drawLine(QPointF(124+4*sin(a*6),top+h*.35-a*23),QPointF(125+4*sin(a*6),top+h*.35-5-a*23))
    p.setOpacity(1)
    parts=frames40.anchors(k,17 if j==3 else 0,110,top,h)
    if j in (4,5):accessories(p,parts,custom,k)
    p.end()
    return out,body.mapping(parts,QTransform(),k)
