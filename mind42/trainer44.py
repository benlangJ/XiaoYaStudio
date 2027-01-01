"""只在主线程读写数据库，训练子进程只接收当前角色的审核快照。"""
import base64,ctypes,hashlib,json,sys,time
from pathlib import Path
from PyQt5.QtCore import QObject,QProcess,QProcessEnvironment,QTimer,pyqtSignal

def idle():
    class Info(ctypes.Structure):
        _fields_=[("size",ctypes.c_uint32),("tick",ctypes.c_uint32)]
    i=Info(ctypes.sizeof(Info),0)
    if sys.platform=="win32" and ctypes.windll.user32.GetLastInputInfo(ctypes.byref(i)):
        return ((ctypes.windll.kernel32.GetTickCount()-i.tick)&0xffffffff)/1000
    return 0

class Trainer(QObject):
    changed=pyqtSignal()
    def __init__(self,p):
        super().__init__(p)
        self.pet=p;self.learn=p.mind.learn;self.s=p.mind.s
        self.job=None;self.notes={};self.delay=0
        self.timer=QTimer(self);self.timer.timeout.connect(self.poll);self.timer.start(3000)
    def snapshot(self,k):
        data=dict(approved=self.learn.approved(k),checks=self.s.get(k,"checks44",[]))
        return data,hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()
    def poll(self):
        enabled=self.s.get("*","auto44",True)
        available=enabled and idle()>=60*self.s.get("*","minutes44",5) and not any(getattr(self.pet,x,False) for x in ("busy","is_speaking","is_dragging")) and not getattr(getattr(self.pet,"dictation",None),"active",False)
        if self.job:
            if self.auto and not available:self.stop("已让出电脑，下次空闲时重试")
            return
        if not available or time.monotonic()<self.delay:return
        for k, in self.s.db.execute("SELECT DISTINCT skin FROM approved"):
            if self.snapshot(k)[1]!=self.s.get(k,"attempt44",""):
                self.start(k,True);break
    def start(self,k,auto=False,skip=()):
        if self.job:return
        data,self.rev=self.snapshot(k)
        if not data["approved"]:
            self.notes[k]="请先在学习与审核中通过一条问答";self.changed.emit();return
        self.skipped_checks=[]
        if skip and not auto:
            from .net44 import check_issues
            issues=check_issues(**data)
            if list(issues)==list(skip):
                self.skipped_checks=list(issues)
                data["checks"]=[pair for i,pair in enumerate(data["checks"],1) if i not in issues]
        self.old=self.s.get(k,"network",0)
        data["old"]=base64.b64encode(self.learn.blob(k)).decode()
        self.k=k;self.auto=auto;self.notes[k]="空闲训练中" if auto else "手动训练中"
        self.curve=[];self.buf=bytearray();self.result={};self.cancel="";self.epochs=60
        proc=self.job=QProcess(self)
        proc.setWorkingDirectory(str(Path(__file__).resolve().parents[1]))
        env=QProcessEnvironment.systemEnvironment()
        for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):env.insert(key,"1")
        proc.setProcessEnvironment(env)
        proc.readyReadStandardOutput.connect(self.receive)
        proc.finished.connect(self.finish)
        proc.errorOccurred.connect(self.error)
        proc.start(sys.executable,["-B","-m","mind42.net44"])
        if self.job:
            proc.write(json.dumps(data).encode("ascii")+b"\n");proc.closeWriteChannel()
        self.changed.emit()
    def error(self,code):
        if code==QProcess.FailedToStart and self.job:
            self.result={"error":self.job.errorString()};self.finish(-1)
    def receive(self):
        if not self.job:return
        self.buf.extend(bytes(self.job.readAllStandardOutput()))
        while b"\n" in self.buf:
            line,_,self.buf=self.buf.partition(b"\n")
            try:d=json.loads(line)
            except ValueError:continue
            if "progress" in d:
                self.curve.append(d["progress"]);self.epochs=d["epochs"]
            else:self.result=d
        self.changed.emit()
    def finish(self,code):
        if not self.job:return
        self.receive()
        k=self.k;self.job.deleteLater();self.job=None
        try:
            if self.auto and not self.cancel and idle()<60*self.s.get("*","minutes44",5):
                self.cancel="已让出电脑，下次空闲时重试"
            if self.cancel:self.notes[k]=self.cancel;return
            if self.snapshot(k)[1]!=self.rev or self.s.get(k,"network",0)!=self.old:
                self.notes[k]="数据已变化，已丢弃本轮，请重新训练";return
            d=self.result
            r=d.get("report",{})
            if code or not r:
                r={"error":d.get("error","训练进程意外退出，请手动重试")}
            r.update(skipped_checks=self.skipped_checks,ts=time.strftime("%m-%d %H:%M"),mode="空闲" if self.auto else "手动",old=self.old)
            with self.s.db:
                if r.get("passed"):
                    blob=base64.b64decode(d["weights"])
                    from .net44 import unpack
                    if not unpack(blob):raise ValueError("未收到权重")
                    v=self.s.db.execute("INSERT INTO networks(skin,ts,parent,weights,report) VALUES(?,?,?,?,?)",
                        (k,self.s.clock(),self.old,blob,json.dumps(r,ensure_ascii=False))).lastrowid
                    r["version"]=v;self.s.set(k,"network",v)
                self.s.set(k,"attempt44",self.rev)
                self.s.set(k,"last44",r)
            self.notes.pop(k,None)
        except Exception as e:self.notes[k]="无法保存训练结果："+str(e)[:120];self.delay=time.monotonic()+300
        finally:self.changed.emit()
    def rollback(self,k):
        if self.job:return
        row=self.s.db.execute("SELECT parent FROM networks WHERE skin=? AND id=?",(k,self.s.get(k,"network",0))).fetchone()
        if row:
            with self.s.db:self.s.set(k,"network",row[0])
            self.notes[k]="已回滚，审核原句仍有效";self.changed.emit()
    def stop(self,note="已取消，保留原版本"):
        if self.job:
            self.cancel=note;self.delay=time.monotonic()+15;self.job.kill()
    def close(self):
        self.timer.stop()
        if self.job:
            proc=self.job;self.stop();proc.waitForFinished(3000)
