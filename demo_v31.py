import os
os.environ["QT_QPA_PLATFORM"]="offscreen"
import oc
from PyQt5.QtWidgets import QApplication,QWidget
from PyQt5.QtGui import QPixmap,QPainter,QColor
from PyQt5.QtCore import QPoint
from ring import Ring
from forest import Forest
from motion import ACTIONS
a=QApplication([])
from PyQt5.QtGui import QFontDatabase,QFont
QFontDatabase.addApplicationFont("C:/Windows/Fonts/msyh.ttc")
a.setFont(QFont("Microsoft YaHei",10))
p=QWidget()
r=Ring(p,"互动 外观 声音 行为 感知 工具 设置".split(),QPoint(350,350))
r.index=2
r.grab().save("圆环预览.png")
w=oc.TTSWorker()
d=oc.TTSDialog({"tts":{"engine":"system"}},w)
d._test()
print(w._queue.get_nowait())
d.grab().save("音色库预览.png")
f=Forest()
out=QPixmap(220*5,280*4)
out.fill(QColor("#d3e8dc"))
for i,state in enumerate(list(ACTIONS)+["走路","腾空","落地","待机","提起"]):
 frames=[f.frame(j/25,state,"平静",0,0,j*.12,1,77,j/25) for j in range(25)]
 x,y=i%5*220,i//5*280
 q=QPainter(out)
 q.drawPixmap(x,y,frames[6])
 q.drawText(x+70,y+274,state)
 q.end()
 print(state,len({z.toImage().constBits().asstring(220*260*4) for z in frames}))
out.scaledToWidth(700).save("森林动作预览.png")