"""成衣按角色标定的横截面适配。坐标为桌宠画布单位，纹理以两倍密度缓存。"""
from functools import lru_cache
import numpy as np
from PyQt5.QtGui import QImage,QPixmap
from PyQt5.QtCore import QRectF as R,Qt
import doll
from body import PARTS
NAMES=("上衣","双袖","下装","鞋靴","手套")
THEMES=["鼠尾草卫衣","浅蓝牛仔衫"]
LISTS=[["无"]+THEMES,["无","卫衣袖","衬衫袖"],["无","牛仔裙","米色百褶裙"],["无","帆布鞋","运动鞋"],["无","深灰针织","浅灰针织"]]
LISTS[2]+=["直筒牛仔裤","米色休闲裤"]
def defaults(skin):return [2,2,4,2,0] if skin=="yu" else [1,1,1,1,0]
def settings(skin,custom):
    values=list(custom.get("成衣",defaults(skin)))
    if len(values)==4:
        values=[v if v in (0,1,2) else (4 if i==2 and v==4 else 1) for i,v in enumerate(values)]+[0]
    if len(values)!=5 or any(not isinstance(v,int) or v<0 or v>=len(names) for v,names in zip(values,LISTS)):values=defaults(skin)
    files=tuple(custom.get("裁片",{}).get(name,"") for name in NAMES)
    return tuple(values),files

@lru_cache(36)
def fabric(row,col,file=""):
    if file:
        from body import texture
        im=texture(file).toImage().convertToFormat(QImage.Format_RGBA8888)
        if not im.isNull():
            data=doll.array(im)
            b=doll.bounds(data[:,:,3]>60)
            if b:
                l,t,r,d=b
                tile=data[t:d,l:r].copy()
                # 用透明轮廓的行宽匹配版型。保留原图褶皱、纽扣、领口和裤裆空隙。
                if row in (0,1,2):
                    template=fabric(row,col)
                    height,width=tile.shape[:2]
                    def edges(alpha):
                        mask=alpha>60
                        return mask.argmax(1),mask.shape[1]-mask[:,::-1].argmax(1)
                    left,right=edges(tile[:,:,3])
                    l0,r0=edges(template[:,:,3])
                    y=np.linspace(0,len(l0)-1,height)
                    target=np.interp(y,np.arange(len(l0)),r0-l0)*width/template.shape[1]
                    center=(left+right)*.5
                    sx=(right-left)/np.maximum(target,1)
                    ix=center[:,None]+(np.arange(width)-width*.5)*np.clip(sx,.6,1.65)[:,None]
                    result=tile[np.arange(height)[:,None],np.clip(ix.astype(int),0,width-1)]
                    result[(ix<0)|(ix>=width)]=0
                    return result
                return tile
    return tile38("daily",((0,2),(1,3),(6,7,4,5),(8,9),(14,15))[row][max(0,col-1)])

@lru_cache(40)
def tile38(name,n):
    sheet=QImage(str(doll.ROOT/(name+"38.png"))).convertToFormat(QImage.Format_RGBA8888)
    if sheet.isNull():raise ValueError("缺少图集 "+name)
    cols=4 if name=="daily" else 3
    y,x=divmod(n,cols)
    edges=(0,315,698,921,1254) if cols==4 else (0,416,836,1254)
    left,right=round(x*1254/cols),round((x+1)*1254/cols)
    if name=="rear" and y==2:left,right=[(0,435),(435,751),(751,1254)][x]
    tile=doll.array(sheet)[edges[y]:edges[y+1],left:right]
    l,t,r,d=doll.bounds(tile[:,:,3]>135)
    return tile[t:d,l:r].copy()

@lru_cache(40)
def sprite38(name,n):
    return QPixmap.fromImage(doll.image(tile38(name,n)))

def fit(src,rows,mirror=False):
    # 每个控制点定义高度、中心轴、该处衣片宽度。跨关节用同一张纹理连续采样。
    yy,xx,ww=np.array(rows).T
    y=np.arange(round(2*yy[0]),round(2*yy[-1]))/2
    mid=np.interp(y,yy,xx)[:,None]
    w=np.interp(y,yy,ww)[:,None]
    x=np.arange(440)/2
    u=(x-mid)/w+.5
    h,b=src.shape[:2]
    if mirror:u=1-u
    v=np.linspace(0,h-1,len(y))[:,None]
    out=src[np.rint(v).astype(int),np.clip(np.rint(u*(b-1)).astype(int),0,b-1)]
    out[(u<0)|(u>1)]=0
    return out,round(yy[0]*2)

