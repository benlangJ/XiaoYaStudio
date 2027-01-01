"""角色独立的整身行为图集。"""
import hashlib,random,re,time
from functools import lru_cache
from pathlib import Path
from PyQt5.QtCore import Qt,QTimer
from PyQt5.QtGui import QImageReader,QImage,QPixmap
from PyQt5.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QLineEdit,QCheckBox,
    QPushButton,QFileDialog,QMessageBox,QSpinBox,QListWidget,QFormLayout)
from cast import NAMES
import doll
ROOT=Path(__file__).resolve().parent/"自定义行为"
HELP="""每个动作一张透明 PNG，4 列 × 2 行，共 8 帧。
整图尺寸 880 × 520 或 1760 × 1040 像素。
每格 220 × 260 或 440 × 520，先从左到右，再从上到下。
人物居中，脚底对齐格内高度的 97%，四边留透明空隙。
请画好整个人物、衣服与饰品。自定义帧不叠加其他配饰。

选择角色后导入，输入名称，再点保存。默认循环 3 次。
勾选空闲播放后，会和日常动作轮流随机出现。
关键词按逗号分隔，命中任意一个即可，间隔至少 45 秒。
开启标题匹配时只检查前台窗口标题。可另选读取可见文档
的开头 1200 字，限系统支持的程序，隐私窗口会跳过。
自动触发需要开启「动态立绘」与「自主移动与互动」。
移除行为只取消绑定，原图和本地副本都保留。"""

def rows(p):
    return p.config.get("actions40",{}).get(p.touch.skin,[])

def decode(path):
    r=QImageReader(str(path),b"png")
    size=r.size()
    if (size.width(),size.height()) not in ((880,520),(1760,1040)) or Path(path).stat().st_size>12000000:
        raise ValueError("需要 880 × 520 或 1760 × 1040 的 4 × 2 透明 PNG。")
    im=r.read()
    if im.isNull() or not im.hasAlphaChannel():raise ValueError("缺少透明通道。")
    im=im.convertToFormat(QImage.Format_RGBA8888)
    alpha=doll.array(im)[:,:,3]
    w,h=im.width()//4,im.height()//2
    result=[]
    for i in range(8):
        x,y=i%4*w,i//4*h
        a=alpha[y:y+h,x:x+w]
        if (a>60).sum()<20 or a.min()>20:raise ValueError(f"第 {i+1} 格为空或没有透明背景。")
        result.append(QPixmap.fromImage(im.copy(x,y,w,h)).scaled(220,260,Qt.IgnoreAspectRatio,Qt.SmoothTransformation))
    return result

def install(path):
    decode(path)
    data=Path(path).read_bytes()
    name=hashlib.sha256(data).hexdigest()+".png"
    ROOT.mkdir(exist_ok=True)
    if not (ROOT/name).is_file():(ROOT/name).write_bytes(data)
    return name

@lru_cache(10)
def frames(name):
    if not re.fullmatch("[a-f0-9]{64}.png",name) or Path(name).name!=name:return ()
    try:return decode(ROOT/name)
    except (ValueError,OSError):return ()

def play(m,row):
    if not frames(row["file"]):return False
    m.custom=row
    m.play("自定·"+row["name"],24/row["fps"])
    return True

def idle(m):
    choices=[r for r in rows(m.p) if r["idle"]]
    if not choices or getattr(m.p.companion,"target",None):return False
    if getattr(m,"skip_custom",False):
        m.skip_custom=False
        return False
    m.skip_custom=play(m,random.choice(choices))
    return m.skip_custom

def match(items,title):
    return next((r for r in items if any(w.casefold() in title.casefold() for w in r["keys"] if w)),None)

