"""桌宠内的规则、蒙版和帮助窗口。"""
import json
from pathlib import Path
from PyQt5.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QListWidget,
    QPushButton,QComboBox,QSpinBox,QPlainTextEdit,QTabWidget,QWidget,QLabel,
    QMessageBox,QFileDialog,QTextBrowser,QLineEdit,QInputDialog)
from PyQt5.QtCore import Qt,QRect,QPoint
from PyQt5.QtGui import QPixmap,QPainter,QColor,QImage
from interaction import ZONES,COLORS,PERIOD,MOOD,LABELS,ACTIONS,validate,atomic,mask_for,ROOT,defaults,choose,register,zone_rules

def button(layout,name,fn):
    b=QPushButton(name)
    b.clicked.connect(lambda checked=False:fn())
    layout.addWidget(b)
    return b

def select(items):
    c=QComboBox()
    c.addItems(items)
    return c

class MapView(QLabel):
    def __init__(self,t,selector):
        super().__init__()
        self.selector=selector
        self.skin=t.skin
        self.mask=(t.dynamic if t.dynamic is not None and not Path("mask_"+t.skin+".png").exists() else t.mask).copy()
        # QLabel 换帧后会释放旧 QPixmap。编辑期间只持有自有快照。
        current=t.pet.image_label.pixmap()
        if current is not None and not current.isNull():
            self.base=current.copy()
        else:
            self.base=QPixmap(220,260)
            self.base.fill(Qt.transparent)
        self.setFixedSize(330,390)
        self.setCursor(Qt.CrossCursor)
        self.first=None
        self.undo=[]

    def paintEvent(self,e):
        p=QPainter(self)
        p.fillRect(self.rect(),QColor("#e5f1ec"))
        p.drawPixmap(self.rect(),self.base)
        p.setOpacity(.44)
        p.drawImage(self.rect(),self.mask)
        p.setOpacity(1)
        if self.first is not None:
            p.setPen(Qt.black)
            p.drawRect(QRect(self.first,self.end).normalized())
        p.end()

    def mousePressEvent(self,e):
        self.first=self.end=e.pos()
    def mouseMoveEvent(self,e):
        self.end=e.pos()
        self.update()
    def mouseReleaseEvent(self,e):
        if self.first is None:return
        self.undo=(self.undo+[self.mask.copy()])[-30:]
        q=QPainter(self.mask)
        q.setCompositionMode(QPainter.CompositionMode_Source)
        color=QColor(COLORS[self.selector.currentIndex()]) if self.selector.currentIndex()<len(COLORS) else Qt.transparent
        q.fillRect(QRect(self.first/1.5,e.pos()/1.5).normalized(),color)
        q.end()
        self.first=None
        self.update()

