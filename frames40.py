"""整幅动作原画。仅在外层绘制饰品，骨架不参与人物着装。"""
import math
from functools import lru_cache
from PyQt5.QtCore import Qt,QRectF
from PyQt5.QtGui import QImage,QPixmap,QPainter
import numpy as np
import body,doll,kinetic

ROWS={"forest":[0,282,526,794,1122],"classic":[0,283,552,826,1122],"yu":[0,312,563,838,1122]}
CENTERS={
 "forest":[181,447,704,968,1234,167,429,695,959,1220,163,432,694,953,1213,177,441,695,968,1222,178,538,890,1240,175,534,884,1233,183,540,900,1260],
 "classic":[170,444,717,984,1257,165,431,703,970,1240,163,437,694,969,1245,167,447,698,979,1242,175,535,898,1240,172,535,905,1229,190,550,916,1260],
 "yu":[177,449,703,963,1237,174,437,702,957,1235,167,430,688,956,1231,178,433,696,970,1225,179,531,866,1210,153,515,887,1247,177,536,902,1268]}
@lru_cache(None)
def sheet(k,home):
    im=QImage(str(body.ROOT/(k+("Home40.png" if home else "40.png")))).convertToFormat(QImage.Format_RGBA8888)
    if im.isNull():raise FileNotFoundError(k)
    n=4 if home else 5
    rows=[0,363,722,1086] if home else ROWS[k]
    alpha=doll.array(im)[:,:,3]
    # 图集有低透明度雾边。加载时去底并保留边界抗锯齿。
    floor=80 if k=="classic" and home else 41
    ramp=np.clip((np.arange(256)-floor)*195/(195-floor),0,195)
    alpha[:]=np.maximum(ramp,np.where(np.arange(256)>=195,np.arange(256),0)).astype(np.uint8)[alpha]
    frames=[]
    for top,end in zip(rows,rows[1:]):
        for i in range(n):
            left,right=[round(j*im.width()/n) for j in (i,i+1)]
            mask=alpha[top:end,left:right]>95
            yy=np.flatnonzero(mask.sum(1)>3)
            xx=np.flatnonzero(mask.sum(0)>3)
            x=max(left,left+int(xx[0])-2)
            y=max(top,top+int(yy[0])-2)
            tile=im.copy(x,y,min(right,left+int(xx[-1])+3)-x,min(end,top+int(yy[-1])+3)-y)
            frames.append((QPixmap.fromImage(tile),CENTERS[k][len(frames)+(20 if home else 0)]-x))
    return frames

def pose(k,act,t,phase,d,state,age,blink=0,mouth=0):
    yaw,sit,climb,walk,read,pour,lie=state
    side=-1 if yaw<0 else 1
    if act=="拖拽":return 15,1
    if act=="腾空":return 16,1
    if act=="落地":return (17 if age<.18 else 18 if age<.39 else 0),1
    if sit>.06:
        if sit<.32:return 20,side
        if sit<.72:return 21,side
        if lie>.13:return 23,side
        if read>.55:return 24+int(t%2.65>2.13),side
        return 22,side
    if pour>.12:return 26+int(pour>.72 and t%3.2>.83),side
    if abs(yaw)>.16:
        if abs(abs(yaw)-1)<.19:
            if climb>.45:return 10+(0,1,2,3,4,3,2,1)[int(t*8)%8],side
            if walk>.35:
                seq=(5,6,8,7) if k=="yu" else (5,6,7,8)
                return seq[int(phase*1.3)%len(seq)],side
        return max(1,round(abs(yaw)*2)),side
    if act in ("读书","翻阅"):return 24+int(t%2.5>2),1
    if act in ("睡觉","眨单眼"):return 28,1
    if act in ("律动","挥手","欢呼","跳跃"):return 19,1
    if act in ("撒娇","害羞","思考","鼓腮","歪头"):return 30,1
    if act=="笑眼":return 31,1
    return (28 if blink>.43 else 29 if mouth>.35 else 0),1

def anchors(k,i,x,y,h):
    small=k=="classic"
    side=1<i<15 or 20<=i<=27
    n=.36 if small else .216
    seated=i in (22,23,24,25)
    if seated or i==17:n*=1.23
    cx=x+(h*.06 if i in (20,21,27) else 0)
    head=h*n
    w=head*(1.06 if small else .84)
    hip=166 if seated else y+h*(.68 if small else .55)
    neck=y+head
    parts={"头":body.rect(cx,y+head*.52,w,head),"脸":body.rect(cx+w*.22*side,y+head*.69,w*.63,head*.42),
           "头发":body.rect(cx,y+head*.31,w*.86,head*.43),"胸部":body.rect(x,neck+(hip-neck)*.27,36,28),
           "腰":body.rect(x,neck+(hip-neck)*.73,34,15),"胯":body.rect(x,hip,40,19),
           "尾巴":body.rect(x+(-39 if side else 44),hip+12,28,35)}
    for s,r in (("左",-1),("右",1)):
        offset=r*(6 if side else 20)
        sh=(x+offset,neck+6)
        hand=(x+offset*1.45,hip+4)
        if i in (15,16,24,25,30):hand=(x+r*14,neck+22)
        if 10<=i<=14:hand=(164,neck+r*22)
        if i in (26,27):hand=(x+30+r*10,hip-15)
        if i==19 and r<0:hand=(x-42,neck-19)
        elbow=(sh[0]*.43+hand[0]*.57,sh[1]*.4+hand[1]*.6+6)
        knee=(x+(31 if seated else offset*.62),hip+(y+h-hip)*(.15 if seated else .48))
        foot=(knee[0]+(r*22*math.sin((i-5)*1.26) if 5<=i<=9 else 0),y+h-9)
        for key,box in zip(("耳","肩膀","上臂","前臂","手","大腿","膝盖","小腿","脚"),(
            body.rect(cx+r*w*.39,y+head*(.58 if k=="yu" else .24),13,16),body.rect(*sh,18,15),
            body.bone(sh,elbow,16),body.bone(elbow,hand,14),body.rect(*hand,14,16),
            body.bone((x+offset*.65,hip),knee,21),body.rect(*knee,17,16),body.bone(knee,foot,15),body.rect(*foot,22,16))):
            parts[s+key]=box
    return parts