class Actions(QDialog):
    def __init__(self,p):
        super().__init__(p);self.pet=p;self.skin=p.touch.skin
        self.setWindowTitle(NAMES[self.skin]+" · 自定义行为")
        self.setStyleSheet("QDialog{background:#faf7ef} QWidget{color:#224c40;font:10pt 'Microsoft YaHei'} QPushButton,QLineEdit,QSpinBox,QListWidget{background:white;padding:6px;border:1px solid #c2d7ca;border-radius:6px} QPushButton:hover{background:#e4efe8} QPushButton#primary{background:#286351;color:white}")
        main=QHBoxLayout(self);left=QVBoxLayout();right=QVBoxLayout();main.addLayout(left);main.addLayout(right)
        self.preview=QLabel("等待导入图集");self.preview.setFixedSize(220,260);self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setStyleSheet("background:#e6eee6;border-radius:12px")
        left.addWidget(self.preview);self.list=QListWidget();left.addWidget(self.list)
        def buttons(*items):
            bar=QHBoxLayout();right.addLayout(bar)
            for label,fn in items:
                b=QPushButton(label);b.clicked.connect(fn);bar.addWidget(b)
                if label=="保存":b.setObjectName("primary")
                if label=="？":b.setToolTip("查看图集规格和自动触发说明")
        buttons(("新建",self.new),("导入 8 帧 PNG",self.pick),("？",self.help))
        form=QFormLayout();right.addLayout(form)
        self.name=QLineEdit();self.name.setMaxLength(20);form.addRow("动作名称",self.name)
        self.fps=QSpinBox();self.fps.setRange(3,16);form.addRow("每秒帧数",self.fps)
        self.keys=QLineEdit();self.keys.setPlaceholderText("例如 论文，音乐，游戏");form.addRow("触发词",self.keys)
        self.idle=QCheckBox("空闲时随机播放");right.addWidget(self.idle)
        right.addWidget(QLabel("适用于当前角色的所有自定义行为"))
        self.titles=QCheckBox("匹配前台窗口标题");self.docs=QCheckBox("同时匹配可见文档内容（本机处理）")
        prefs=p.config.get("triggers40",{}).get(self.skin,{})
        self.titles.setChecked(prefs.get("title",False));self.docs.setChecked(prefs.get("doc",False))
        self.docs.setEnabled(self.titles.isChecked());self.titles.toggled.connect(self.docs.setEnabled)
        right.addWidget(self.titles);right.addWidget(self.docs)
        right.addWidget(QLabel("点击保存应用设置。手动播放会关闭本窗口。"))
        right.addStretch();buttons(("移除",self.remove),("播放",self.run),("保存",self.save))
        self.list.currentRowChanged.connect(self.select)
        self.timer=QTimer(self);self.timer.timeout.connect(self.show_frame)
        self.fps.valueChanged.connect(lambda n:self.timer.setInterval(round(1000/n)))
        self.refresh(0)
    def help(self):
        QMessageBox.information(self,"行为图集与自动触发",HELP)
    def refresh(self,i):
        self.list.clear();self.list.addItems([r["name"] for r in rows(self.pet)])
        if 0<=i<self.list.count():self.list.setCurrentRow(i)
        else:self.new()
    def new(self):
        self.list.setCurrentRow(-1);self.select(-1)
    def select(self,i):
        r=rows(self.pet)[i] if i>=0 else {}
        self.name.setText(r.get("name",""));self.idle.setChecked(r.get("idle",True))
        self.keys.setText("，".join(r.get("keys",[])));self.fps.setValue(r.get("fps",8))
        self.file=r.get("file","");self.index=0;self.timer.start(round(1000/self.fps.value()));self.show_frame()
    def pick(self):
        path=QFileDialog.getOpenFileName(self,"选择整身动作图集","","PNG (*.png)")[0]
        if not path:return
        try:self.file=install(path)
        except Exception as e:QMessageBox.warning(self,"导入失败",str(e));return
        if not self.name.text():self.name.setText(Path(path).stem)
        self.show_frame()
    def show_frame(self):
        seq=frames(self.file)
        if seq:self.preview.setPixmap(seq[self.index%8]);self.index+=1
        else:self.preview.setText("请选择 4 × 2 透明图集")
    def record(self):
        if not self.name.text().strip() or not frames(self.file):
            QMessageBox.warning(self,"行为","请先填写名称并导入有效图集。");return
        return dict(name=self.name.text().strip(),file=self.file,fps=self.fps.value(),idle=self.idle.isChecked(),
            keys=[w.strip()[:48] for w in re.split("[,，、;；]",self.keys.text()) if w.strip()][:16])
    def persist(self):
        from oc import save_json,CONFIG_FILE
        p=self.pet
        p.config.setdefault("triggers40",{})[self.skin]=dict(title=self.titles.isChecked(),doc=self.docs.isChecked() and self.titles.isChecked())
        for other in p.partners:
            for key in ("actions40","triggers40"):other.config[key]=p.config[key]
        save_json(CONFIG_FILE,p.config)
    def save(self):
        r=self.record()
        if not r:return
        data=self.pet.config.setdefault("actions40",{}).setdefault(self.skin,[])
        i=self.list.currentRow()
        if any(j!=i and old["name"]==r["name"] for j,old in enumerate(data)):
            QMessageBox.warning(self,"名称重复","请选择原行为修改，或使用新名称。");return
        if i<0:i=len(data);data.append(r)
        else:data[i]=r
        self.persist();self.refresh(i)
    def remove(self):
        i=self.list.currentRow()
        if i>=0 and QMessageBox.question(self,"移除行为","移除当前行为？原图将保留。")==QMessageBox.Yes:
            rows(self.pet).pop(i);self.persist();self.refresh(0)
    def run(self):
        r=self.record()
        if r:
            self.pet.ledge.stop();self.pet.companion.target=None;self.pet.is_sleeping=False
            self.pet.config["animated"]=True;play(self.pet.motion,r);self.accept()