GUIDE={
"自定义行为":"右键 → 行为 → 自定义行为与图集。点问号查看透明 PNG 模板要求。可按角色设置空闲随机播放、前台标题和文档触发词。",
"语音输入":"按 Ctrl+Alt+V 或点击输入框下的语音按钮，等出现正在听后说一句话。再按一次取消。快捷键占用时尝试 Ctrl+Alt+J，以输入框提示为准。SenseVoice 在本机识别普通话。右键 → 声音 → 听写设置与错词修正，可关闭自动发送、设置等待时间，或填写经常识别错误的人名。在线聊天开启时，发送的文字会交给已配置的 API。",
"审核与训练":"右键 → 互动 → 学习与审核。点新增问答，或在聊天中说“应该回答：……”纠正上一问。选中样本，确认正确回答，点审核通过并生效。原句立即可用，也能在语料中搜“审核 · ”。点一键训练可训练本角色的 Transformer，换个问法试问。曲线可悬停查看每轮损失。默认电脑空闲 5 分钟自动训练有变化的审核语料，可在训练与效果里调整或关闭。独立测试题用 | 分隔问答，不参与训练。未通过保留原版。回滚只换模型，已审核原句不受影响。",
"Brain 2.0":"启动只显示主角。右键外观选三人同屏，本次退出后恢复单人。互动里打开陪伴中心可查看和删除每位角色的记忆，控制主动交流和审核学习样本。记忆按本机日期回访，默认 23 时到次日 7 时保持安静。说“别打扰我”可暂停主动说话，说“恢复主动聊天”可恢复。状态条展示模拟情绪，旧好感档案不再参与判断。",
"V4.1 坐姿与同伴":"右键 → 互动 → 小芽的动作 → 正坐或侧坐。行为菜单里也可以选择正坐或侧坐到窗沿。配饰窗口可选择两种坐姿预览。按住 Ctrl 滚动滚轮改变当前角色尺寸。外观里勾选三人同屏，互动里点伙伴一起玩或打开伙伴自主互动。",
"V4.0 整身动画":"右键 → 外观 → 角色配饰。选身体部位，导入透明 PNG，调整大小与位置，切换动作检查效果。每个部位可以放一件配饰。保存后同步到小屋。原来的换装与配色已停用，旧文件保留。快速左右拖动后停住可看惯性摆动，普通松手会屈膝起身。",
"拖放与主动聊天":"慢慢拖到窗口上边或可识别的横边后松手坐下，放在窗口或屏幕侧边会攀爬。快速甩出保留抛掷。窗口感知开启时，会在本机检测屏幕横向边缘，图像不存盘。主动找我聊天可单独关闭，开启还需打开自主移动与互动。",
"四季小屋":"在房间顶部选择角色和季节。点击书桌翻书、花盆浇花、窗户看风景、地毯跳舞、床铺睡觉或床头灯切换夜灯。手动安排时，已占用位置的伙伴会让出位置。随月份模式按北半球四季切换。关闭自主生活可以固定位置。",

"V3.3 常用入口":"角色输入框下的「语料」可编辑当前角色的自定义回复。点「配饰」添加小饰品。「房间」里可以点击桌子、窗户、花盆、床和地毯。关闭房间暂停室内活动。把鼠标放到状态条，可以查看最近一次多任务判断。",
"双语朗读":"右键打开声音菜单，进入音色库，选择中英双语。第一次合成较慢。可输入常用名字和术语试听，读音替换每行一个，例如 AI=人工智能。只影响语音。保存后需勾选语音朗读。",
"新版入门":"右键「外观」有小芽、森林学者、屿川。勾选「三人同屏」可以同时出现，右键伙伴切换为主角进行聊天。屿川的围巾沿用蒙版里的「尾巴」区域编号。角色各自保留陪伴记忆，共用触摸规则，独立保存聊天语料修改、神经音色与配饰。",
"聊天语料":"右键「互动」打开聊天语料库。左边可搜索话题、句子和回复。点新增，填写名称，例句和回复各写一行或多行，保存立即生效。选择已有话题可修改或删除。每位角色的修改分别保存为语料编辑_角色编号.json，基础模型不重新训练。直接 API 聊天使用远端回答。",
"窗口探索":"先把普通窗口还原，顶部留出至少 90 像素，侧边建议留 170 像素。右键「行为」手动攀爬或坐窗沿。角色会跟随窗口，点击可打断。自动模式需同时开启自主移动、窗口探索和动态立绘。右键「声音」可单独关闭碰撞音效。",
"圆环和声音":"在角色上右键打开六区圆环，点击中央或按 Esc 收起。声音 → 音色库与情境试听，选小芽离线中文、音色、动作、表达强度和心情，点试听即可听例句。保存后在声音菜单勾选语音朗读。选好离线音色后点分配，再保存，可让特定动作、表达强度和心情组合使用独立音色。没有指定的场景沿用主音色。静音时仍可主动试听。开启后点击角色下方的语音条可重播。声音菜单可重播上一句。动作演示和触摸会跟随表达强度或心情改变语气。",
"快速上手":"连续轻点间隔不足 0.36 秒只回应一次。快速拖动松手可以甩出，碰到当前屏幕工作区四边会回弹，停稳再松手则自然下落。右键可关闭甩动与重力。左键轻点，按住 0.7 秒再放开是长按。按下后小幅来回移动是抚摸，松手时按持续时间回应。直接拖远或 Shift 加左键可提起。右键切换外观、光标、碰撞和重力。每次启动只显示上次的主角。",
"编辑互动":"左侧选规则，右侧修改并点「应用这条」。每行一句台词，随机选一行，留空只做动作。「试播」直接演示当前内容，不加分。「新建」复制当前内容到最上方。规则从上往下匹配，只触发第一条。关闭前点「保存全部」，否则放弃草稿。",
"条件与冷却":"早晨 06–10，白天 10–19，夜晚为其余时间。心情低落低于 40，愉快至少 80。最低秒数按按住时间计。每个区域单独冷却，冷却只影响加分。模拟器使用右边的区域与事件，在已应用的规则中查找第一条匹配，时间为 24 小时制。",
"制作蒙版":"先右键切换要编辑的外观，再选蒙版页。点「新增并命名区域」后会立即保存名称和九条默认互动，三位角色共用区域名。选择区域后在图上拖框，后画的区域会覆盖已有颜色。每个外观独立保存。可导入 220×260 PNG，使用图例中的纯色，透明部分不触发。还会检查立绘本身的透明度。默认分区跟随关节。保存手绘蒙版后会使用固定分区，可点「使用动态身体分区」恢复。",
"语音和隐私":"本地触摸不发到 API。语音朗读开启时会使用所选语音引擎，在线引擎会发送朗读文本。窗口探索仅使用窗口位置。外部 API 按需开启。规则包仅保存互动条件、台词与动作，不含密钥。导入导出后请妥善保管。",
"备份与恢复":"退出程序后备份 自定义区域.json、互动规则.json、mask_*.png、陪伴记忆.sqlite3、config.json 和 chat_history.json。配置可能含密钥。V3 与 XiaoYaLive 相互独立，退出新版后可以启动旧版。"
}

