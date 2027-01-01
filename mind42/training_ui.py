from PyQt5.QtWidgets import (QToolTip,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QProgressBar,
    QCheckBox,QSpinBox,QTableWidget,QTableWidgetItem,QLineEdit,QInputDialog,QMessageBox,QHeaderView)
from PyQt5.QtCore import Qt,QPointF
from PyQt5.QtGui import QPainter,QColor,QPen

class Curve(QWidget):
    data=[]
    def __init__(self):
        super().__init__();self.setMouseTracking(True)
    def mouseMoveEvent(self,event):
        if not self.data:return
        index=round((event.x()-8)*(len(self.data)-1)/max(1,self.width()-16))
        step,loss,acc=self.data[max(0,min(index,len(self.data)-1))]
        QToolTip.showText(event.globalPos(),f"第 {step} 轮　损失 {loss:.6f}　训练准确率 {acc:.1%}",self)
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(),QColor("#edf4ee"))
        values=[x[1] for x in self.data]
        if not values:
            p.drawText(self.rect(),Qt.AlignCenter,"开始训练后，这里会显示每轮损失");return
        peak=max(max(values),1e-8)
        p.setPen(QPen(QColor("#197358"),2))
        for i,v in enumerate(values):
            pt=QPointF(8+i*(self.width()-16)/max(1,len(values)-1),self.height()-6-v*(self.height()-12)/peak)
            if i:p.drawLine(prev,pt)
            prev=pt

