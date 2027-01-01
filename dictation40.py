"""Windows 离线单句听写。仅显式启动，退出时终止收音并注销快捷键。"""
import ctypes,os,time,sys,re
from ctypes.wintypes import MSG
from pathlib import Path
from PyQt5.QtCore import QAbstractNativeEventFilter,QTimer,QProcess
from PyQt5.QtWidgets import (QApplication,QToolTip,QDialog,QLabel,QVBoxLayout,QCheckBox,
    QPlainTextEdit,QPushButton,QMessageBox,QDoubleSpinBox)
from PyQt5.QtGui import QCursor

class Dictation(QAbstractNativeEventFilter):
    def __init__(self,pet):
        super().__init__()
        self.pet=pet;self.active=False;self.key=None;self.ident=0x5A3D
        self.proc=QProcess(pet)
        self.proc.readyReadStandardOutput.connect(self.receive)
        self.proc.finished.connect(self.finish)
        self.proc.readyReadStandardError.connect(self.progress)
        pet.input_edit.textEdited.connect(self.edited)
        self.engine="sense"
        self.proc.errorOccurred.connect(self.error)
        self.limit=QTimer(pet);self.limit.setSingleShot(True)
        self.limit.timeout.connect(lambda:self.cancel("听写超时，请再试一次"))
        self.send=QTimer(pet);self.send.setSingleShot(True);self.send.timeout.connect(self.submit)
        self.pending=""
        if os.environ.get("QT_QPA_PLATFORM")!="offscreen":
            for key in ("V","J"):
                if ctypes.windll.user32.RegisterHotKey(None,self.ident,0x4003,ord(key)):
                    self.key="Ctrl+Alt+"+key
                    QApplication.instance().installNativeEventFilter(self)
                    break
        pet.input_edit.setPlaceholderText("回车聊天 · "+(self.key or "点击语音")+" 听写")
    def nativeEventFilter(self,kind,message):
        if bytes(kind) in (b"windows_generic_MSG",b"windows_dispatcher_MSG"):
            m=MSG.from_address(int(message))
            if m.message==0x312 and m.wParam==self.ident:
                QTimer.singleShot(0,self.toggle)
                return True,0
        return False,0
    def notify(self,text):
        if not getattr(self.pet,"_closing",False):
            QToolTip.showText(QCursor.pos(),text,self.pet.input_edit)
    def edited(self,*args):
        if self.send.isActive():self.send.stop();self.pending=""
    def progress(self):
        msg=bytes(self.proc.readAllStandardError())
        if self.active and b"DECODING" in msg:self.pet.input_edit.setPlaceholderText("正在本机识别…")
    def settings(self):
        p=self.pet
        dlg=QDialog(p);dlg.setWindowTitle("语音输入 · SenseVoice")
        dlg.resize(450,340)
        box=QVBoxLayout(dlg)
        box.addWidget(QLabel("普通话离线听写　·　"+(self.key or "点击语音按钮")+"\n说完停顿约一秒结束。录音仅在内存处理。"))
        auto=QCheckBox("识别后自动发送，编辑文字或再按快捷键会取消发送")
        auto.setChecked(p.config.get("auto_asr",True));box.addWidget(auto)
        delay=QDoubleSpinBox();delay.setRange(1,10);delay.setSingleStep(.5);delay.setSuffix(" 秒后发送")
        delay.setValue(p.config.get("asr_delay",2));box.addWidget(delay)
        box.addWidget(QLabel("常见错词修正，每行一组，左边是误识的文字，右边是正确文字。"))
        words=QPlainTextEdit();words.setPlaceholderText("例如  小雅=小芽\n鱼川=屿川")
        words.setPlainText(p.config.get("asr_terms",""));box.addWidget(words)
        ok=QPushButton("保存");ok.clicked.connect(dlg.accept);box.addWidget(ok)
        while dlg.exec_():
            raw=words.toPlainText().strip()
            if len(raw)>5000 or any(line.count("=")!=1 or not all(x.strip() for x in line.split("=")) for line in raw.splitlines() if line.strip()):
                QMessageBox.warning(dlg,"请检查错词表","每行填写 错词=正确词，最多 5000 字。");continue
            from oc import save_json,CONFIG_FILE
            p.config.update(auto_asr=auto.isChecked(),asr_terms=raw,asr_delay=delay.value())
            save_json(CONFIG_FILE,p.config);break
        dlg.deleteLater()
    def toggle(self):
        p=self.pet
        if getattr(p,"_closing",False):return
        if self.active:return self.cancel("听写已取消")
        if self.send.isActive():
            self.send.stop();self.notify("已暂停发送，可修改后回车");return
        if p.busy or QApplication.activeModalWidget() or self.proc.state()!=QProcess.NotRunning:
            self.notify("请等当前操作结束后再说");return
        if p.input_edit.text().strip():
            self.notify("输入框里还有草稿，请先发送或清空");return
        if getattr(p.tts_worker,"playing",False):
            self.notify("请等当前朗读结束，避免录到桌宠自己的声音");return
        p.tts_worker.clear()
        self.active=True;self.data=b"";self.started=False
        p.last_user_activity=time.time();p.is_sleeping=False;p.companion.target=None
        self.old=p.input_edit.placeholderText()
        p.input_edit.setPlaceholderText("准备听写…")
        root=Path(__file__).resolve().parent
        if not all((root/"sense43"/name).is_file() for name in ("tokens.txt","model.int8.onnx","silero_vad.onnx")):
            self.reset();self.notify("本地识别模型不完整，请检查 sense43 文件夹");return
        self.proc.start(sys.executable,["-B",str(root/"listen43.py")])
        self.limit.start(35000)
    def receive(self):
        self.data+=bytes(self.proc.readAllStandardOutput())
        if self.active and not self.started and b"READY" in self.data:
            self.started=True
            self.pet.input_edit.setPlaceholderText("正在听 · 再按一次取消")
            self.notify("正在听，说完停顿约一秒即可")
    def reset(self):
        self.active=False;self.limit.stop()
        self.pet.input_edit.setPlaceholderText(self.old)
    def error(self,code):
        if self.active:self.cancel("本地听写进程无法启动，请检查模型和运行环境")
    def finish(self,code,status):
        if not self.active:return
        self.receive();self.reset()
        # pythonw 的管道可能会将 CRLF 再转换成 CR CR LF。
        lines=[v.strip() for v in self.data.decode("utf8","replace").splitlines() if v.strip()]
        if code or len(lines)<3:
            self.notify("没听清，请靠近麦克风再说一次" if code==2 else "未能完成听写，请检查麦克风权限或本地模型")
            return
        if "TEXT" in lines:
            pos=lines.index("TEXT")+1
            if pos>=len(lines):self.notify("没有可用的识别文字");return
            text=lines[pos]
        else:text=lines[2]
        cfg=getattr(self.pet,"config",{})
        pairs={}
        for line in cfg.get("asr_terms","").splitlines():
            a,_,b=line.partition("=")
            if a.strip() and b.strip():pairs[a.strip()]=b.strip()
        if pairs:
            text=re.sub("|".join(map(re.escape,sorted(pairs,key=len,reverse=True))),lambda m:pairs[m.group()],text)
        edit=self.pet.input_edit
        if not text or edit.text():
            self.notify("已保留输入框草稿，本次听写未发送");return
        edit.setText(text)
        if not cfg.get("auto_asr",True):
            self.notify("识别完成，请确认后按回车");return
        self.pending=text;self.send.start(round(1000*cfg.get("asr_delay",2)))
        self.notify("已转成文字，编辑或再按一次可暂停发送")
    def submit(self):
        p=self.pet
        if not getattr(p,"_closing",False) and not p.busy and not QApplication.activeModalWidget() and self.pending and p.input_edit.text()==self.pending:
            p.handle_user_input()
        self.pending=""
    def cancel(self,msg):
        if self.active:
            self.reset();self.proc.kill()
            if msg:self.notify(msg)
    def close(self):
        self.send.stop();self.cancel("")
        if self.proc.state()!=QProcess.NotRunning:self.proc.waitForFinished(800)
        if self.key:
            ctypes.windll.user32.UnregisterHotKey(None,self.ident)
            QApplication.instance().removeNativeEventFilter(self)
            self.key=None
