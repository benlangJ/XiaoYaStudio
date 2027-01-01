"""右键一级圆环，二级沿用原生菜单的勾选、键盘和快捷键。"""
from math import sin,cos,atan2,pi,hypot
from PyQt5.QtWidgets import QDialog,QApplication,QMenu
from PyQt5.QtGui import QPainter,QColor,QPen,QFont
from PyQt5.QtCore import Qt,QPoint,QRect,QVariantAnimation,QEasingCurve
from PyQt5.QtGui import QLinearGradient,QBrush

class Ring(QDialog):
    def __init__(self,pet,labels,pos):
        super().__init__(pet,Qt.Popup|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.labels=labels
        self.index=-1
        self.progress=1
        self.name={"yu":"屿川","forest":"森林学者"}.get(getattr(getattr(pet,"touch",None),"skin",""),"小芽")
        self.fade=QVariantAnimation(self)
        self.fade.setStartValue(0.)
        self.fade.setEndValue(1.)
        self.fade.setDuration(215)
        self.fade.setEasingCurve(QEasingCurve.OutCubic)
        self.fade.valueChanged.connect(self.reveal)
        self.setFixedSize(332,332)
        screen=(QApplication.screenAt(pos) or pet.screen()).availableGeometry()
        self.move(max(screen.left(),min(pos.x()-166,screen.right()-331)),
                  max(screen.top(),min(pos.y()-166,screen.bottom()-331)))

    def reveal(self,value):
        self.progress=value
        self.update()
    def showEvent(self,e):
        super().showEvent(e)
        self.reveal(0)
        self.fade.start()

    def index_at(self,pos):
        x,y=pos.x()-166,pos.y()-166
        if not 62<=hypot(x,y)<=161:return -1
        return int(((atan2(x,-y)/(2*pi)*len(self.labels))+.5)%len(self.labels))

    def mouseMoveEvent(self,e):
        self.index=self.index_at(e.pos())
        self.update()

    def mousePressEvent(self,e):
        self.index=self.index_at(e.pos())
        if self.index<0 or e.button()!=Qt.LeftButton:self.reject()
        else:self.accept()

    def keyPressEvent(self,e):
        if e.key() in (Qt.Key_Left,Qt.Key_Right,Qt.Key_Up,Qt.Key_Down):
            self.index=(self.index+(-1 if e.key() in (Qt.Key_Left,Qt.Key_Up) else 1))%len(self.labels)
            self.update()
        elif e.key() in (Qt.Key_Return,Qt.Key_Enter) and self.index>=0:self.accept()
        else:super().keyPressEvent(e)

    def paintEvent(self,e):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(166,166)
        p.setOpacity(self.progress)
        p.scale(.82+.18*self.progress,.82+.18*self.progress)
        g=QLinearGradient(-120,-120,115,145)
        g.setColorAt(0,QColor("#38685f"))
        g.setColorAt(1,QColor("#122c35"))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(QPoint(0,0),163,163)
        step=360/len(self.labels)
        for i,label in enumerate(self.labels):
            angle=i*step
            active=self.index==i
            fill=QLinearGradient(0,-160,0,160)
            fill.setColorAt(0,QColor("#fff1ad" if active else "#fffbe9"))
            fill.setColorAt(1,QColor("#efab67" if active else "#b0dfcf"))
            p.setPen(QPen(QBrush(fill),96 if active else 88,Qt.SolidLine,Qt.FlatCap))
            p.drawArc(QRect(-112,-112,224,224),round((90-angle+step/2-1)*16),round((2-step)*16))
            p.setPen(QColor("#153f36"))
            p.setFont(QFont("Microsoft YaHei",11,QFont.Bold))
            x,y=round(111*sin(angle*pi/180)),round(-111*cos(angle*pi/180))
            p.drawText(QRect(x-47,y-9,94,32),Qt.AlignCenter,label)
            p.setPen(QColor("#b96b37" if active else "#34655e"))
            p.setFont(QFont("Segoe UI Symbol",12))
            p.drawText(QRect(x-23,y-29,46,23),Qt.AlignCenter,["♡","♧","♫","☀","◷","⚙"][i%6])
        p.setPen(QColor("#fff4d7"))
        p.setFont(QFont("Microsoft YaHei",13,QFont.Bold))
        p.drawText(QRect(-60,-33,120,32),Qt.AlignCenter,self.name)
        p.setFont(QFont("Microsoft YaHei",9))
        p.drawText(QRect(-60,3,120,24),Qt.AlignCenter,"点此收起")
        p.end()

def pick(pet,menu,pos,groups):
    ring=Ring(pet,list(groups),pos)
    try:
        if not ring.exec_() or ring.index<0:return None
        items=list(groups.values())[ring.index]
        if len(items)==1:return items[0]
        sub=QMenu(menu)
        sub.setStyleSheet(menu.styleSheet())
        for item in items:
            sub.addAction(item.menuAction() if isinstance(item,QMenu) else item)
        return sub.exec_(ring.mapToGlobal(QPoint(166,166)))
    finally:
        ring.deleteLater()
        menu.deleteLater()