class Training(QWidget):
    def __init__(self,t,k):
        super().__init__()
        self.t=t;self.k=k;self.s=t.s
        root=QVBoxLayout(self)
        def row():
            bar=QHBoxLayout();root.addLayout(bar);return bar
        def button(bar,text,fn):
            b=QPushButton(text);b.setAutoDefault(False);b.clicked.connect(fn);bar.addWidget(b);return b
        bar=row()
        self.go=button(bar,"一键训练",self.start)
        self.go.setStyleSheet("background:#226953;color:white;padding:7px 16px")
        self.stop=button(bar,"停止",lambda:t.stop())
        self.back=button(bar,"回滚",self.rollback)
        button(bar,"设置测试题",self.tests)
        bar.addStretch()
        self.auto=QCheckBox("全角色空闲训练");self.auto.setChecked(self.s.get("*","auto44",True));bar.addWidget(self.auto)
        self.minutes=QSpinBox();self.minutes.setRange(1,120);self.minutes.setSuffix(" 分钟");self.minutes.setValue(self.s.get("*","minutes44",5));bar.addWidget(self.minutes)
        self.auto.toggled.connect(self.settings);self.minutes.valueChanged.connect(self.settings)
        def label():
            l=QLabel();l.setTextFormat(Qt.PlainText);l.setWordWrap(True);root.addWidget(l);return l
        self.status=label()
        options=row()
        self.edit_issue=button(options,"修改测试题后训练",self.fix_checks)
        self.skip_issue=button(options,"仅本次跳过冲突题并训练",self.skip_checks)
        self.skip_issue.setToolTip("保留原题，本次只使用其他有效测试和自动检查决定是否发布。")
        self.progress=QProgressBar();root.addWidget(self.progress)
        self.metrics=label()
        self.graph=Curve();self.graph.setFixedHeight(58);root.addWidget(self.graph)
        self.grade=label()
        self.table=QTableWidget(0,5);root.addWidget(self.table,1)
        self.table.setHorizontalHeaderLabels(["测试类型","问题","预期","训练前","本轮候选"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().hide();self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        bar=row();self.q=QLineEdit();self.q.setPlaceholderText("换个问法，单独测试当前 Transformer 和原句匹配");bar.addWidget(self.q)
        button(bar,"试问",self.probe);self.q.returnPressed.connect(self.probe)
        self.out=label()
        t.changed.connect(self.refresh);self.refresh()
    def settings(self):
        with self.s.db:
            self.s.set("*","auto44",self.auto.isChecked());self.s.set("*","minutes44",self.minutes.value())
        self.t.poll()
    def start(self):
        from .net44 import check_issues
        data,_=self.t.snapshot(self.k)
        if data["approved"] and check_issues(**data):
            self.refresh()
            self.status.setText("训练未开始。"+next(iter(check_issues(**data).values()))+"。请在下方选择处理方式。")
            self.edit_issue.setFocus()
            return
        self.t.start(self.k)
    def fix_checks(self):
        if self.tests():self.t.start(self.k)
    def skip_checks(self):
        from .net44 import check_issues
        data,_=self.t.snapshot(self.k)
        self.t.start(self.k,skip=list(check_issues(**data)))
    def tests(self):
        from .net44 import check_issues
        raw="\n".join(" | ".join(pair) for pair in self.s.get(self.k,"checks44",[]))
        while True:
            raw,ok=QInputDialog.getMultiLineText(self,"独立测试","每行填写 新问法 | 审核过的回答。请勿照抄原问题，留空使用自动检查。",raw)
            if not ok:return False
            pairs=[list(map(str.strip,line.split("|",1))) for line in raw.splitlines() if line.strip()]
            if any(len(pair)!=2 or not all(pair) for pair in pairs):
                QMessageBox.warning(self,"格式","每行需要问题和回答，用 | 分隔");continue
            issues=check_issues(self.t.learn.approved(self.k),pairs)
            if not issues:break
            QMessageBox.warning(self,"请修改测试题","\n".join(issues.values()))
        with self.s.db:self.s.set(self.k,"checks44",pairs)
        self.t.notes.pop(self.k,None)
        self.refresh()
        return True
    def rollback(self):
        if QMessageBox.question(self,"回滚","切回上一版模型？审核语料仍保留。")==QMessageBox.Yes:self.t.rollback(self.k)
    def probe(self):
        q=self.q.text().strip()
        a=self.t.learn.exact(self.k,q);b,_=self.t.learn.infer(self.k,q)
        self.out.setText("原句匹配　"+(a or "未命中")+"　｜　Transformer　"+(b or "未接管"))
    def refresh(self):
        t,k=self.t,self.k
        live=bool(t.job and t.k==k)
        v=self.s.get(k,"network",0)
        self.go.setEnabled(not t.job);self.stop.setEnabled(live);self.back.setEnabled(bool(v and not t.job))
        r={} if live else self.s.get(k,"last44",{})
        data,rev=t.snapshot(k)
        pending=" · 待训练" if data["approved"] and rev!=self.s.get(k,"attempt44","") else ""
        msg="其他角色训练中" if t.job and not live else t.notes.get(k,"")
        if not msg and r:
            msg=r["ts"]+" "+r["mode"]+" "+(r.get("error") or ("已发布 v"+str(r["version"]) if r.get("passed") else "未通过，保留原版"))
        issues={}
        if not live and not t.job:
            from .net44 import check_issues
            issues=check_issues(**data)
            if pending and r.get("error"):msg="数据已更新，请重新训练"
            if issues:
                tip=next(iter(issues.values()))
                if r.get("skipped_checks") and not pending:msg+=f" · 上次跳过 {len(r['skipped_checks'])} 道自填题"
                else:msg=tip+"。请在下方选择处理方式"
        for b in (self.edit_issue,self.skip_issue):b.setVisible(bool(issues and data["approved"]))
        self.status.setText(f"当前 v{v}　审核 {len(data['approved'])} 条 · 自填 {len(data['checks'])} 题{pending}　{msg}")
        curve=t.curve if live else r.get("curve",[])
        self.graph.data=curve;self.graph.update()
        self.progress.setRange(0,t.epochs if live else len(curve) or 60);self.progress.setValue(len(curve))
        self.metrics.setText(f"第 {len(curve)} 轮　损失 {curve[0][1]:.5f} → {curve[-1][1]:.5f}　训练准确率 {curve[-1][2]:.1%}" if curve else "使用本机 CPU 训练自研 Transformer。原句回答无需训练。")
        rows=r.get("rows",[])
        grades=[]
        for kind in ("自填","自动改写","其他话题"):
            subset=[x for x in rows if x[0]==kind]
            if subset:grades.append(f"{kind} {sum(x[2]==x[4] for x in subset)}/{len(subset)}")
        self.grade.setText(f"原题 {r['hit']}/{r['total']}　"+"　".join(grades)+f"　跳过 {len(r['skipped'])}　{r['elapsed']} 秒" if rows else "测试不走原句匹配。未接管表示交给原聊天流程。")
        self.grade.setToolTip("跳过的问题（清洗后为空或超过 32 字）\n"+"\n".join(r.get("skipped",[])))
        self.table.horizontalHeaderItem(3).setText("训练前 v"+str(r.get("old",v)))
        self.table.horizontalHeaderItem(4).setText(("候选 v"+str(r["version"])) if "version" in r else "本轮候选")
        self.table.setRowCount(len(rows))
        for i,x in enumerate(rows):
            for j,val in enumerate(x[:5]):
                item=QTableWidgetItem(val or "未接管");item.setToolTip(item.text())
                if j==4:item.setBackground(QColor("#dcf1e6" if x[2]==val else "#ffdfcf"))
                self.table.setItem(i,j,item)
        if self.q.text():self.probe()
