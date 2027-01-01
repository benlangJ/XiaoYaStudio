"""换装模式使用分层关节，头部取各自立绘。绘制顺序为后摆、腿、上衣、袖子与饰品。"""
from math import sin,cos,pi
from PyQt5.QtCore import Qt,QRectF as R,QPointF as P,QTimer
from PyQt5.QtGui import QPainter,QPixmap,QColor as C,QPen,QPolygonF,QLinearGradient,QBrush
from PyQt5.QtWidgets import QDialog,QHBoxLayout,QVBoxLayout,QComboBox,QLabel,QPushButton
from cast import NAMES
from sprite import heart
OPTIONS={"套装":["原画","海盐水手服","松林风衣","星夜斗篷","烘焙围裙","运动夹克","冬日羽绒","古典礼服","旅人背带裤","樱花浴衣","侦探大衣","日常打底","自由搭配"],
"头饰":["无","贝雷帽","小礼帽","花冠","星星发夹","针织帽"],
"领饰":["无","丝带结","长围巾","星月吊坠","学院领带"],
"鞋靴":["随套装","棕色马靴","运动鞋","黑色短靴"],
"随身":["无","邮差包","望远镜","小挎篮"]}
def settle(m,frame,act,now):
    # 切换姿势时做短促屈膝回弹，避免两幅完整立绘相叠。
    if getattr(m,"rendered",None)!=act:
        m.rendered=act
        m.changed=now
    dt=now-m.changed
    k=.025*sin(pi*dt/.21) if act=="落地" and 0<dt<.21 else 0
    scale=m.p.ledge.scale if act in ("攀爬","窗沿") else 1
    if not k and scale==1:return frame
    out=QPixmap(220,260);out.fill(Qt.transparent)
    p=QPainter(out);p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.translate(110,0);p.scale(scale,scale);p.translate(-110,0)
    p.drawPixmap(R(-55*k,255*k,220+110*k,260*(1-k)),frame,R(frame.rect()))
    p.end()
    return out

