from datetime import datetime
from PyQt5.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QTabWidget,QWidget,QLabel,
    QPushButton,QComboBox,QSpinBox,QListWidget,QMessageBox,QInputDialog,QLineEdit)
from PyQt5.QtCore import Qt
from .personality import get_personality
from .adaptation import prefs

class Center(QDialog):
    def __init__(self,p):
        super().__init__(p)
        self.m=p.mind;self.s=self.m.s;self.k=p.touch.skin
        person=get_personality(self.k)
        self.setWindowTitle(person.name+" · 陪伴中心")
        self.resize(820,610)
        self.setStyleSheet("QDialog{background:#f7f5ed} QWidget{font:10pt 'Microsoft YaHei';color:#214d42} QListWidget,QLineEdit,QSpinBox,QComboBox,QPushButton{background:#fffefa;padding:6px;border:1px solid #cbd7cd;border-radius:5px} QPushButton:hover{background:#d9e9df} QListWidget::item:selected{background:#c7e7d7;color:#163828}")
        root=QVBoxLayout(self)
        header=QLabel("<b>"+person.name+"</b>　"+person.expression+"　·　人格 v"+str(person.version))
        root.addWidget(header)
        pad=self.m.pad(self.k)
        root.addWidget(QLabel("愉悦 %+.2f　活力 %+.2f　掌控感 %+.2f　 ·　虚拟状态模拟"%pad))
        self.tabs=tabs=QTabWidget();root.addWidget(tabs)
        def tab(name):
            w=QWidget();tabs.addTab(w,name);return QVBoxLayout(w)
        def buttons(layout,items):
            bar=QHBoxLayout();layout.addLayout(bar)
            for title,fn in items:
                b=QPushButton(title);b.clicked.connect(fn);bar.addWidget(b)
        a=tab("记忆与经历")
        a.addWidget(QLabel("仅显示当前角色的本地记忆。删除后停止使用，聊天记录仍可在历史菜单中单独清理。"))
        self.mem=QListWidget();a.addWidget(self.mem)
        self.detail=QLabel();self.detail.setWordWrap(True);a.addWidget(self.detail)
        self.mem.currentRowChanged.connect(self.describe)
        buttons(a,[("删除选中记忆",self.remove),("清空本角色记忆与学习数据",self.clear)])
        b=tab("主动交流")
        b.addWidget(QLabel("当前角色的主动交流偏好"))
        self.freq=QComboBox();self.freq.addItems(["正常","少说","积极","暂停"])
        self.freq.setCurrentText(prefs(self.s,self.k).get("主动","正常"));b.addWidget(self.freq)
        b.addWidget(QLabel("全体角色的勿扰时段（本机时间，起止相同表示不限制）"))
        self.hours=[];bar=QHBoxLayout();b.addLayout(bar)
        for hour in self.s.get("*","quiet",[23,7]):
            w=QSpinBox();w.setRange(0,23);w.setSuffix(" 时");w.setValue(hour);bar.addWidget(w);self.hours.append(w)
        feedback=self.s.get(self.k,"feedback",{})
        b.addWidget(QLabel(f"互动反馈观察 {feedback.get('count',0)} 次　置信度 {feedback.get('confidence',0):.0%}"))
        b.addWidget(QLabel("暂停只影响主动发言。还可以说“别打扰我”或“恢复主动聊天”。\n右键 → 行为中的主动聊天总开关也需要开启。"))
        b.addStretch();buttons(b,[("保存交流偏好",self.save)])
        c=tab("学习与审核")
        self.version=QLabel();c.addWidget(self.version)
        self.samples=QListWidget();c.addWidget(self.samples)
        self.answer=QLineEdit();self.answer.setPlaceholderText("先选样本，在这里填写正确回答");c.addWidget(self.answer)
        self.samples.currentRowChanged.connect(self.select)
        buttons(c,[("新增问答",self.add),("审核通过并生效",self.review),("移除样本",self.drop),("一键训练",self.train)])
        info=QLabel("聊天时说“应该回答：……”可纠正上一问。通过后立即加入本角色语料，删除会同时撤下原句和关联回复。训练用于识别相似问法。")
        info.setWordWrap(True);c.addWidget(info)
        from .training_ui import Training
        from .trainer44 import Trainer
        if not hasattr(p,"trainer"):p.trainer=Trainer(p)
        self.training=Training(p.trainer,self.k);tabs.addTab(self.training,"训练与效果")
        self.refresh()
    def add(self):
        q,ok=QInputDialog.getText(self,"新增问答","想教给我的问题")
        if not ok or not q.strip():return
        a,ok=QInputDialog.getText(self,"新增问答","正确回答（确认后加入待审核）")
        if not ok:return
        from .learning import norm
        if not norm(q) or not a.strip() or len(q)>160 or len(a)>240:
            QMessageBox.warning(self,"新增","请填写有效问题和回答，分别不超过160字和240字");return
        with self.s.db:self.m.learn.collect(self.k,q,a,"手动添加")
        self.refresh()
    def refresh(self):
        self.mem.clear();self.rows=self.s.rows(self.k)
        for r in self.rows:
            self.mem.addItem(f"{r['kind']}　{r['status']}　{r['due'] or ''}　{r['topic']}　{r['content'][:36]}")
        self.mem.setCurrentRow(0);self.describe(self.mem.currentRow())
        self.version.setText(f"已生效 {len(self.m.learn.approved(self.k))} 条　·　选中一条问答可修改下方回答，待审核内容不训练")
        self.training.refresh()
        self.samples.clear();self.examples=self.m.learn.samples(self.k)
        for r in self.examples:self.samples.addItem(r["status"]+"　"+r["source"]+"　"+r["question"])
        self.samples.setCurrentRow(0)
    def describe(self,i):
        self.detail.setTextFormat(Qt.PlainText)
        if i<0:self.detail.setText("暂无记忆。试试告诉我“明天我要参加面试”。");return
        r=self.rows[i]
        self.detail.setText(datetime.fromtimestamp(r["updated"]).strftime("%Y-%m-%d %H:%M")+"　"+r["source"]+f"　可信度 {r['confidence']:.0%}\n"+r["content"])
    def remove(self):
        i=self.mem.currentRow()
        if i>=0 and QMessageBox.question(self,"删除","删除选中的记忆？")==QMessageBox.Yes:
            self.s.forget(self.k,self.rows[i]["id"]);self.refresh()
            self.freq.setCurrentText(prefs(self.s,self.k).get("主动","正常"))
    def clear(self):
        if QMessageBox.question(self,"清空","清空本角色的记忆、习惯、情绪、样本和版本？此操作不能撤销。")==QMessageBox.Yes:
            self.s.forget(self.k);self.refresh();self.freq.setCurrentText("正常")
    def save(self):
        with self.s.db:
            self.s.store(self.k,"用户偏好","主动",self.freq.currentText(),"用户设置")
            self.s.set("*","quiet",[x.value() for x in self.hours])
        self.accept()
    def select(self,i):
        self.answer.setText(self.examples[i]["answer"] if i>=0 else "")
    def review(self):
        i=self.samples.currentRow()
        if i<0:return
        try:self.m.learn.review(self.k,self.examples[i]["id"],self.answer.text())
        except ValueError as e:QMessageBox.warning(self,"审核",str(e))
        self.refresh()
    def drop(self):
        i=self.samples.currentRow()
        if i<0:return
        q=self.examples[i]["question"]
        if self.m.learn.exact(self.k,q) and QMessageBox.question(self,"移除","同时移除已生效的回答和待审核修改？")!=QMessageBox.Yes:return
        self.m.learn.drop(self.k,q)
        self.refresh()
    def train(self):
        self.tabs.setCurrentWidget(self.training)
        self.training.start()