def paint(k,i,side=1,t=0,custom=None,angle=0,lie=0,scale=1,hit=True,lift=0):
    sprite,center=sheet(k,i>=20)[i-20 if i>=20 else i]
    small=k=="classic"
    h=250
    if 5<=i<=9:h=241+(i%2)*3
    if 10<=i<=14:h=238
    if i in (15,16):h=231
    if i==17:h=189 if small else 154
    if i==18:h=218 if small else 204
    if i in (20,21):h=224 if i==20 else 204
    if i in (22,23,24,25):h=196 if small else 199
    if i in (26,27):h=236 if i==26 else 218
    if lift:h=229
    h=min(h,208*sprite.height()/sprite.width())
    w=h*sprite.width()/sprite.height()
    left=110-center*h/sprite.height()
    if 10<=i<=14:left=166-w
    left=min(218-w,max(2,left))
    y=252-h-lift
    if i in (22,23,24,25):y=166-h*(.80 if small else .73 if k=="yu" else .71)
    if i in (0,19,28,29,30,31):y+=1.4*math.sin(t*2.45)
    out=QPixmap(220,260);out.fill(Qt.transparent)
    p=QPainter(out);p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.translate(110,0);p.scale(scale,scale);p.translate(-110,0)
    p.save()
    if side<0:p.translate(220,0);p.scale(-1,1)
    if angle:p.translate(110,41);p.rotate(angle);p.translate(-110,-41)
    if lie and i==23:p.translate(126,151);p.rotate(-55*lie);p.translate(-110,-151)
    p.drawPixmap(QRectF(left,y,w,h),sprite,QRectF(sprite.rect()))
    parts=anchors(k,i,left+center*h/sprite.height(),y,h)
    for key,box in parts.items():
        detail=(custom or {}).get(key,{}).get("配件")
        if not detail or (i==4 and key=="脸") or (k=="yu" and key=="尾巴"):continue
        pin=detail.get("pin")
        img=body.atlas("pins")[pin] if isinstance(pin,int) and 0<=pin<16 else body.texture(detail.get("file",""))
        if img.isNull():continue
        x,v,b,c,a=box
        size=min(36,max(b,c))
        ratio=size/max(img.width(),img.height())
        body.draw(p,img,(x,v,img.width()*ratio,img.height()*ratio,a),detail.get("flip",False),detail)
    trans=p.transform()
    p.restore();p.end()
    if scale!=1:
        from PyQt5.QtGui import QTransform
        trans=trans*QTransform().translate(110,0).scale(1/scale,1/scale).translate(-110,0)
    return out,body.mapping(parts,trans,k) if hit else None

class Player:
    def __init__(self):
        self.track=kinetic.Transition()
        self.last=None
        self.angle=self.velocity=self.speed=0.
        self.action=None
    def frame(self,k,act,now,phase,d,x,custom,scale=1,blink=0,mouth=0):
        dt=min(.06,max(.005,now-self.last)) if self.last is not None else .033
        changed=self.action!=act
        if changed:
            self.start=now;self.action=act
            if act in ("拖拽","腾空","落地"):self.track=kinetic.Transition()
        speed=max(-1800,min(1800,(x-self.x)/dt)) if act=="拖拽" and not changed else 0
        if act=="拖拽":self.velocity+=.15*(speed-self.speed)
        self.last=now;self.speed=speed;self.x=x
        self.velocity-=(88*self.angle+6.4*self.velocity)*dt
        self.angle=max(-16,min(16,self.angle+self.velocity*dt))
        if act not in ("拖拽","腾空"):self.angle=self.velocity=0
        state=self.track.sample(act,d,now)
        i,side=pose(k,act,now,phase,d,state,now-self.start,blink,mouth)
        tilt=self.angle
        if act in ("律动","挥手","摇尾"):tilt=2.5*math.sin(now*5)
        if act=="歪头":tilt=3.5*math.sin(min(math.pi,(now-self.start)*1.5))
        if act in ("跳跃","欢呼"):
            # 预留头顶空间，落下时切到缓冲姿势。
            beat=(now-self.start)%1.35
            if beat<.22 or .74<beat<.97:
                return paint(k,18,side,now,custom)
            if beat<.74:
                return paint(k,19,side,now,custom,lift=19*math.sin(math.pi*(beat-.22)/.52))
            return paint(k,0,side,now,custom)
        return paint(k,i,side,now,custom,tilt,state[6],scale)
