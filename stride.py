"""侧面步态。支撑脚沿地面后移，摆动脚从后方低抬。"""
from math import sin,cos,pi,hypot,atan2,degrees,sqrt
from functools import lru_cache
from PyQt5.QtCore import Qt,QPointF as P,QRectF as R
from PyQt5.QtGui import QImage,QPixmap,QPainter,QPen,QColor,QTransform
import doll,tailor,body

@lru_cache(16)
def icon(n):
    im=QImage(str(doll.ROOT/"props37.png")).convertToFormat(QImage.Format_RGBA8888)
    a=doll.array(im)
    h,w=im.height()//3,im.width()//3
    y,x=divmod(n,3)
    tile=a[y*h+5:(y+1)*h-5,x*w+5:(x+1)*w-5]
    l,t,r,b=doll.bounds(tile[:,:,3]>128)
    return QPixmap.fromImage(doll.image(tile[t:b,l:r]))

def blit(p,im,x,y,w,h,start=0,end=1):
    p.drawPixmap(R(x,y,w,h),im,R(0,start*im.height(),im.width(),(end-start)*im.height()))

@lru_cache(56)
def garment(row,col,file,half=False):
    src=tailor.fabric(row,col,file)
    if half:src=src[:,:src.shape[1]//2]
    return QPixmap.fromImage(doll.image(src))

def segment(p,tex,a,b,width,v0,v1):
    x,y=a;dx=b[0]-x;dy=b[1]-y
    p.save();p.translate(x,y);p.rotate(-degrees(atan2(dx,dy)))
    from PyQt5.QtGui import QPainterPath
    r=width*.43
    begin=r if v0>.02 else 1
    end=r if v1<.98 else 1
    box=R(-width/2,-begin,width,hypot(dx,dy)+begin+end)
    clip=QPainterPath();clip.addRoundedRect(box,r,r)
    p.setClipPath(clip)
    blit(p,tex,box.x(),box.y(),box.width(),box.height(),v0,v1)
    p.restore()

def walk(skin,phase,direction,selected,custom,scale,act="走路",time=0,state=None):
    from kinetic import BUILD,target,lerp,mix,ease,joint,ribbon,turn
    from tailor import sprite38 as pic
    small=skin=="classic"
    k=("classic","forest","yu").index(skin)
    rig=BUILD[skin]
    suit,hat,neck,shoe,bag=selected
    values,files=tailor.settings(skin,custom if suit==12 else {})
    if suit==11:values=(0,0,0,0,0)
    top,sleeve,bottom,foot,glove=values
    yaw,sit,climb,walking,read,pour,lie=state or target(act,direction)
    direction=-1 if yaw<0 else 1
    yaw=abs(yaw);profile=sin(yaw*pi*.5);spread=cos(yaw*pi*.5)
    back=ease(yaw-1)
    cycle=(phase*20/(rig.thigh*1.94))%1
    t=cycle*2*pi
    swing=sin(5.6*time)
    bob=.7*sin(time*2.1)+walking*1.55*cos(2*t)-climb*2*sin(11.2*time)
    hip=mix(rig.hip+bob,153,sit)
    lean=8*climb+4*read+6*pour+6*sin(sit*pi)
    neckY=hip-rig.spine+bob*.28
    size=rig.head
    canvas=QPixmap(220*scale,260*scale);canvas.fill(Qt.transparent);canvas.setDevicePixelRatio(scale)
    p=QPainter(canvas);p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
    if direction<0:p.translate(220,0);p.scale(-1,1)
    p.translate(110,0)
    positions={}
    def mark(name,x,y,w,h):
        positions[name]=(110+x*direction,y,w,h,0)
    def skinline(a,b,w):
        for color,width in [("#986143",w+1.1),("#f5caa4",w)]:
            p.setPen(QPen(QColor(color),width,Qt.SolidLine,Qt.RoundCap));p.drawLine(P(*a),P(*b))
    # 道具和左右手共用一个变换，握点匹配图中的封底、提梁和侧把。
    obj=QTransform()
    holding=max(read,pour)
    pot=pour>read
    if pot:
        obj.translate(42 if small else 52,hip-26+2*sin(time*3))
        obj.scale(-.74 if small else -.85,.74 if small else .85)
        obj.rotate(-22+17*cos(time*2.3))
    else:
        obj.translate(34 if small else 44,hip-18+sin(time*2))
        obj.rotate(-9);obj.scale(.75 if small else .88,.75 if small else .88)
    def grip(sign):
        local=((-5,-25) if sign>0 else (16,-2)) if pot else ((-17,8) if sign>0 else (18,7))
        q=obj.map(P(*local))
        return q.x(),q.y()
    fingers=[]
    torso=QTransform()
    torso.translate(0,hip);torso.rotate(-76*lie);torso.translate(0,-hip)
    def arm(sign):
        side="左" if sign==1 else "右"
        point=torso.map(P(lean-3*profile-sign*rig.shoulder*spread,neckY+11))
        a=(point.x(),point.y())
        L,M=rig.arm,rig.fore
        theta=sign*cos(t)*.37*walking-sign*0.08*abs(spread)
        b=(a[0]-L*sin(theta),a[1]+L*cos(theta))
        c=(b[0]-M*sin(theta-.17*profile),b[1]+M*cos(theta-.17*profile))
        c=lerp(c,(a[0]-sign*11*spread,hip+6),1-profile)
        c=lerp(c,(rig.thigh*.67,hip-11+sign*sin(time*2)),sit)
        c=lerp(c,(49,a[1]-(19 if small else 32)+sign*(12 if small else 19)*swing),climb)
        c=lerp(c,(-8,hip+sign*6),lie)
        c=lerp(c,grip(sign),holding)
        bend=joint(a,c,L,M,-1)
        b=lerp(b,bend,max(holding,sit,climb))
        if not (holding or sit or climb):
            b=lerp(b,lerp(a,c,.5),1-profile)
        # 手掌长度计入末端，握物时手腕退到袖口处。
        wrist=lerp(c,b,holding*min(.42,rig.hand*.43/max(1,hypot(c[0]-b[0],c[1]-b[1]))))
        mark(side+"手",c[0],c[1],16,18)
        mark(side+"肩膀",*a,12,13)
        for name,l,r in [("上臂",a,b),("前臂",b,wrist)]:
            mark(side+name,(l[0]+r[0])/2,(l[1]+r[1])/2,abs(r[0]-l[0])+12,abs(r[1]-l[1])+10)
        if sleeve:
            tex=garment(1,sleeve,files[1])
            if sign>0 and profile>.1:
                from PyQt5.QtGui import QPainterPath
                p.save();cap=QPainterPath()
                cap.addEllipse(R(a[0]-12,a[1]-11,23,28));p.setClipPath(cap)
                blit(p,tex,a[0]-15,a[1]-13,30,33,.13,.58);p.restore()
            ribbon(p,tex,(a[0],a[1]-8),b,wrist,rig.sleeve+3,rig.sleeve*.78)
        else:skinline(a,b,10);skinline(b,wrist,8)
        angle=-degrees(atan2(c[0]-b[0],c[1]-b[1]))
        def hand():
            p.save();p.translate(*wrist);p.rotate(angle)
            w=rig.hand*(.72 if glove else .56)
            blit(p,garment(4,glove,files[4]) if glove else pic("side",2),-w/2,-2,w,rig.hand)
            p.restore()
        if holding>.03:fingers.append(hand)
        else:hand()
    def leg(sign):
        side="左" if sign==1 else "右"
        f=(cycle+(0 if sign==1 else .5))%1
        u=max(0,2*f-1)
        a=(-sign*10*spread+sign*2*(1-walking)*profile,hip)
        reach=rig.thigh*.485
        x=reach*(1-4*f) if f<.5 else reach*(2*u*u*(3-2*u)-1)
        ankle=(-sign*14*spread+sign*6*(1-walking)*profile+x*walking,241-10*sin(pi*u)**2*walking)
        angle=13*sin(pi*u*2)*walking
        ankle=lerp(ankle,(29,hip+rig.thigh*1.34+sign*17*swing),climb)
        knee=joint(a,ankle,rig.thigh,rig.shin,1)
        knee=lerp(lerp(a,ankle,.5),knee,profile)
        rock=(6*sin(2.35*time+sign*.65)+sign*4)*(1-read)
        rest=(rig.thigh*.88+sign*3,hip+2+sign*1.8)
        knee=lerp(knee,rest,sit)
        ankle=lerp(ankle,(rest[0]+sign*3+rock,hip+rig.shin-1),sit)
        ankle=lerp(ankle,(min(97,rig.thigh+rig.shin-9),hip+22),lie)
        knee=lerp(knee,(rig.thigh-2,hip+10-6*sin(lie*pi)),lie)
        angle+=sit*rock-11*climb-58*lie
        mark(side+"脚",ankle[0]+4,ankle[1]+4,27,16)
        mark(side+"膝盖",*knee,19,16)
        for name,l,r in [("大腿",a,knee),("小腿",knee,ankle)]:
            mark(side+name,(l[0]+r[0])/2,(l[1]+r[1])/2,abs(r[0]-l[0])+12,abs(r[1]-l[1])+10)
        if bottom in (3,4):
            tex=garment(2,bottom,files[2],True) if files[2] else pic("side",bottom)
            ribbon(p,tex,(a[0],hip-7),knee,ankle,rig.leg+2,rig.leg*.77,.075,1)
        else:
            skinline(a,knee,rig.leg*.64)
            segment(p,pic("side",5),knee,ankle,rig.leg*.55,0,1)
        p.save();p.translate(*ankle);p.rotate(angle)
        if foot:
            if files[3] or profile<.55:
                blit(p,garment(3,foot,files[3]),-9,-7,18,18)
            else:blit(p,pic("daily",9+foot),-8,-4,rig.shoe,15)
        else:skinline((-2,5),(10,6),8)
        p.restore()
    try:
        def tail():
            p.save();p.translate(-6,hip+4);p.rotate(5*sin(time*2.5))
            x=mix(-53 if yaw>1 else 12,-59,profile)
            blit(p,icon(3),x,-54+42*back,58,67);p.restore()
            mark("尾巴",x+22,hip-19+42*back,52,60)
        if k!=2 and back<.5:
            p.save();p.setOpacity(1-lie);tail();p.restore()
        if profile>.45:arm(-1)
        leg(-1);leg(1)
        if bottom in (1,2):
            tex=garment(2,bottom,files[2])
            bend=max(sit,climb)
            from PyQt5.QtGui import QPainterPath
            p.save();p.translate(0,hip);p.rotate(14*climb)
            reach=rig.thigh*.92
            a=mix(-41,-16,bend);b=mix(39,reach+13,bend)
            hem=mix(213-hip,39+24*climb,bend)
            inner=mix(a,reach-22,bend)
            path=QPainterPath();path.moveTo(-17,-15);path.lineTo(18,-15)
            path.cubicTo(28,-9,b-3,-14-12*climb,b-2,5*bend+18*(1-bend))
            path.lineTo(b,hem-4);path.quadTo((b+inner)*.5,hem+3,inner,hem)
            path.lineTo(inner,mix(hem,15+38*climb,bend))
            path.cubicTo(a,mix(hem,16,bend),a-5,14,-17,-15)
            p.setClipPath(path)
            blit(p,tex,a-8-29*bend,-16,b-a+16+54*bend,hem+22)
            p.restore()
        elif bottom:
            tex=garment(2,bottom,files[2],True) if files[2] else pic("side",bottom)
            from PyQt5.QtGui import QPainterPath
            p.save();seat=QPainterPath();w=rig.leg+8+12*abs(spread)
            seat.addRoundedRect(R(-w/2,hip-16,w,29),11,11);p.setClipPath(seat)
            blit(p,tex,-w/2-1,hip-16,w+2,31,0,.24);p.restore()
        else:
            p.setPen(Qt.NoPen);p.setBrush(QColor("#eee4d4"));p.drawRoundedRect(R(-15,hip-13,32,29),6,6)
        p.save();p.setWorldTransform(torso*p.worldTransform())
        if top:
            p.save();p.translate(0,hip);p.shear(-lean/(hip-neckY),0)
            w=mix(rig.shoulder*2+9,rig.chest,profile)
            shirt=garment(0,top,files[0])
            if not files[0]:
                if yaw>1.46:shirt=pic("daily",11+top)
                elif yaw>.49:shirt=pic("side",top-1)
            blit(p,shirt,-w/2,neckY-hip-2,w,hip-neckY+4)
            p.restore()
        else:
            base=doll.outfit(skin,11)[0]
            p.drawImage(R(-15,neckY,30,hip-neckY),base,R(191,neckY*2,58,(hip-neckY)*2))
        if k!=2 and back>=.5:tail()
        p.save();p.translate(lean+2*profile,neckY+4)
        p.rotate(-10*climb+7*sit+1.4*sin(t)*walking+5*pour-5*sin(yaw*pi))
        views=(turn(3*k),turn(3*k+1),icon(k),turn(3*k+2),pic("rear",k))
        angle=2*yaw
        i=min(3,int(angle));ratio=ease((angle-i-.45)/.10)
        def head(im,f):
            if f<=0:return
            p.setOpacity(f);blit(p,im,-size*.52,-size,size,size+2)
        head(views[i],1-ratio**4);head(views[i+1],ratio)
        if lie:head(pic("rear",3+k),ease((lie-.73)/.23))
        p.restore()
        mark("头",lean,neckY-size*.36,size,size)
        mark("头发",lean-5,neckY-size*.64,size*.85,size*.54)
        mark("脸",lean+size*.26,neckY-size*.34,size*.46,size*.53)
        for sign,d in ((-1,"左"),(1,"右")):
            mark(d+"耳",lean+sign*size*.18,neckY-size*(.72 if k!=2 else .37),size*.18,size*.23)
        mark("胸部",lean,neckY+19,35,29);mark("腰",0,hip-12,32,20);mark("胯",0,hip+3,38,22)
        pins=body.atlas("pins")
        if hat:blit(p,pins[[0,0,1,2,11,3][hat]],lean-size*.45,max(0,neckY-size),size*.85,21)
        if neck:blit(p,pins[3+neck],lean+7,neckY,16,18)
        if bag:blit(p,pins[11+bag],-35,hip-21,30,28)
        p.restore()
        if profile<=.45:arm(-1)
        if holding>.03:
            p.save();p.setWorldTransform(obj*p.worldTransform());p.setOpacity(ease((holding-.4)/.6))
            if pot:watering(p,time,True)
            else:book(p,time,True)
            p.restore()
        arm(1)
        for draw in fingers:draw()
        if holding>.8 and not glove:
            p.save();p.setWorldTransform(obj*p.worldTransform())
            for sign in (1,-1):
                x,y=((-5,-25) if sign>0 else (16,-2)) if pot else ((-17,8) if sign>0 else (18,7))
                p.save();p.translate(x,y);p.rotate(-18 if pot else -12*sign)
                for j in range(3):
                    skinline((j*1.8-2,-1.5),(j*1.8-2,1.7-abs(j-1)*.5),1.65)
                p.restore()
            p.restore()
    finally:p.end()
    return canvas,pose_map(positions,scale)

def pose_map(positions,scale):
    from interaction import ZONES,COLORS
    hit=QImage(220,260,QImage.Format_ARGB32);hit.fill(Qt.transparent)
    q=QPainter(hit)
    for name,(x,y,w,h,_) in positions.items():
        q.fillRect(R(x-w/2,y-h/2,w,h),QColor(COLORS[ZONES.index(name)]))
    q.end()
    class Map:
        boxes=positions
        poses={g:QTransform().scale(scale,scale) for g in doll.ORDER}
        def size(self):return hit.size()
        def copy(self):return hit.copy()
        def pixelColor(self,point):return hit.pixelColor(point)
        def part(self,point):
            for name,(x,y,w,h,_) in reversed(list(positions.items())):
                if abs(x-point.x())<w/2 and abs(y-point.y())<h/2:return name
    return Map()

def book(p,t,fixed=False):
    p.save()
    if not fixed:p.rotate(2*sin(t*2))
    blit(p,tailor.sprite38("rear",6),-28,-15,56,32)
    f=(t/3.2)%1
    if f<.42:
        a=pi*f/.42
        w=23*cos(a)
        p.translate(0,-4*sin(a))
        p.shear(0,-.25*cos(a))
        if w<0:p.scale(-1,1)
        blit(p,tailor.sprite38("rear",7),0,-14,max(.5,abs(w)),28)
    p.restore()

def watering(p,t,fixed=False):
    p.save()
    angle=-22+17*cos(t*2.3)
    if not fixed:p.rotate(angle)
    blit(p,icon(7),-50,-28,72,61)
    p.translate(-46,-12)
    p.rotate(-angle)
    if angle<-13:
        for j in range(14):
            u=(t*1.45+j/14)%1
            p.setPen(Qt.NoPen);p.setBrush(QColor(145,222,252,210))
            p.drawEllipse(P(-17*u+3*sin(j),52*u*u),1.3,2.4)
    p.restore()

def rear(skin,t,selected,custom,scale):
    from tailor import sprite38 as pic
    k=("classic","forest","yu").index(skin)
    small=k==0
    (top,sleeve,bottom,foot,glove),files=tailor.settings(skin,custom)
    top=top or 1;sleeve=sleeve or top;bottom=bottom or 3
    canvas=QPixmap(220*scale,260*scale);canvas.fill(Qt.transparent);canvas.setDevicePixelRatio(scale)
    p=QPainter(canvas);p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
    positions={}
    def piece(name,im,x,y,w,h,angle=0):
        positions[name]=(x,y+h/2,w,h,angle)
        p.save();p.translate(x,y);p.rotate(angle)
        blit(p,im,-w/2,0,w,h);p.restore()
    waist=134 if small else 112
    y0=(99 if small else 58)+sin(t*2)*1.1
    head=68 if small else 40
    try:
        legs=pic("side",bottom+3) if bottom>=3 else pic("side",5)
        for side,d in ((-1,"左"),(1,"右")):
            if bottom<3:piece(d+"小腿",legs,110+side*14,181,15,61)
            positions[d+"脚"]=(110+side*14,243,19,17,0)
        shoes=pic("side",8)
        for side,d in ((-1,"左"),(1,"右")):
            p.drawPixmap(R(110+side*13-8,234,16,17),shoes,R((0 if side<0 else .5)*shoes.width(),0,shoes.width()*.5,shoes.height()))
        if bottom>=3:
            for side,d in ((-1,"左"),(1,"右")):
                x=0 if side<0 else legs.width()//2
                half=legs.copy(x,0,legs.width()//2,legs.height())
                knee=189 if small else 175
                for part,lo,hi in [("大腿",waist-5,knee),("小腿",knee,239)]:
                    p.drawPixmap(R(110+side*12-12,lo,24,hi-lo),half,R(0,(lo-waist+5)*half.height()/(244-waist),half.width(),(hi-lo)*half.height()/(244-waist)))
                    positions[d+part]=(110+side*12,(lo+hi)/2,24,hi-lo,0)
        else:piece("胯",garment(2,bottom,files[2]),110,waist-4,82,215-waist)
        piece("胸部",pic("daily",11+top),110,y0,42 if k!=2 else 49,waist-y0+7)
        for side,d in ((-1,"左"),(1,"右")):
            a=(110+side*18,y0+6)
            b=(110+side*24,(waist+y0)/2+13)
            c=(110+side*(29+2*sin(t*1.6)),waist+15)
            tex=garment(1,sleeve,files[1])
            segment(p,tex,a,b,17,0,.55);segment(p,tex,b,c,14,.5,1)
            positions[d+"上臂"]=(a[0],(a[1]+b[1])/2,16,b[1]-a[1],0)
            positions[d+"前臂"]=(b[0],(c[1]+b[1])/2,14,c[1]-b[1],0)
            piece(d+"手",garment(4,glove,files[4]) if glove else pic("side",2),c[0],c[1]-2,9,15)
        if k!=2:piece("尾巴",icon(3),89,waist+3,45,62,5*sin(t*2))
        piece("头发",pic("rear",k),110,y0-head+7,head,head,1.5*sin(t))
    finally:p.end()
    return canvas,pose_map(positions,scale)

def in_bed(p,skin,age,settings):
    from tailor import sprite38 as pic
    k=("classic","forest","yu").index(skin)
    # 枕头位置固定。盖被时从脚端向肩头展开，被沿跟随呼吸起伏。
    q=min(1,age/1.1);q=q*q*(3-2*q)
    rise=1.3*sin(2.15*age)
    p.save();p.translate(739,233)
    p.rotate(13)
    coat=tailor.settings(skin,settings)[0][0] or 1
    # 肩线与手臂一起斜靠在枕面，袖子置于被沿下。
    p.save();p.translate(10,7);p.rotate(-90)
    blit(p,pic("daily",11+coat),-14,-2,33,69)
    p.restore()
    p.save();p.translate(11,8);p.rotate(-61)
    blit(p,garment(1,coat,""),-8,-6,17,50)
    p.restore()
    p.rotate(-60)
    w=49 if k==0 else 39
    blit(p,pic("rear",3+k),-w/2,-w/2+rise*.35,w,w)
    p.restore()
    p.save()
    p.translate(892,348)
    p.shear(-.06,.18)
    width=121+47*q
    blit(p,pic("rear",8),-width,-98+rise,width,98-rise)
    p.restore()
