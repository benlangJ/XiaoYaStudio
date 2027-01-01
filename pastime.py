"""用整身人物、手绘道具及原画局部构成桌面小场景。所有坐标为 220×260。"""
from math import sin,cos,pi
from PyQt5.QtCore import QPointF as P,QRectF as R,Qt
from PyQt5.QtGui import QColor as C,QPen,QPainter,QPixmap,QLinearGradient,QPainterPath,QTransform
import frames40,body
EXTRA=("正坐","侧坐","泡泡浴","运动","跳绳","看星星","听歌","放气球","赏花","喝茶","接雪花","庆祝","打盹","背面","浇水")
SPECIAL=EXTRA+("睡觉","送心意","收心意","问好","回应")
def render(k,act,t,custom,d=1,scale=1):
    from seated41 import daily,seat,ART
    if act in ("正坐","侧坐"):return seat(k,act=="侧坐",t,custom,d,scale)
    if act in ART:return daily(k,act,t,custom)
    small=k=="classic"
    man=k=="yu"
    u=sin(t*3)
    bob=sin(t*2)
    i={"打盹":28,"听歌":28,"背面":4,"浇水":26+int(t%3>1),"放气球":19,"赏花":30,"庆祝":19,
       "接雪花":19,"问好":19,"回应":31,"送心意":30,"收心意":31,"看星星":1}.get(act,0)
    src,mask=frames40.paint(k,i,1,t,custom,angle=2.2*u if act in ("听歌","问好","庆祝","回应") else 0)
    out=QPixmap(220,260);out.fill(Qt.transparent)
    p=QPainter(out);p.setRenderHints(QPainter.SmoothPixmapTransform|QPainter.Antialiasing)
    p.translate(110,0);p.scale(d*scale,scale);p.translate(-110,0)
    def pen(c,w=1):p.setPen(QPen(C(c),w,Qt.SolidLine,Qt.RoundCap))
    def oval(x,y,w,h,c,line=None):
        if line:pen(line)
        else:p.setPen(Qt.NoPen)
        p.setBrush(C(c));p.drawEllipse(P(x,y),w,h)
    def rect(x,y,w,h,r,c,line="#4a403c"):
        pen(line);p.setBrush(C(c) if isinstance(c,str) else c);p.drawRoundedRect(R(x,y,w,h),r,r)
    def line(a,b,c,w):
        pen(c,w);p.drawLine(P(*a),P(*b))
    def star(x,y,r,c):
        for a in (0,pi/2,pi/4,-pi/4):
            dx,dy=r*cos(a),r*sin(a);line((x-dx,y-dy),(x+dx,y+dy),c,1.6)
    def whole(dy=0):p.drawPixmap(0,round(dy),src)
    whole()
    if act=="听歌":
        for j in range(5):
            v=(t*.45+j*.21)%1;x=24+169*(j%2)+8*sin(v*5);y=151-118*v
            oval(x,y,5,3,"#599998");line((x+4,y),(x+4,y-16),"#365969",2);line((x+4,y-16),(x+9,y-12),"#365969",2)
    if act=="放气球":
        x=26+6*bob;y=32+6*u;line((x,y+20),(69,90 if small else 44),"#8c775b",1)
        oval(x,y,19,23,"#e57c70","#98514e");oval(x-7,y-9,4,6,"#ffe4c8")
    if act in ("庆祝","赏花","接雪花","看星星"):
        for j in range(18):
            v=(t*.27+j*.236)%1;x=14+j*47%191+7*sin(t+j);y=8+v*207
            if act=="赏花":oval(x,y,4,2,"#ffa8bb","#e48094")
            elif act=="庆祝":line((x,y),(x+4*u,y+6),("#de7761","#87c6a5","#d7a946")[j%3],3)
            else:star(x,y*.47 if act=="看星星" else y,2+j%4,"#ffc85a" if act=="看星星" else "#8ec9ea")
    if (act=="送心意" and t<3.6) or (act=="收心意" and t>=3.6):
        x=126+48*(min(1,t/3.6) if act=='送心意' else max(0,1-(t-3.6)/2));y=(139 if small else 93)+3*u
        rect(x-15,y-11,30,24,3,"#bf6556");rect(x-17,y-14,34,6,2,"#dd8275")
        line((x,y-13),(x,y+11),"#ffe398",4)
        for s in (-1,1):oval(x+s*5,y-17,5,3,"#ebbe70","#96633e")
    p.end()
    if d<0:mask=mask.mirrored(True,False)
    return out,mask