class Studio(QDialog):
    def __init__(self,pet,tab=0):
        super().__init__(pet)
        self.setWindowTitle("小芽工坊   /   互动与帮助")
        self.t=pet.touch
        self.rows=[r.copy() for r in self.t.rows]
        self.resize(810,630)
        self.setStyleSheet("""QDialog,QWidget{background:#f3f7f4;color:#203a32;font:10pt 'Microsoft YaHei'}
        QListWidget,QTextBrowser,QPlainTextEdit,QLineEdit,QComboBox,QSpinBox{background:white;border:1px solid #ccddd4;padding:4px}
        QListWidget::item{padding:5px} QListWidget::item:selected{background:#276650;color:white}
        QPushButton{background:#dcece4;border:0;border-radius:5px;padding:7px 9px}
        QPushButton:hover{background:#bcdfce} QTabBar::tab{padding:9px 20px}
        QTabBar::tab:selected{background:#215c48;color:white}""")
        layout=QVBoxLayout(self)
        tabs=QTabWidget()
        layout.addWidget(tabs)
        def page(name):
            w=QWidget()
            tabs.addTab(w,name)
            return QHBoxLayout(w)
        row=page("互动规则")
        left=QVBoxLayout()
        row.addLayout(left,4)
        self.list=QListWidget()
        left.addWidget(self.list)
        bar=QHBoxLayout()
        left.addLayout(bar)
        for label,fn in [("新建",self.new),("上移",lambda:self.shift(-1)),("下移",lambda:self.shift(1)),("删除",self.remove)]:
            button(bar,label,fn)
        bar=QHBoxLayout()
        left.addLayout(bar)
        button(bar,"导入 JSON",self.load)
        button(bar,"导出 JSON",self.export)
        right=QVBoxLayout()
        row.addLayout(right,6)
        form=QFormLayout()
        right.addLayout(form)
        self.fields={}
        for k,label,options in [("zone","区域",ZONES),("event","触发方式",LABELS),("period","时段",PERIOD),("mood","心情",MOOD),("act","动作",ACTIONS)]:
            self.fields[k]=select(options)
            form.addRow(label,self.fields[k])
        for keys,labels in [(("low","high"),("表达强度下限","上限")),(("seconds","gain","cool"),("最少秒数","加分","冷却秒数"))]:
            bar=QHBoxLayout()
            right.addLayout(bar)
            for k,label in zip(keys,labels):
                w=QSpinBox()
                w.setRange(0,dict(gain=5,cool=3600,seconds=60).get(k,100))
                self.fields[k]=w
                if k in ("gain","cool"):w.hide();continue
                bar.addWidget(QLabel(label))
                bar.addWidget(w)
        self.msg=QPlainTextEdit()
        self.msg.setPlaceholderText("每行一条随机台词，留空只播放动作")
        right.addWidget(self.msg)
        bar=QHBoxLayout()
        right.addLayout(bar)
        button(bar,"试播",lambda:self.t.perform(self.values(),True))
        button(bar,"应用这条",self.apply)
        button(bar,"保存全部",self.save).setStyleSheet("background:#23634f;color:white")
        self.sim=[]
        bar=QHBoxLayout()
        right.addLayout(bar)
        for label,limit,value in [("表达强度",100,30),("心情",100,60),("时",23,14),("秒",60,1)]:
            w=QSpinBox()
            w.setRange(0,limit)
            w.setValue(value)
            self.sim.append(w)
            bar.addWidget(QLabel(label))
            bar.addWidget(w)
        button(bar,"模拟",self.simulate)
        self.status=QLabel("编辑后先应用再换行。保存全部才会写入磁盘。")
        self.status.setWordWrap(True)
        right.addWidget(self.status)
        self.list.currentRowChanged.connect(self.showrow)
        self.render(0)
        m=page("身体部件与蒙版")
        self.zone=select(ZONES+["擦除"])
        self.view=MapView(self.t,self.zone)
        m.addWidget(self.view)
        col=QVBoxLayout()
        m.addLayout(col)
        col.addWidget(QLabel("选择区域，在左图拖框标记"))
        col.addWidget(self.zone)
        button(col,"＋ 新增并命名区域",self.add_zone)
        self.legend=QListWidget()
        col.addWidget(self.legend,1)
        self.legend.currentRowChanged.connect(lambda i:self.zone.setCurrentIndex(i) if i>=0 else None)
        self.zone.currentIndexChanged.connect(self.legend.setCurrentRow)
        self.fill_legend()
        col.addWidget(QLabel("新增名称立即保存，拖框后请保存蒙版。"))
        button(col,"使用动态身体分区",self.auto_parts)
        button(col,"撤销",self.undo)
        button(col,"导入 PNG",self.importmask)
        button(col,"导出 PNG",lambda:self.savemask(False))
        button(col,"保存当前外观的蒙版",lambda:self.savemask(True))
        h=page("使用帮助")
        menu=QListWidget()
        menu.addItems(GUIDE.keys())
        text=QTextBrowser()
        h.addWidget(menu,1)
        h.addWidget(text,3)
        menu.currentTextChanged.connect(lambda name:text.setHtml(f'<h2>{name}</h2><p style="line-height:160%">'+GUIDE[name].replace("。","。<br><br>")+"</p>"))
        menu.setCurrentRow(0)
        tabs.setCurrentIndex(tab)

    def render(self,i):
        self.list.clear()
        for n,r in enumerate(self.rows,1):
            self.list.addItem(f"{n}  {r['zone']} · {r['event']}  {r['low']}–{r['high']}  {r['act']}")
        self.list.setCurrentRow(min(i,len(self.rows)-1))
    def fill_legend(self):
        self.legend.blockSignals(True)
        self.legend.clear()
        for name,color in zip(ZONES,COLORS):
            self.legend.addItem(f"■  {name}   {color}")
            self.legend.item(self.legend.count()-1).setForeground(QColor(color))
        self.legend.addItem("擦除")
        self.legend.setCurrentRow(self.zone.currentIndex())
        self.legend.blockSignals(False)

    def add_zone(self):
        name,ok=QInputDialog.getText(self,"新增区域","输入名称，例如 发卡、围巾。自动添加三档互动。")
        if not ok:return
        try:
            if len(self.rows)>1991 or len(self.t.rows)>1991:raise ValueError("规则数量不足以容纳 9 条新互动")
            register(name)
            name=ZONES[-1]
            extra=zone_rules(name)
            self.zone.insertItem(len(ZONES)-1,name)
            self.fields["zone"].addItem(name)
            self.fill_legend()
            self.zone.setCurrentText(name)
            self.rows.extend(extra)
            self.render(len(self.rows)-9)
            atomic(self.t.rules,self.t.rows+extra)
            self.t.rows.extend(r.copy() for r in extra)
        except Exception as exc:QMessageBox.warning(self,"添加区域失败",str(exc))

    def showrow(self,i):
        if i<0:return
        r=self.rows[i]
        for k,w in self.fields.items():
            if isinstance(w,QComboBox):w.setCurrentText(r[k])
            else:w.setValue(r[k])
        self.msg.setPlainText(r["msg"])
    def values(self):
        return dict(msg=self.msg.toPlainText(),**{k:w.currentText() if isinstance(w,QComboBox) else w.value() for k,w in self.fields.items()})
    def apply(self):
        i=self.list.currentRow()
        if i>=0:self.rows[i]=self.values()
        self.render(i)
        self.status.setText("草稿已应用。请保存全部。")
    def new(self):
        self.rows.insert(0,self.values())
        self.render(0)
    def remove(self):
        i=self.list.currentRow()
        if i>=0:self.rows.pop(i)
        self.render(i)
    def shift(self,d):
        i=self.list.currentRow()
        if i>=0 and 0<=i+d<len(self.rows):
            self.rows.insert(i+d,self.rows.pop(i))
            self.render(i+d)
    def simulate(self):
        a,b,h,d=[w.value() for w in self.sim]
        v=self.values()
        r=choose(self.rows,v["zone"],v["event"],d,a,b,h)
        self.status.setText(f"命中第 {self.rows.index(r)+1} 条 · {r['act']} · {r['msg'][:38]}" if r else "没有匹配的规则")
    def load(self):
        f=QFileDialog.getOpenFileName(self,"导入规则","","JSON (*.json)")[0]
        if not f:return
        try:
            if Path(f).stat().st_size>4_000_000:raise ValueError("文件过大")
            self.rows=validate(json.loads(Path(f).read_text("utf-8-sig")))
            self.render(0)
            self.status.setText("已载入草稿，保存全部会替换当前规则。")
        except Exception as e:QMessageBox.warning(self,"导入失败",str(e))
    def export(self):
        f=QFileDialog.getSaveFileName(self,"导出规则","互动备份.json","JSON (*.json)")[0]
        if f:self.save(f)
    def save(self,f=None):
        self.apply()
        try:
            validate(self.rows)
            atomic(f or self.t.rules,self.rows)
            if not f:self.t.rows=[r.copy() for r in self.rows]
            self.status.setText("已导出" if f else "保存成功，规则已生效。")
        except Exception as e:QMessageBox.warning(self,"保存失败",str(e))
    def auto_parts(self):
        file=Path("mask_"+self.t.skin+".png")
        if file.exists():
            if QMessageBox.question(self,"恢复动态分区","现有手绘蒙版将保存在同目录的备份 PNG 中，继续吗？")!=QMessageBox.Yes:return
            import time
            file.rename(file.with_name(file.stem+str(time.time_ns())+".bak.png"))
        self.t.mask=mask_for(self.t.skin)
        self.view.mask=(self.t.dynamic or self.t.mask).copy()
        self.view.update()
    def undo(self):
        if self.view.undo:
            self.view.mask=self.view.undo.pop()
            self.view.update()
    def importmask(self):
        f=QFileDialog.getOpenFileName(self,"导入","", "PNG (*.png)")[0]
        if not f:return
        im=QImage(f)
        if im.width()!=220 or im.height()!=260 or any(im.pixelColor(x,y).alpha() and im.pixelColor(x,y).name() not in COLORS for x in range(220) for y in range(260)):
            QMessageBox.warning(self,"格式错误","需要 220×260 PNG，只能使用图例颜色或透明像素。")
            return
        self.view.undo.append(self.view.mask)
        self.view.mask=im.convertToFormat(QImage.Format_ARGB32)
        self.view.update()
    def savemask(self,apply):
        f="mask_"+self.t.skin+".png" if apply else QFileDialog.getSaveFileName(self,"导出","区域.png","PNG (*.png)")[0]
        if not f:return
        tmp=Path(f+".tmp")
        try:
            if not self.view.mask.save(str(tmp),"PNG"):raise ValueError("无法写入图片")
            tmp.replace(f)
            if apply:self.t.mask=self.view.mask.copy()
            QMessageBox.information(self,"完成","蒙版保存成功。")
        except Exception as e:QMessageBox.warning(self,"保存失败",str(e))

