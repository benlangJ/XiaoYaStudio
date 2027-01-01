"""角色图集、部位归属与关节。以原画像素为单位标定，不把人物拉伸成固定宽度。"""
from pathlib import Path
from functools import lru_cache
from math import sin,cos,pi
from PyQt5.QtCore import Qt,QRectF as R,QPointF as P
from PyQt5.QtGui import QImage,QPixmap,QPainter,QColor as C,QPen,QTransform
import numpy as np
from body import PARTS,LAYERS,texture,atlas,draw,rect
ROOT=Path(__file__).resolve().parent
# 各衣装的纵轴由鼻梁、领口和腰带共同确定，避免尾巴和披风使人偏心。
AXES={"forest":[239,610,982,1357,1727,239,610,982,1357,1727],
      "classic":[230,600,974,1353,1718,230,600,974,1353,1718],
      "yu":[260,629,1001,1370,1740,260,629,1001,1370,1740]}
STAND={"forest":(16,20,31,39,46,52,72,90),"yu":(14,18,30,38,46,54,73,91),
       "classic":(30,34,44,52,55,61,78,91)}
TAIL_ID=PARTS.index("尾巴")+1
def ident(k):return PARTS.index(k)+1

def array(im):
    p=im.bits();p.setsize(im.byteCount())
    return np.frombuffer(p,np.uint8).reshape(im.height(),im.width(),4)
def image(a):
    v=np.ascontiguousarray(a,dtype=np.uint8)
    return QImage(v.data,v.shape[1],v.shape[0],v.strides[0],QImage.Format_RGBA8888).copy()
@lru_cache(4)
def source(name):
    im=QImage(str(ROOT/(name+"35.png"))).convertToFormat(QImage.Format_RGBA8888)
    if im.isNull():raise ValueError("找不到立绘 "+name)
    return im