@lru_cache(48)
def tailor(skin,row,col,tucked=False,file=""):
    if not col:return ()
    src=fabric(row,col,file)
    small=skin=="classic"
    man=skin=="yu"
    waist=132 if small else 111
    width=39 if small else 45 if man else 39
    ankle=16 if small or man else 15
    result=[]
    def add(group,strip,start=0,end=260):
        pixels,y=strip
        a=max(0,round(start*2)-y);b=min(len(pixels),round(end*2)-y)
        sub=pixels[a:b]
        bounds=doll.bounds(sub[:,:,3]>10)
        if not bounds:return
        l,t,r,d=bounds
        result.append((group,QPixmap.fromImage(doll.image(sub[t:d,l:r])),R(l/2,(y+a+t)/2,(r-l)/2,(d-t)/2)))
    if row==0:
        collar=92 if small else 45 if man else 51
        shoulder=44 if small else 56 if man else 45
        add("躯干",fit(src,[(collar,110,shoulder),(collar+13,110,shoulder),(waist-12,110,width+5),(waist+7,110,width+3)]))
    elif row==2 and col<3:
        # 裙腰宽度与裙摆独立标定，避免窄腰裙在髋部穿透。
        a,b,c=[(0,0,0),(87,94,89),(94,98,90)][col]
        add("躯干",fit(src,[(waist-2,110,a),(waist+14,110,b),(waist+31,110,c),(213,110,83 if small else 87)]))
    else:
        for side,d in ((-1,"左"),(1,"右")):
            if row==1:
                anchors=[(97,15,19),(111,18,21),(123,22,21),(139,30,19),(151,34,14)] if small else (
                    [(54,22,20),(74,24,22),(94,29,23),(109,34,19),(126,39,14)] if man else
                    [(57,18,18),(76,20,19),(94,25,22),(110,30,19),(126,36,14)])
                sleeve=fit(src,[(y,110+side*x,w) for y,x,w in anchors],side>0)
                elbow=anchors[2][0]
                add(d+"上臂",sleeve,end=elbow+2)
                add(d+"前臂",sleeve,start=elbow-3)
            elif row==2:
                half=src.shape[1]//2
                leg=src[:,:half] if side<0 else src[:,half:]
                ankle_x=110+side*ankle
                cuff=[(213,ankle_x,20),(239,ankle_x,19)] if tucked else [(235,ankle_x,24)]
                pants=fit(leg,[(waist-2,110+side*11,27),(waist+20,110+side*12,30),(184,110+side*13,29)]+cuff)
                anchor=doll.cutline(skin,11)
                add("躯干",pants,end=anchor+2)
                knee=188 if small else 171
                add(d+"大腿",pants,start=anchor-2,end=knee+3)
                add(d+"小腿",pants,start=knee-3)
            elif row==3:
                add(d+"小腿",fit(src,[(233,110+side*ankle,17),(243,110+side*ankle,18),(253,110+side*(ankle+1),19)],side>0))
            elif row==4:
                y=146 if small else 121
                x=34 if small else 39 if man else 36
                add(d+"前臂",fit(src,[(y,110+side*x,13),(y+11,110+side*(x+3),15),(y+23,110+side*(x+5),14)],side>0))
    return tuple(result)

def paint(p,skin,items,poses,pieces,layer,files=("",)*5):
    def draw(g,pix,box):
        p.setTransform(poses[g]);p.drawPixmap(box,pix,R(pix.rect()))
    def wear(i):
        if i==1 and items[i]:
            from kinetic import BUILD,ribbon
            from stride import garment
            from PyQt5.QtCore import QPointF
            rig=BUILD[skin]
            (y0,ye,yw,_),(xs,xe,xw,_),_=doll.limbs(skin,11)
            p.save();p.resetTransform()
            for sign,d in ((-1,"左"),(1,"右")):
                def point(part,x,y):
                    q=poses[d+part].map(QPointF(110+sign*x,y))
                    return q.x(),q.y()
                a=point("上臂",xs-1,y0-6)
                b=point("上臂",xe,ye)
                c=point("前臂",xw,yw+3)
                ribbon(p,garment(1,items[i],files[i]),a,b,c,rig.sleeve+7,rig.sleeve*.95)
            p.restore()
            return
        for g,pix,box in tailor(skin,i,items[i],i==2 and items[2]>=3 and bool(items[3]),files[i]):draw(g,pix,box)
    def body(groups):
        for g in groups:
            if g not in pieces:continue
            # 预留裤脚和鞋口重叠区。遮挡随腿部坐标移动，不切掉另一条腿。
            if g.endswith(("小腿","大腿")) and (items[2]>=3 or items[3]):
                p.save()
                p.setTransform(poses[g])
                top=228 if items[2]>=3 else 0
                bottom=237 if items[3] else 260
                if bottom>top:
                    p.setClipRect(R(0,top,220,bottom-top),Qt.IntersectClip)
                    draw(g,*pieces[g])
                p.restore()
            else:draw(g,*pieces[g])
        for k in PARTS:
            if doll.groups(k) not in groups:continue
            if items[3] and k.endswith("脚"):continue
            if items[2]>=3 and k.endswith(("大腿","小腿","膝盖")):continue
            layer(k,0)
    if skin!="yu":
        p.save();p.setTransform(poses["尾巴"])
        from stride import icon,blit
        p.translate(168 if skin=="forest" else 164,101 if skin=="forest" else 108)
        p.scale(-1,1)
        blit(p,icon(3),0,0,40,39)
        p.restore()
    body(["尾巴","左大腿","右大腿","左小腿","右小腿","躯干","头"])
    wear(2);wear(3);wear(0)
    body(["左上臂","右上臂","左前臂","右前臂"])
    wear(1);wear(4)