def dress(original,skin,act,t,phase,direction,config,m,choice=None,custom=None,preview=False):
    from body import skeleton,atlas,mapping,draw,texture,PARTS,LAYERS,rect,bone
    suit,hat,neck,shoe,bag=choice if choice is not None else config.get("layers",{}).get(skin,[0]*5)
    custom=config.get("part_textures",{}).get(skin,{}) if custom is None else custom
    if 1<=suit<=10:suit=12;shoe=0
    if suit or act in ("走路","拖拽","攀爬","窗沿","桌边","背面","浇水","卧床"):
        if not suit:suit=12
        import doll
        frame,hit=doll.render(skin,act,t,phase,direction,[suit,hat,neck,shoe,bag],custom)
        if not preview:
            m.body_map=hit;m.body_skin=skin
        return frame
    parts=skeleton(skin,act,t,phase,False)
    out=QPixmap(220,260)
    out.fill(Qt.transparent)
    p=QPainter(out)
    p.setRenderHints(QPainter.SmoothPixmapTransform|QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    pins=atlas("pins")
    p.drawPixmap(0,0,original)
    if not preview:
        m.body_map=mapping(parts,p.transform(),skin)
        m.body_skin=skin
    def layer(k,i):
        detail=custom.get(k,{}).get(LAYERS[i])
        if not detail:return False
        pix=texture(detail["file"])
        if pix.isNull():return False
        draw(p,pix,parts[k],detail.get("flip",False),detail)
        return True
    for i in (0,1):
        for k in PARTS:layer(k,i)
    if shoe:
        for d in ("左","右"):
            x,y=parts[d+"脚"][:2]
            draw(p,pins[7+shoe],rect(x,y-5,29,34),d=="左")
    hx,hy,hw,hh,_=parts["头"]
    if hat:
        i=[0,0,1,2,11,3][hat]
        ww=hw*(.37 if hat==4 else 1.05)
        height=min(37,ww*pins[i].height()/pins[i].width())
        draw(p,pins[i],rect(hx+(hw*.36 if hat==4 else 0),max(height/2+1,hy-hh*.29),ww,height))
    if neck:
        w,h=[(0,0),(28,22),(47,47),(20,25),(16,35)][neck]
        draw(p,pins[3+neck],rect(hx,hy+hh/2+h*.33,w,h))
    if bag:
        by=parts["胯"][1]
        p.setPen(QPen(C("#57321e"),4));p.drawLine(P(hx-18,hy+hh/2+5),P(142,by))
        p.setPen(QPen(C("#b48c5a"),1));p.drawLine(P(hx-18,hy+hh/2+5),P(142,by))
        draw(p,pins[11+bag],rect(140,by,38,34,4*sin(t*3)))
    for k in PARTS:layer(k,2)
    if suit and act in ("害羞","笑眼","撒娇"):heart(p,153,58-20*(t%1),7)
    p.end()
    return out

class Paper(QLabel):
    def __init__(self,window):
        super().__init__()
        self.editor=window
        self.setFixedSize(386,462)
        self.setAlignment(Qt.AlignCenter)
        self.setCursor(Qt.PointingHandCursor)
    def mousePressEvent(self,event):
        editor=self.editor
        
        pix=self.pixmap()
        if not pix:return
        point=P((event.x()-(self.width()-pix.width())/2)*220/pix.width(),(event.y()-(self.height()-pix.height())/2)*260/pix.height())
        if editor.hit:
            name=editor.hit.part(point)
        else:
            import body
            from interaction import COLORS,ZONES
            from PyQt5.QtGui import QTransform
            if not pix.toImage().pixelColor(int(point.x()*pix.width()/220),int(point.y()*pix.height()/260)).alpha():return
            mapping=body.mapping(editor.original_parts,QTransform(),editor.skin)
            color=mapping.pixelColor(point.toPoint())
            name=next((k for k,c in zip(ZONES,COLORS) if C(c)==color),None)
        if name:
            editor.tabs.setCurrentIndex(1)
            editor.part.setCurrentText(name)
            editor.mark.setChecked(True)

class Closet(QDialog):
    def __init__(self,pet):
        super().__init__(pet)
        import copy
        from body import PARTS,LAYERS
        from PyQt5.QtWidgets import QFormLayout,QSpinBox,QCheckBox,QTabWidget,QWidget
        self.pet=pet;self.skin=pet.touch.skin
        self.textures=copy.deepcopy(pet.config.get("part_textures",{}).get(self.skin,{}))
        self.setWindowTitle(NAMES[self.skin]+" · 分层衣柜")
        self.setStyleSheet("QDialog{background:#edf3ed} QWidget{font:10pt 'Microsoft YaHei';color:#20483c} QComboBox,QSpinBox,QPushButton{background:white;border:1px solid #c3d8cc;border-radius:5px;padding:6px} QPushButton:hover{background:#fae6bd} QTabBar::tab{padding:9px 18px} QTabBar::tab:selected{background:#2c6555;color:white}")
        main=QHBoxLayout(self);left=QVBoxLayout();main.addLayout(left)
        self.art=Paper(self)
        self.hit=None
        self.freeze=QCheckBox("定格")
        self.base_only=QCheckBox("只看打底")
        self.base_only.setToolTip("仅预览基础层，不会更改已选套装")
        self.timer_value=0.8
        self.demo_clock=QTimer(self)
        self.art.setStyleSheet("background:#dfebe2;border-radius:14px")
        left.addWidget(self.art)
        toggles=QHBoxLayout()
        left.addLayout(toggles);toggles.addWidget(self.freeze);toggles.addWidget(self.base_only)
        self.demo=QComboBox();self.demo.addItems(["待机","走路","拖拽","背面","挥手","攀爬","窗沿","桌边","浇水","卧床","读书","跳跃","睡觉"]);left.addWidget(self.demo)
        right=QVBoxLayout();main.addLayout(right)
        self.tabs=QTabWidget();self.tabs.setMinimumWidth(350);self.tabs.setUsesScrollButtons(False);right.addWidget(self.tabs)
        page=QWidget();self.tabs.addTab(page,"套装与饰物")
        form=QFormLayout(page);self.boxes=[]
        for i,(name,choices) in enumerate(OPTIONS.items()):
            box=QComboBox();box.addItems(choices);box.setMinimumWidth(210)
            box.setCurrentIndex(pet.config.get("layers",{}).get(self.skin,[0]*5)[i])
            if i==0:
                for old in range(1,11):box.view().setRowHidden(old,True)
                if box.currentIndex() in range(1,11):box.setCurrentIndex(12)
            if i==3:
                box.setCurrentIndex(0);box.hide()
            else:form.addRow(name,box)
            self.boxes.append(box)
        form.addRow(QLabel("进入「整件搭配」自由组合衣袖和裙裤。\n打底预览只影响左侧画面。"))
        self.outfit_note=QLabel("原画保留原有动作和外观。")
        self.outfit_note.setWordWrap(True)
        form.addRow(self.outfit_note)
        self.boxes[0].currentIndexChanged.connect(self.suit_changed)
        self.boxes[3].activated.connect(self.shoe_changed)
        page=QWidget();self.tabs.addTab(page,"部件贴图")
        f=QFormLayout(page)
        self.part=QComboBox();self.part.addItems(PARTS);self.part.setCurrentText("胸部")
        self.level=QComboBox();self.level.addItems(LAYERS)
        self.level.setCurrentIndex(1)
        self.level.setToolTip("基础部件 → 衣物 → 外层配件。每层独立保存。")
        f.addRow("部位",self.part)
        self.style_box=QComboBox()
        self.style_box.addItems(["跟随套装"]+OPTIONS["套装"][1:12])
        self.style_box.activated.connect(self.change_style)
        self.style_box.hide()
        f.addRow("图层",self.level)
        self.mark=QCheckBox("预览部件范围");self.mark.setChecked(True);f.addRow(self.mark)
        self.status=QLabel();self.status.setWordWrap(True);f.addRow(self.status)
        row=QHBoxLayout()
        for label,fn in [("导入 PNG",self.pick),("移除此层",self.remove)]:
            b=QPushButton(label);b.clicked.connect(fn);row.addWidget(b)
        f.addRow(row)
        export=QPushButton("导出当前部位模板 PNG")
        export.clicked.connect(self.export_part)
        export.setToolTip("导出内置原尺寸分区，不含自定义贴图。原画使用日常打底模板。")
        f.addRow(export)
        self.nums={}
        for pair in [[("x","水平"),("y","垂直")],[("width","宽 %"),("height","高 %")],[("angle","角度")]]:
            row=QHBoxLayout()
            for key,label in pair:
                spin=QSpinBox()
                spin.setRange(*( (10,500) if key in ("width","height") else (-180,180)))
                self.nums[key]=spin;spin.valueChanged.connect(self.modify)
                row.addWidget(QLabel(label));row.addWidget(spin)
            f.addRow(row)
        self.flip=QCheckBox("水平翻转");self.flip.toggled.connect(self.modify);f.addRow(self.flip)
        self.part.currentIndexChanged.connect(self.sync);self.level.currentIndexChanged.connect(self.sync)
        import tailor
        page=QWidget();self.tabs.addTab(page,"整件搭配")
        grid=QFormLayout(page)
        self.items36=[]
        self.library=copy.deepcopy(pet.config.get("衣料库",{}))
        values,files=tailor.settings(self.skin,self.textures)
        for i,(label,names,value) in enumerate(zip(tailor.NAMES,tailor.LISTS,values)):
            combo=QComboBox();combo.addItems(names);combo.setCurrentIndex(value)
            combo.setMinimumWidth(153)
            for info in self.library.get(label,[]):
                combo.addItem(info["name"],info)
                if info["file"]==files[i]:combo.setCurrentIndex(combo.count()-1)
            row=QHBoxLayout();row.addWidget(combo)
            button=QPushButton("导入");row.addWidget(button)
            button.clicked.connect(lambda _,n=i:self.import37(n))
            grid.addRow(label,row);self.items36.append(combo)
            combo.currentIndexChanged.connect(self.wear36)
        for i,name in enumerate(tailor.THEMES,1):
            btn=QPushButton("整套试穿 · "+name)
            btn.clicked.connect(lambda _,v=i:self.set36(v));grid.addRow(btn)
        clear=QPushButton("卸下成衣");clear.clicked.connect(lambda:self.set36(0));grid.addRow(clear)
        grid.addRow(QLabel("上衣默认搭配同款袖子，可另换袖片。\n导入正面透明 PNG，单边最多 2048 像素。\n上衣用无袖衣身，裤子保留两条裤腿，\n袖、鞋、手套各用单件。保存后跨角色可选。"))
        self.sync()
        self.suit_changed(self.boxes[0].currentIndex())
        buttons=QHBoxLayout();right.addLayout(buttons)
        for name,fn in [("恢复原画",self.reset),("取消",self.reject),("保存穿搭",self.accept)]:
            b=QPushButton(name);b.clicked.connect(fn);buttons.addWidget(b)
        b.setStyleSheet("background:#286250;color:white")
        self.clock=QTimer(self);self.clock.timeout.connect(self.show_art);self.clock.start(55)
        self.show_art()
    def shoe_changed(self,index):
        if self.selection()[0]==12 and index:
            self.items36[3].blockSignals(True)
            self.items36[3].setCurrentIndex(0)
            self.items36[3].blockSignals(False)
            self.textures["成衣"]=[w.currentIndex() for w in self.items36]
    def import37(self,i):
        from PyQt5.QtWidgets import QFileDialog,QMessageBox
        path=QFileDialog.getOpenFileName(self,"选择独立衣片","","PNG (*.png)")[0]
        if not path:return
        kind=1
        if i==2:
            from PyQt5.QtWidgets import QInputDialog
            label,ok=QInputDialog.getItem(self,"下装版型","选择版型",["裙子","长裤"],0,False)
            if not ok:return
            kind=3 if label=="长裤" else 1
        try:self.add37(i,path,kind)
        except Exception as exc:QMessageBox.warning(self,"导入失败",str(exc))
    def add37(self,i,path,kind=1):
        import tailor
        from pathlib import Path
        info={"name":"自制 · "+Path(path).stem[:14],"file":self.store_png(path),"kind":kind}
        lib=self.library.setdefault(tailor.NAMES[i],[])
        box=self.items36[i]
        if info not in lib:
            lib.append(info);box.addItem(info["name"],info)
        box.setCurrentIndex(len(tailor.LISTS[i])+lib.index(info))
        self.wear36()
    def wear36(self,*_):
        import tailor
        if self.sender()==self.items36[0] and self.items36[0].currentIndex()<3:
            sleeve=self.items36[1];sleeve.blockSignals(True)
            sleeve.setCurrentIndex(self.items36[0].currentIndex());sleeve.blockSignals(False)
        values=[];files={}
        for name,w in zip(tailor.NAMES,self.items36):
            info=w.currentData()
            values.append(info["kind"] if info else w.currentIndex())
            if info:files[name]=info["file"]
        self.textures["成衣"]=values
        self.textures["裁片"]=files
        self.boxes[0].setCurrentIndex(12)
        self.boxes[3].setCurrentIndex(0)
        self.base_only.setChecked(False)
        self.show_art()
    def set36(self,index):
        for i,w in enumerate(self.items36):
            w.blockSignals(True);w.setCurrentIndex(index+2 if i==2 and index and self.skin=="yu" else index);w.blockSignals(False)
        self.wear36()
    def suit_changed(self,index):
        self.style_box.setEnabled(index!=12 and (self.part.currentText()!="尾巴" or self.skin!="yu"))
        if index==12:
            self.outfit_note.setText("到「整件搭配」更换上衣、袖子、下装与鞋靴。旧版局部混搭暂停生效。")
            return
        self.outfit_note.setText("原画保留旧造型。请在整件搭配中试穿。" if index==0 else "已启用独立身体分区。可定格选取头发、手、衣袖等部件。\n点击整件搭配更换上衣与下装。")
    def change_style(self,index):
        key=self.part.currentText()
        if index and not self.boxes[0].currentIndex():self.boxes[0].setCurrentIndex(11)
        self.textures.setdefault(key,{})["款式"]=index
        self.sync()
    def item(self):
        return self.textures.get(self.part.currentText(),{}).get(self.level.currentText())
    def sync(self):
        self.busy=True
        key=self.part.currentText()
        self.style_box.setEnabled(self.selection()[0]!=12 and (key!="尾巴" or self.skin!="yu"))
        self.style_box.setCurrentIndex(self.textures.get(key,{}).get("款式",0))
        data=self.item() or {}
        self.status.setText("已装配 · "+data.get("name","自定义")[:22] if data else "未装配 · 透明 PNG，建议 256–1024 像素")
        for k,w in self.nums.items():
            w.setEnabled(bool(data));w.setValue(data.get(k,100 if k in ("width","height") else 0))
        self.flip.setChecked(data.get("flip",False));self.flip.setEnabled(bool(data))
        self.busy=False
    def modify(self):
        if self.busy or not self.item():return
        self.item().update({k:w.value() for k,w in self.nums.items()},flip=self.flip.isChecked())
    def template(self):
        import doll
        k=self.part.currentText()
        style=11 if self.base_only.isChecked() or self.selection()[0]==12 else self.style_box.currentIndex() or (self.selection()[0] if self.selection()[0] in range(1,11) else 11)
        return doll.patch(self.skin,style,k)[0]
    def export_part(self):
        from PyQt5.QtWidgets import QFileDialog,QMessageBox
        from body import ROOT
        pix=self.template()
        if pix.isNull():
            QMessageBox.information(self,"部件模板","这套造型没有露出该部件，试试勾选「只看打底」。")
            return
        name=NAMES[self.skin]+"_"+self.part.currentText()+".png"
        path=QFileDialog.getSaveFileName(self,"导出透明模板",str(ROOT/name),"PNG (*.png)")[0]
        if path and not pix.save(path,"PNG"):QMessageBox.warning(self,"导出失败","无法写入所选文件。")
    def pick(self):
        from PyQt5.QtWidgets import QFileDialog,QMessageBox
        path=QFileDialog.getOpenFileName(self,"导入部件贴图","","透明 PNG (*.png)")[0]
        if not path:return
        try:self.install(path)
        except Exception as exc:QMessageBox.warning(self,"导入失败",str(exc))
    def install(self,path):
        from pathlib import Path
        filename=self.store_png(path)
        self.textures.setdefault(self.part.currentText(),{})[self.level.currentText()]={"file":filename,"name":Path(path).stem}
        self.sync()
    def store_png(self,path):
        from pathlib import Path
        from PyQt5.QtGui import QImageReader
        from body import ROOT
        import hashlib
        path=Path(path)
        reader=QImageReader(str(path),"png".encode())
        sz=reader.size()
        if not sz.isValid() or sz.isEmpty() or max(sz.width(),sz.height())>2048 or path.stat().st_size>16000000:
            raise ValueError("请选择不超过 2048 × 2048 的透明 PNG")
        im=reader.read()
        if im.isNull() or not im.hasAlphaChannel():raise ValueError("需要带透明通道的 PNG")
        import doll
        from PyQt5.QtGui import QImage
        rgba=im.convertToFormat(QImage.Format_RGBA8888)
        b=doll.bounds(doll.array(rgba)[:,:,3]>60)
        if not b or min(b[2]-b[0],b[3]-b[1])<3:raise ValueError("未检测到完整的衣片")
        target=ROOT/"部件贴图";target.mkdir(exist_ok=True)
        filename=hashlib.sha256(path.read_bytes()).hexdigest()+".png"
        if not (target/filename).exists() and not im.save(str(target/filename),"PNG"):raise OSError("图片未保存")
        return filename
    def remove(self):
        self.textures.get(self.part.currentText(),{}).pop(self.level.currentText(),None)
        self.sync()
    def reset(self):
        import tailor
        for w,v in zip(self.items36,tailor.defaults(self.skin)):
            w.blockSignals(True);w.setCurrentIndex(v);w.blockSignals(False)
        self.base_only.setChecked(False)
        self.textures.clear();self.sync()
        for b in self.boxes:b.setCurrentIndex(0)
    def selection(self):return [b.currentIndex() for b in self.boxes]
    def show_art(self):
        import body,doll
        if not self.freeze.isChecked():self.timer_value+=.055
        t=self.timer_value
        act=self.demo.currentText()
        suit=self.selection()[0]
        focus=self.part.currentText()
        self.hit=None
        if suit or act in ("走路","拖拽","攀爬","窗沿","桌边","背面","浇水","卧床") or self.base_only.isChecked():
            choice=self.selection()
            if not choice[0] and act=="拖拽":choice[0]=12
            pix,self.hit=doll.render(self.skin,act,t,t*4,1,choice,self.textures,2,self.base_only.isChecked())
            if self.tabs.currentIndex()==1 and self.mark.isChecked() and focus in self.hit.boxes:
                q=QPainter(pix)
                q.setTransform(self.hit.poses[doll.groups(focus)])
                x,y,w,h,_=self.hit.boxes[focus]
                q.setPen(QPen(C("#ffbb52"),1,Qt.DashLine))
                q.setBrush(C(255,199,104,38))
                q.drawRoundedRect(R(x-w/2-1,y-h/2-1,w+2,h+2),2,2)
                q.end()
            pix.setDevicePixelRatio(1)
        else:
            self.original_parts=body.skeleton(self.skin,act,t,t*4,False)
            pix=render(self.pet.motion,self.skin,act,t,self.pet.config,self.selection(),custom=self.textures)
            if self.tabs.currentIndex()==1 and self.mark.isChecked():
                x,y,w,h,a=body.skeleton(self.skin,act,t,t*4,False)[focus]
                q=QPainter(pix);q.setPen(QPen(C("#f5b246"),1,Qt.DashLine));q.translate(x,y);q.rotate(a)
                q.drawRect(R(-w/2,-h/2,w,h));q.end()
        import kinetic
        if not hasattr(self,"track"):self.track=kinetic.Transition()
        if not self.base_only.isChecked():
            ratio=pix.width()//220
            pix,self.hit=kinetic.animate(self.track,self.skin,act,t,t*4,1,self.selection(),self.textures,ratio,pix,self.hit)
            pix.setDevicePixelRatio(1)
        self.art.setPixmap(pix.scaled(self.art.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
    def done(self,result):
        self.clock.stop()
        super().done(result)

def render(m,skin,act,t,config,choice=None,direction=1,custom=None):
    phase=t*4
    if skin=="yu" or act in ("攀爬","窗沿"):base=m.cast.frame(skin,t,act,phase,direction,t)
    else:base=(m.sprite if skin=="classic" else m.forest).frame(t,act,"平静",float(t%3.6<.11),0,phase,direction,60,t)
    return dress(base,skin,act,t,phase,direction,config,m,choice,custom,True)

