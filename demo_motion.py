"""用桌宠实际渲染器导出演示。Pillow 仅负责 GIF 编码。"""
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QPainter,QPixmap,QColor,QImage,QFont
from sprite import Sprite
from PIL import Image
from pathlib import Path
import math

app=QApplication([])
s=Sprite()
frames=[]
for i in range(180):
    t=i*.06
    style=["挥手","说话","走路","走路","走路","眨单眼","欢呼","害羞","鼓腮","读书","睡觉","撒娇"][i//15]
    x=155
    if 30<=i<75:
        x=155+int(135*math.sin((i-30)*math.pi/22.5))
    blink=max(0,1-abs(i-10)/2,1-abs(i-24)/2)
    mouth=(0,.6,1,.45,.1)[i%5] if style=="说话" else 0
    pix=s.frame(t,style,"欢喜" if i<120 else "平静",blink,mouth,i*.46,
                -1 if 41<=i<64 else 1,85,i%15*.06)
    frame=QPixmap(530,332)
    frame.fill(QColor("#edf4ee"))
    p=QPainter(frame)
    p.setRenderHint(QPainter.Antialiasing)
    p.drawPixmap(x,12,pix)
    p.setPen(QColor("#265543"))
    p.setFont(QFont("Microsoft YaHei",11,QFont.Bold))
    p.drawText(0,282,530,35,0x84,"小芽    /    "+style)
    p.end()
    image=frame.toImage().convertToFormat(QImage.Format_RGBA8888)
    frames.append(Image.frombytes("RGBA",(530,332),image.bits().asstring(image.byteCount())))
frames[0].save("小芽动态演示.gif",save_all=True,append_images=frames[1:],duration=60,loop=0,disposal=2)