def cropped(skin,style):
    if style==11 and skin in ("forest","yu"):
        im=source("adultBase")
        left,right,axis=(0,655,311) if skin=="forest" else (655,1254,934)
        crop=im.copy(left,0,right-left,im.height())
        x=axis-left
    elif style==11:
        crop=QImage(str(ROOT/"classicBase36.png")).convertToFormat(QImage.Format_RGBA8888)
        x=511
    else:
        im=source(skin)
        i=style-1
        left=round(i%5*im.width()/5);right=round((i%5+1)*im.width()/5)
        mid=im.height()//2
        crop=im.copy(left,mid*(i//5),right-left,mid)
        x=AXES[skin][i]-left
    a=array(crop)
    # 去掉透明边缘中的微弱底噪。只对运行时加载的副本操作。
    a[:,:,3][a[:,:,3]<73]=0
    ys,xs=np.where(a[:,:,3]>130)
    top,bottom=int(ys.min()),int(ys.max())+1
    width=round((bottom-top)*.91)
    canvas=QImage(440,520,QImage.Format_RGBA8888);canvas.fill(Qt.transparent)
    q=QPainter(canvas);q.setRenderHint(QPainter.SmoothPixmapTransform)
    ht=475 if skin!="classic" else 454
    factor=ht/(bottom-top)
    q.drawImage(R(220-x*factor,503-ht,crop.width()*factor,ht),crop,R(0,top,crop.width(),bottom-top))
    q.end()
    return canvas

# 标定点依次为肩、肘、袖口、指尖。宽度由每一套服装轮廓决定。
def limbs(skin,s):
    if s==11 and skin=="classic":return (99,123,148,163),(15,22,34,39),8
    if s==11 and skin!="classic":
        return (60,94,123,148),(19,25,36,39) if skin=="forest" else (23,29,39,41),7
    if skin=="classic":
        return (96,126,145,164),(15,26,36,47),[0,10,10,7,9,10,13,10,7,10,9,9][s]
    if skin=="forest":
        return (61,95,122,144),(17,25,32,40),[0,9,8,7,9,8,12,10,7,10,9,7][s]
    return (57,95,129,150),(22,29,33,34),[0,9,9,7,8,7,11,8,7,10,8,7][s]

def cutline(skin,s):
    return {
       "classic":[0,178,207,219,192,151,193,205,171,212,207,177],
       "forest":[0,202,206,252,214,148,213,231,213,226,214,148],
       "yu":[0,148,202,231,192,140,201,204,146,227,212,145]}[skin][s]

def divide(skin,style,canvas):
    n=90 if skin=="classic" else 55 if skin=="forest" else 50
    if style==11:n={"classic":91,"forest":53,"yu":52}[skin]
    y,x=np.mgrid[0:520,0:440]/2.
    u=x-110
    ax=np.abs(u)
    sh,el,wr,tip=limbs(skin,style)[0]
    waist=132 if skin=="classic" else 103
    hip=waist+24
    knee=205 if skin=="classic" else 186
    labels=np.zeros((520,440),np.uint8)
    def setpart(k,where):labels[where]=ident(k)
    setpart("胸部",y<waist-10)
    setpart("腰",(y>=waist-10)&(y<waist+10))
    setpart("胯",y>=waist+10)
    if skin!="yu":setpart("尾巴",(u>39)&(y>n-12)&(y<tip+3))
    if style==11 and skin!="yu":
        # 尾巴根部也归到尾巴骨骼上，避免摆动时出现竖缝。
        setpart("尾巴",(u>25)&(y>n+2)&(y<tip+3))
    mid=(n+(25 if skin=="classic" else 14))*.5
    for d,side in [("左",-1),("右",1)]:
        half=side*u>=0
        setpart(d+"大腿",half&(y>hip))
        setpart(d+"膝盖",half&(y>=knee-7)&(y<knee+7))
        setpart(d+"小腿",half&(y>=knee+7))
        setpart(d+"脚",half&(y>=229))
    # 逐侧标定袖口，左侧为正面画面左边。为裙摆和手指保留不同的边界。
    wrist_points={
        "forest": [(69,142),(69,142),(75,143),(66,144),(68,143),(67,146),(67,145),(68,144),(66,143),(69,143),(72,148)],
        "classic":[(65,152),(65,153),(69,153),(63,150),(64,152),(65,152),(65,153),(64,152),(65,152),(65,153),(72,148)],
        "yu":[(78,145),(79,146),(80,145),(78,145),(79,144),(73,152),(78,145),(77,144),(78,145),(78,144),(69,150)]}
    for j,(side,d) in enumerate([(-1,"左"),(1,"右")]):
        end=wrist_points[skin][style-1][j]
        center=np.interp(y,[sh-3,el,wr,tip],[110+side*(16 if skin=="classic" else 22 if skin=="yu" else 17),110+side*(25 if skin!="yu" else 29),end-side*(5 if skin!="yu" else 0),end])
        spread=limbs(skin,style)[2]
        outside=np.interp(y,[sh-3,el,wr,tip],[9,spread+3,spread+3,8])
        inside=np.interp(y,[sh-3,el,wr-6,wr+1,tip],[5,spread-1,spread,6,5])
        rel=(x-center)*side
        arm=(rel<outside)&(rel>-inside)&(y>=sh-3)&(y<=tip+2)
        if skin=="yu":arm|=(y>wr-4)&(y<=tip+2)&(abs(x-end)<10)
        if skin=="classic" and style!=11:arm|=(y>wr-4)&(y<=tip+2)&(abs(x-end)<9)
        if skin=="forest" and style==1:arm|=(y>wr)&(y<=tip+1)&(abs(x-end)<7)
        if skin!="yu" and side>0:
            rgb=array(canvas)[:,:,:3].astype(int)
            fur=(rgb[:,:,1]>rgb[:,:,0]+3)&(rgb[:,:,1]>=rgb[:,:,2]-3)&(y>wr-2)&(x>138)
            arm&=~fur
        if skin!="yu" and style!=11:
            rgb=array(canvas)[:,:,:3].astype(int)
            # 裸露的手指与后面的深色裙摆、尾巴分开。
            region=(y>wr+2)&(y<=tip+3)&(abs(x-end)<13)
            warm=(rgb[:,:,0]>rgb[:,:,2]+18)&(rgb[:,:,0]>110)
            core=region&warm
            near=core.copy()
            for shift in (-3,-2,-1,1,2,3):
                near|=np.roll(core,shift,axis=1)|np.roll(core,shift,axis=0)
            arm[region]=(near & ((x-end)*side > (-7 if skin=="classic" else -8)))[region]
        if skin=="classic" and style==11:
            axis=np.interp(y,[99,111,123,139,148,163],[14,18,22,30,34,41])
            arm=(abs(u-side*axis)<np.interp(y,[99,114,123,148,163],[6,8,6,5,7]))&(y>=99)&(y<165)
            if side>0:
                rgb=array(canvas)[:,:,:3].astype(int)
                arm&=~((rgb[:,:,1]>rgb[:,:,0])&(y>126))
        setpart(d+"肩膀",arm&(y<sh+11))
        setpart(d+"上臂",arm&(y>=sh+11)&(y<el))
        setpart(d+"前臂",arm&(y>=el)&(y<wr))
        setpart(d+"手",arm&(y>=wr))
    head=(y<n)&(ax<(40 if skin=="classic" else 24))
    setpart("头",head)
    setpart("头发",head&((y<mid)|(ax>(18 if skin=="classic" else 10))))
    setpart("脸",head&(y>mid-1)&(y<n-3)&(ax<(17 if skin=="classic" else 10)))
    for d,side in [("左",-1),("右",1)]:
        if skin=="yu":ear=(y>34)&(y<42)&(ax>10)
        else:ear=(y<(51 if skin=="classic" else 30))&(ax>(16 if skin=="classic" else 10))
        setpart(d+"耳",head&ear&(side*u>0))
    labels[array(canvas)[:,:,3]<40]=0
    return labels
@lru_cache(14)
def outfit(skin,style):
    im=cropped(skin,style)
    label=divide(skin,style,im)
    return im,label

def bounds(mask):
    yy,xx=np.where(mask)
    if not len(xx):return None
    return int(xx.min()),int(yy.min()),int(xx.max()+1),int(yy.max()+1)

def extents(b):
    l,t,r,d=b
    return ((l+r)/4,(t+d)/4,(r-l)/2,(d-t)/2,0)

@lru_cache(180)
def patch(skin,style,k):
    im,labels=outfit(skin,style)
    loc=labels==ident(k)
    b=bounds(loc)
    if not b:return QPixmap(),None
    l,t,r,d=b
    px=array(im)[t:d,l:r].copy()
    px[~loc[t:d,l:r],3]=0
    return QPixmap.fromImage(image(px)),extents(b)

def groups(k):
    if k in ("头","头发","脸","左耳","右耳"):return "头"
    if k.endswith(("肩膀","上臂")):return k[0]+"上臂"
    if k.endswith(("手","前臂")):return k[0]+"前臂"
    if k.endswith(("膝盖","大腿")):return k[0]+"大腿"
    if k.endswith(("脚","小腿")):return k[0]+"小腿"
    return "尾巴" if k=="尾巴" else "躯干"
ORDER=["尾巴","左大腿","右大腿","左小腿","右小腿","躯干","头","左上臂","右上臂","左前臂","右前臂"]

@lru_cache(18)
def cut(skin,style,swaps):
    # 先按人物选打底；衣物遮住对应分区，单独改款时仅换该模块。
    im,lbl=outfit(skin,style)
    data=array(im).copy()
    labels=lbl.copy()
    for k,other in swaps:
        if not other or other==style:continue
        reg=labels==ident(k)
        b=bounds(reg)
        if not b:continue
        l,t,r,d=b
        src,_=patch(skin,other,k)
        if src.isNull():continue
        converted=src.toImage().scaled(r-l,d-t,Qt.IgnoreAspectRatio,Qt.SmoothTransformation).convertToFormat(QImage.Format_RGBA8888)
        tile=array(converted)
        take=reg[t:d,l:r]&(tile[:,:,3]>110)
        data[t:d,l:r][take]=tile[take]
    result={}
    # 裙摆、风衣和披风属于衣身。只让露在外面的腿参与迈步。
    yy,xx=np.mgrid[0:520,0:440]
    anchor=cutline(skin,style)*2
    for group in ORDER:
        indices=[ident(k) for k in PARTS if groups(k)==group]
        sel=np.isin(labels,indices)
        if group.endswith(("大腿","小腿")):sel&=yy>=anchor
        if group=="躯干":
            sel|=np.isin(labels,[ident(d+k) for d in ("左","右") for k in ("大腿","小腿","膝盖","脚")])&(yy<anchor)
        if group.endswith("前臂"):
            d=group[0]
            sel|=(labels==ident(d+"上臂"))&(yy>=limbs(skin,style)[0][1]*2-9)
        if group=="尾巴" and style!=11:continue
        if group=="躯干" and style!=11:sel|=labels==TAIL_ID
        b=bounds(sel)
        if not b:continue
        l,t,r,d=b
        pixels=data[t:d,l:r].copy()
        pixels[~sel[t:d,l:r],3]=0
        if group=="躯干" and skin!="yu" and style not in (5,11):
            # 手放下时遮住的裙摆，用同一行的织物延伸至下摆的斜边。
            _,el,wr,tip=limbs(skin,style)[0]
            for sign in (-1,1):
                xs=220+sign*np.arange(0,min(220-l,r-220))
                if not len(xs):continue
                below=np.flatnonzero(sel[2*tip+9,xs])
                if not len(below):continue
                for row in range(2*el,2*tip+8):
                    boundary=int(np.interp(row,[2*el,2*tip+9],[29,min(105,below[-1])]))
                    line=sel[row,xs[:boundary]]
                    if not len(line) or not line[0]:continue
                    gaps=np.flatnonzero(~line)
                    if not len(gaps) or gaps[0]<19:continue
                    start=gaps[0]
                    missing=xs[gaps]
                    pixels[row-t,missing-l]=data[row,xs[start-1-(gaps-start)%9]]

        result[group]=(QPixmap.fromImage(image(pixels)),R(l/2,t/2,(r-l)/2,(d-t)/2))
    boxes={k:extents(b) for k in PARTS if (b:=bounds(labels==ident(k))) is not None}
    return result,boxes,labels,QPixmap.fromImage(image(data))

def pivot(tr,x,y,a):
    tr.translate(x,y);tr.rotate(a);tr.translate(-x,-y)

def pose(skin,style,act,t,phase,direction):
    small=skin=="classic"
    sh,el,wr,tip=limbs(skin,style)[0]
    stride=sin(phase*2.4) if act=="走路" else sin(t*8) if act=="攀爬" else 0
    jump=abs(sin(t*4)) if act in ("跳跃","欢呼") else 0
    tr=QTransform()
    tr.translate(110,249-4*abs(stride)-24*jump)
    if act in ("走路","攀爬") and direction<0:tr.scale(-1,1)
    tilt={"歪头":3,"律动":4*sin(t*5),"提起":6*sin(t*5),"腾空":8*sin(t*5),"害羞":-2,"攀爬":6,"睡觉":5}.get(act,0)
    tr.rotate(tilt+.48*sin(t*1.9))
    tr.scale(1,1+.005*sin(t*2.9));tr.translate(-110,-249)
    if act=="拖拽":
        pivot(tr,110,36,7*sin(t*4))
        tr.translate(0,3*sin(t*6))
    poses={g:QTransform(tr) for g in ORDER}
    for side,d in [(-1,"左"),(1,"右")]:
        arm=poses[d+"上臂"]
        rising=act in ("欢呼","跳跃","提起","腾空") or (act in ("挥手","撒娇") and side<0)
        a=-side*(13 if rising else 0)
        if act=="攀爬":a=-side*(34+side*stride*14)
        if act=="拖拽":a=-side*(28+9*sin(t*6))
        pivot(arm,110+side*limbs(skin,style)[1][0],sh+4,a)
        fore=poses[d+"前臂"]=QTransform(arm)
        swing=-side*(80+16*sin(t*7)) if rising else 0
        if act=="攀爬":swing=-side*104+19*stride
        if act in ("读书","翻阅","窗沿"):swing=side*34
        if act=="拖拽":swing=side*(23+12*sin(t*5))
        pivot(fore,110+side*limbs(skin,style)[1][1],el,swing)
        leg=poses[d+"大腿"]
        if stride:pivot(leg,110+side*11,cutline(skin,style),stride*side*5)
        if act in ("窗沿","读书","翻阅"):pivot(leg,110+side*11,cutline(skin,style),side*3*sin(3*t))
        if act=="拖拽":pivot(leg,110+side*11,145,-side*4+4*sin(t*5))
        if act=="攀爬":pivot(leg,110+side*11,146,-side*(9+6*side*stride))
        if act=="窗沿" and style==11:
            anchor=cutline(skin,style)
            leg.translate(110,anchor);leg.scale(1,.72);leg.translate(-110,-anchor)
        shin=poses[d+"小腿"]=QTransform(leg)
        if act in ("攀爬","拖拽","窗沿"):
            pivot(shin,110+side*13,188 if small else 171,side*(4+4*sin(t*5+side)))
    if act=="待机":
        pivot(poses["尾巴"],135,135,3.6*sin(1.7*t))
        pivot(poses["头"],110,93 if small else 51,1.8*sin(1.45*t)+1.1*sin(.7*t))
        for d,side in (("左",-1),("右",1)):
            for part in ("上臂","前臂"):
                pivot(poses[d+part],110+side*17,sh,side*(1.6+1.5*sin(t*2.1)))
            pivot(poses[d+"前臂"],110+side*26,el,side*1.8*sin(t*1.6))
    if act=="摇尾":pivot(poses["尾巴"],135,135,10*sin(4*t))
    return poses
def transform_box(tr,box):
    x,y,w,h,a=box
    point=tr.map(P(x,y))
    return point.x(),point.y(),w,h,a

def visible_map(labels,poses,boxes,skin):
    from interaction import COLORS,ZONES
    # 反向映射命中点到各个关节的原始像素分区。
    return HitMap(labels,poses,boxes,skin,dict(zip(ZONES,COLORS)))

class HitMap:
    def __init__(self,labels,poses,boxes,skin,colors):
        self.labels=labels;self.poses=poses;self.boxes=boxes;self.skin=skin;self.colors=colors
    def size(self):
        from PyQt5.QtCore import QSize
        return QSize(220,260)
    def part(self,point):
        for group in reversed(ORDER):
            q=self.poses[group].inverted()[0].map(P(point))
            x,y=round(q.x()*2),round(q.y()*2)
            if 0<=x<440 and 0<=y<520:
                i=int(self.labels[y,x])
                if i and groups(PARTS[i-1])==group:return PARTS[i-1]
        return None
    def pixelColor(self,point):
        return C(self.colors.get(self.part(point),"transparent"))
    def copy(self):
        palette=np.array([[0,0,0,0]]+[list(C(self.colors[k]).getRgb()) for k in PARTS],np.uint8)
        im=QImage(220,260,QImage.Format_ARGB32);im.fill(Qt.transparent)
        q=QPainter(im)
        for group in ORDER:
            keep=[ident(k) for k in PARTS if groups(k)==group]
            a=palette[np.where(np.isin(self.labels,keep),self.labels,0)]
            q.setTransform(self.poses[group]);q.drawImage(im.rect(),image(a))
        q.end()
        return im

def render(skin,act,t,phase,direction,selected,custom,scale=1,base_only=False):
    suit,hat,neck,shoe,bag=selected
    if act=="背面" and not base_only:
        from stride import rear
        return rear(skin,t,selected,custom,scale)
    if act in ("走路","攀爬","窗沿","桌边","浇水","卧床") and not base_only:
        from stride import walk
        return walk(skin,phase,direction,selected,custom,scale,act,t)
    # 打底可独立选择，原画加部件时采用该角色的打底。
    style=11 if base_only else suit or 11
    separate=style==12
    if separate:style=11
    swaps=tuple((k,custom[k].get("款式",0)) for k in PARTS if k in custom)
    pieces,boxes,labels,full=cut(skin,style,() if base_only or separate else swaps)
    poses=pose(skin,style,act,t,phase,direction)
    hit=visible_map(labels,poses,boxes,skin)
    canvas=QPixmap(220*scale,260*scale);canvas.fill(Qt.transparent)
    canvas.setDevicePixelRatio(scale)
    p=QPainter(canvas);p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
    pins=atlas("pins")
    def layer(k,i):
        item=custom.get(k,{}).get(LAYERS[i])
        if not item or k not in boxes:return
        pix=texture(item["file"])
        if pix.isNull():return
        p.setTransform(poses[groups(k)])
        draw(p,pix,boxes[k],item.get("flip",False),item)
    try:
        if separate:
            import tailor
            items,files=tailor.settings(skin,custom)
            tailor.paint(p,skin,items,poses,pieces,layer,files)
            if items[3]:shoe=0
        else:
            if style!=11 and skin!="yu" and act in ("攀爬","读书","翻阅","欢呼","跳跃","腾空","提起"):
                p.setTransform(poses["躯干"])
                p.setPen(Qt.NoPen);p.setBrush(C("#233e38"))
                p.drawEllipse(P(144,123 if skin=="forest" else 127),24,8)
            moving=act in ("挥手","撒娇","欢呼","跳跃","提起","腾空","攀爬","读书","翻阅","走路","窗沿")
            if not moving:
                p.setTransform(poses["躯干"])
                p.drawPixmap(R(0,0,220,260),full,R(full.rect()))
            for group,(pix,box) in (pieces.items() if moving else ()):
                p.setTransform(poses[group])
                if group.endswith("前臂"):box=box.adjusted(0,-2,0,0)
                if group.endswith("上臂"):box=box.adjusted(-.65,-1,.65,1)
                p.drawPixmap(box,pix,R(pix.rect()))
            for k in PARTS:
                if style==11 or k in ("头发","头","左耳","右耳","脸","尾巴","左手","右手") or custom.get(k,{}).get("款式")==11:
                    layer(k,0)
        if base_only:return canvas,hit
        for k in PARTS:layer(k,1)
        p.setTransform(poses["头"])
        small=skin=="classic"
        height=227 if small else 237.5
        top=251.5-height
        n=top+height*STAND[skin][0]/100
        if hat:
            index=[0,0,1,2,11,3][hat]
            w=(59 if small else 40) if hat!=4 else 14
            h=min(37,w*pins[index].height()/pins[index].width())
            draw(p,pins[index],rect(110+(18 if hat==4 else 0),max(h/2+1,top+(17 if small else 7)),w,h))
        if neck:
            w,h=[(0,0),(27,21),(41,40),(17,23),(13,28)][neck]
            draw(p,pins[3+neck],rect(110,n+h*.37,w,h))
        if act in ("睡觉","眨单眼","笑眼") or t%4.7<.115:
            x,y,w,h,_=boxes.get("脸",(110,n-10,18,14,0))
            p.setTransform(poses["头"])
            for d in (-1,1):
                if act=="眨单眼" and d==1:continue
                eye=x+d*w*.245
                p.setPen(Qt.NoPen);p.setBrush(C("#f5caa2"))
                p.drawEllipse(P(eye,y-h*.09),w*.206,h*.15)
                p.setPen(QPen(C("#4e3127"),1.25,Qt.SolidLine,Qt.RoundCap))
                p.drawLine(P(eye-w*.14,y),P(eye+w*.14,y))
        if act=="说话":
            x,y,w,h,_=boxes.get("脸",(110,n-10,18,14,0))
            p.setPen(Qt.NoPen);p.setBrush(C("#8e3a32"))
            p.drawEllipse(P(x,y+h*.32),w*.1,.65+abs(sin(16*t))*1.5)
        if shoe:
            for d in ("左","右"):
                if d+"脚" not in boxes:continue
                x,y,w,h,_=boxes[d+"脚"]
                p.setTransform(poses[d+"小腿"])
                h=[0,42,18,29][shoe]
                draw(p,pins[7+shoe],rect(x,252-h/2,min(33,max(22,w+4)),h),d=="左")
        if bag:
            p.setTransform(poses["躯干"])
            by=top+height*(.59 if small else .51)
            p.setPen(QPen(C("#5a3924"),3.5));p.drawLine(P(94,n+5),P(141,by))
            p.setPen(QPen(C("#d29e62"),1));p.drawLine(P(94,n+5),P(141,by))
            draw(p,pins[11+bag],rect(140,by,38,32,3*sin(t*3)))
        if act in ("读书","翻阅"):
            p.setTransform(poses["躯干"])
            from stride import book
            p.translate(110,n+45);book(p,t)
        for k in PARTS:layer(k,2)
        if act in ("害羞","笑眼","欢呼","撒娇"):
            from sprite import heart
            p.resetTransform()
            heart(p,152,65-26*(t%1),6)
    finally:p.end()
    return canvas,hit

