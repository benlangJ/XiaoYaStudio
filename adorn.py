"""配饰编辑器只写入配件字段，旧衣物数据原样保留。"""
from copy import deepcopy
from PyQt5.QtWidgets import (QDialog,QLabel,QComboBox,QPushButton,QSpinBox,QCheckBox,
    QFormLayout,QHBoxLayout,QVBoxLayout,QFileDialog,QMessageBox)
from PyQt5.QtCore import Qt,QTimer
from cast import NAMES
from wardrobe import Closet
import body,frames40

class Decor(QDialog):
    def __init__(self,pet):
        super().__init__(pet)
        self.skin=pet.touch.skin
        self.textures=deepcopy(pet.config.get("part_textures",{}).get(self.skin,{}))
        self.setWindowTitle(NAMES[self.skin]+"  ·  角色配饰")
        self.setStyleSheet("QDialog{background:#f7f4ea} QWidget{font:10pt 'Microsoft YaHei';color:#254b41} QPushButton,QComboBox,QSpinBox{background:white;border:1px solid #cedacf;border-radius:6px;padding:6px} QPushButton:hover{background:#e2ece3} QPushButton#save{background:#25644f;color:white}")
        main=QHBoxLayout(self);main.setSpacing(20);main.setContentsMargins(20,20,20,20)
        preview=QVBoxLayout();main.addLayout(preview)
        self.art=QLabel();self.art.setFixedSize(308,364)
        self.art.setStyleSheet("background:#e7ede3;border-radius:14px")
        preview.addWidget(self.art)
        self.demo=QComboBox()
        for name,seq in (("待机",[0]),("转身",[0,1,2,3,4,3,2,1]),("向左走",[5,6,7,8]),("向右走",[5,6,7,8]),
                         ("攀爬",[10,11,12,13,14,13,12,11]),("提起",[15]),("落地",[16,17,18,0]),("正坐",[0]),("侧坐",[0]),("读书",[24,25]),("浇水",[26,27]),("挥手",[19])):
            self.demo.addItem(name,seq)
        preview.addWidget(self.demo)
        right=QVBoxLayout();main.addLayout(right)
        right.addWidget(QLabel("<b>为 "+NAMES[self.skin]+" 添加配饰</b>"))
        right.addWidget(QLabel("每个部位一件 · 透明 PNG 最长边 2048 像素"))
        self.part=QComboBox();self.part.addItems([n for n in body.PARTS if n!="尾巴" or self.skin!="yu"])
        right.addWidget(self.part)
        self.name=QLabel();right.addWidget(self.name)
        def row(*actions):
            bar=QHBoxLayout();right.addLayout(bar)
            for title,func in actions:
                button=QPushButton(title);button.clicked.connect(func);bar.addWidget(button)
                if title=="保存配饰":button.setObjectName("save")
        self.presets=QComboBox()
        self.presets.addItem("选择内置配饰…")
        for name,index,part,dx,dy,size in [
            ("羽毛贝雷帽",0,"头发",0,-8,130),("星夜礼帽",1,"头发",0,-10,135),
            ("雏菊花冠",2,"头发",0,-4,140),("松针毛线帽",3,"头发",0,-7,145),
            ("红丝绒蝴蝶结",4,"胸部",0,-10,65),("针织围巾",5,"胸部",0,-9,110),
            ("月牙项链",6,"胸部",0,0,86),("星芒胸针",11,"左肩膀",0,2,90),
            ("旅行挎包",12,"腰",19,7,98),("黄铜望远镜",13,"右手",0,3,164),
            ("雏菊花篮",14,"左手",0,8,197),("猫爪手套",15,"右手",0,0,133)]:
            self.presets.addItem(name,(index,part,dx,dy,size))
        self.presets.activated.connect(self.equip)
        right.addWidget(self.presets)
        row(("导入 PNG",self.pick),("移除本件",self.remove))
        grid=QFormLayout();right.addLayout(grid);self.controls={}
        for key,title,a,b in (("width","宽度 %",10,250),("height","高度 %",10,250),("x","水平偏移",-90,90),("y","垂直偏移",-90,90),("angle","旋转角度",-180,180)):
            c=QSpinBox();c.setRange(a,b);grid.addRow(title,c);self.controls[key]=c
            c.valueChanged.connect(self.change)
        self.flip=QCheckBox("左右翻转");self.flip.toggled.connect(self.change);right.addWidget(self.flip)
        right.addStretch()
        row(("取消",self.reject),("保存配饰",self.accept))
        self.part.currentTextChanged.connect(self.sync)
        self.tick=0;self.sync()
        self.timer=QTimer(self);self.timer.timeout.connect(self.preview);self.timer.start(155)
        self.demo.currentIndexChanged.connect(self.preview)
    def equip(self,i):
        if not i:return
        pin,part,x,y,size=self.presets.itemData(i)
        self.textures.setdefault(part,{})["配件"]=dict(pin=pin,name=self.presets.itemText(i),x=x,y=y,width=size,height=size)
        self.part.setCurrentText(part);self.presets.setCurrentIndex(0);self.sync()
    def entry(self):
        return self.textures.get(self.part.currentText(),{}).get("配件",{})
    def pick(self):
        path=QFileDialog.getOpenFileName(self,"导入配饰","","PNG (*.png)")[0]
        if not path:return
        try:self.install(path)
        except Exception as exc:QMessageBox.warning(self,"导入失败",str(exc).replace("衣片","配饰"))
    def install(self,path):
        from pathlib import Path
        file=Closet.store_png(self,path)
        self.textures.setdefault(self.part.currentText(),{})["配件"]={"file":file,"name":Path(path).stem}
        self.sync()
    def remove(self):
        self.textures.get(self.part.currentText(),{}).pop("配件",None)
        self.sync()
    def sync(self):
        d=self.entry();self.name.setText(d.get("name","尚未添加")[:22])
        for k,c in self.controls.items():
            c.blockSignals(True);c.setValue(d.get(k,100 if k in ("width","height") else 0));c.blockSignals(False);c.setEnabled(bool(d))
        self.flip.blockSignals(True);self.flip.setChecked(d.get("flip",False));self.flip.blockSignals(False);self.flip.setEnabled(bool(d))
        self.preview()
    def change(self):
        d=self.entry()
        if d:
            d.update({k:c.value() for k,c in self.controls.items()});d["flip"]=self.flip.isChecked()
        self.preview()
    def preview(self):
        seq=self.demo.currentData()
        if self.demo.currentText() in ("正坐","侧坐"):
            from seated41 import seat
            pix,_=seat(self.skin,self.demo.currentText()=="侧坐",self.tick*.155,self.textures)
        else:
            pix,_=frames40.paint(self.skin,seq[self.tick%len(seq)],-1 if self.demo.currentText()=="向左走" else 1,self.tick*.155,self.textures,hit=False)
        self.art.setPixmap(pix.scaled(self.art.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
        self.tick+=1
