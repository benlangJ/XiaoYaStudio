import sys
import os
import json
import time
import math
import re
import queue
import base64
import random
import subprocess
import threading
import collections
from datetime import datetime
import urllib.request
import urllib.error

from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QLineEdit, QPushButton,
    QVBoxLayout, QHBoxLayout, QMenu, QAction, QDialog,
    QTextEdit, QListWidget, QListWidgetItem, QMessageBox,
    QFileDialog, QGraphicsOpacityEffect, QFrame, QScrollArea,
    QCheckBox, QComboBox, QSlider
)
from PyQt5.QtCore import Qt, QTimer, QPoint, pyqtSignal, QObject
from PyQt5.QtGui import QPixmap, QCursor, QFont, QColor, QPainter, QBrush, QImage

# ==================== 默认配置与文件管理 ====================
from brain import Brain
from interaction import Touch, mask_for
from studio import Studio
from behavior import Companion
from motion import Motion, ACTIONS, reaction
CONFIG_FILE = "config.json"
HISTORY_FILE = "chat_history.json"
NOTES_FILE = "notes.txt"
README_FILE = "readme.md"

DEFAULT_CONFIG = {
    "api_url": "https://api.deepseek.com/chat/completions",
    "api_key": "",
    "model": "deepseek-chat",
    "system_prompt": "你是小芽，喜欢植物、猫咪和科幻。用简短自然的中文回复。",
    "autonomy": True, "chatter": True, "windows": True, "document": False, "online": False,
    "character": {
        "name": "小芽",
        "species": "",
        "self_reference": "",
        "personality": ""
    },
    "master_profile": {
        "nickname": "",
        "birthday": "",
        "oc_call_master": "",
        "relationship": ""
    },
    "images": {
        "normal1": "xiaoya.png",
        "normal2": "xiaoya.png",
        "normal3": "xiaoya.png",
        "normal4": "xiaoya.png",
        "normal5": "sleep.png"
    },
    "apps": {
        "记事本": "notepad.exe",
        "计算器": "calc.exe"
    },
    "bookmarks": {
        "哔哩哔哩": "https://www.bilibili.com",
        "GitHub": "https://github.com",
        "ChatGPT": "https://chatgpt.com"
    },
    "idle_timeout_min": 15,
    "weather_city": "Beijing",
    "tts": {
        "enabled": False,
        "engine": "edge",
        "voice": "zh-CN-XiaoxiaoNeural",
        "rate": 0,
        "sapi_rate": 165
    },
    "recognition": {"enabled": False, "camera_index": 0},
    "startup": {"show_options": False, "preview": False}
}


def _deep_merge(base, override):
    result = dict(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def load_json(filepath, default_val):
    if not os.path.exists(filepath):
        save_json(filepath, default_val)
        return default_val
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = None
    if not isinstance(default_val, dict):
        if data is None:
            return default_val
        return data
    if not isinstance(data, dict):
        data = {}
    return _deep_merge(default_val, data)


def save_json(filepath, data):
    if filepath==CONFIG_FILE and isinstance(data,dict):data=dict(data,ensemble=False)
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
    except Exception as e:
        print(f"保存 {filepath} 失败: {e}")


# ==================== Galgame 对话气泡 ====================
class GalBubble(QWidget):
    finished_all = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedWidth(280)

        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(15, 12, 15, 12)

        self.label = QLabel("", self)
        self.label.setTextFormat(Qt.PlainText)
        self.label.setWordWrap(True)
        self.label.setFont(QFont("Microsoft YaHei", 10, QFont.Medium))
        self.label.setStyleSheet("color: #2c3e50; line-height: 140%;")
        self.layout.addWidget(self.label)

        self.opacity_effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.opacity_effect)
        self.opacity_effect.setOpacity(1.0)

        self.sentence_queue = []
        self.current_sentence = ""
        self.char_index = 0
        self.is_typing = False
        self.last_full_show_time = 0.0

        self.type_timer = QTimer(self)
        self.type_timer.timeout.connect(self._step_typewriter)

        self.linger_timer = QTimer(self)
        self.linger_timer.setSingleShot(True)
        self.linger_timer.timeout.connect(self._on_linger_timeout)

        self.fade_timer = QTimer(self)
        self.fade_timer.timeout.connect(self._step_fade_out)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(QBrush(QColor(255, 255, 255, 235)))
        painter.setPen(QColor(210, 220, 230, 200))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 12, 12)

    def speak(self, text):
        self.fade_timer.stop()
        self.linger_timer.stop()
        self.opacity_effect.setOpacity(1.0)

        raw_sentences = text.replace("！", "!\n").replace("。", ".\n").replace("？", "?\n").split("\n")
        self.sentence_queue = [s.strip() for s in raw_sentences if s.strip()]
        if not self.sentence_queue:
            self.sentence_queue = [text]

        self.show()
        self._next_sentence()

    def _next_sentence(self):
        if not self.sentence_queue:
            self.linger_timer.start(3000)
            return

        self.current_sentence = self.sentence_queue.pop(0)
        self.char_index = 0
        self.label.setText("")
        self.is_typing = True
        self.type_timer.start(45)

    def _step_typewriter(self):
        if self.char_index < len(self.current_sentence):
            self.char_index += 1
            self.label.setText(self.current_sentence[:self.char_index])
            self.adjustSize()
        else:
            self.type_timer.stop()
            self.is_typing = False
            self.last_full_show_time = time.time()
            if self.sentence_queue:
                self.linger_timer.start(2000)
            else:
                self.linger_timer.start(3000)

    def mousePressEvent(self, event):
        now = time.time()
        if self.is_typing:
            self.type_timer.stop()
            self.is_typing = False
            self.label.setText(self.current_sentence)
            self.adjustSize()
            self.last_full_show_time = now
            if self.sentence_queue:
                self.linger_timer.start(2000)
            else:
                self.linger_timer.start(3000)
        else:
            if now - self.last_full_show_time >= 0.5:
                self.linger_timer.stop()
                if self.sentence_queue:
                    self._next_sentence()
                else:
                    self._start_fade_out()

    def _on_linger_timeout(self):
        if self.sentence_queue:
            self._next_sentence()
        else:
            self._start_fade_out()

    def _start_fade_out(self):
        self.fade_timer.start(30)

    def _step_fade_out(self):
        current_op = self.opacity_effect.opacity()
        if current_op > 0.05:
            self.opacity_effect.setOpacity(current_op - 0.05)
        else:
            self.fade_timer.stop()
            self.hide()
            self.finished_all.emit()


import voice_lines
import neural,cast
def local_voices():
    import winreg
    out=[]
    for name,key in (("瑶瑶","Yaoyao"),("慧慧","Huihui"),("康康","Kangkang")):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r"SOFTWARE\Microsoft\Speech_OneCore\Voices\Tokens\MSTTS_V110_zhCN_"+key+"M"):
                out.append((name+" · 离线普通话",key))
        except OSError:pass
    return out

class TTSWorker:
    EDGE_VOICES = [
        ("晓晓 (女·温柔)", "zh-CN-XiaoxiaoNeural"),
        ("晓伊 (女·活泼)", "zh-CN-XiaoyiNeural"),
        ("云希 (男·少年)", "zh-CN-YunxiNeural"),
        ("云扬 (男·新闻)", "zh-CN-YunyangNeural"),
        ("云健 (男·运动)", "zh-CN-YunjianNeural"),
        ("云夏 (男·童声)", "zh-CN-YunxiaNeural"),
        ("辽宁小北 (女·方言)", "zh-CN-liaoning-XiaobeiNeural"),
        ("陕西晓妮 (女·方言)", "zh-CN-shaanxi-XiaoniNeural"),
        ("台灣曉臻 (女)", "zh-TW-HsiaoChenNeural"),
        ("香港曉曼 (女)", "zh-HK-HiuMaanNeural"),
    ]

    def __init__(self, engine="edge", voice="zh-CN-XiaoxiaoNeural", rate=0, sapi_rate=165):
        self.playing=False
        self._queue = queue.Queue()
        self._running = False
        self._thread = None
        self._proc = None
        self._lock = threading.Lock()
        self._engine = engine
        self._voice = voice
        self._rate = rate
        self._sapi_rate = sapi_rate
        self.generation=0
        self._pytts_engine = None
        self._pytts_voice_used = None
        self._available = {"kokoro":True,"vits":True,"pyttsx3": False, "edge": False, "system": True}
        try:
            import pyttsx3
            self._available["pyttsx3"] = True
        except Exception:
            pass
        try:
            import edge_tts
            self._available["edge"] = True
        except Exception:
            pass

    def set_settings(self, engine=None, voice=None, rate=None, sapi_rate=None):
        with self._lock:
            if engine:
                self._engine = engine
            if voice is not None:
                self._voice = voice
            if rate is not None:
                self._rate = int(rate)
            if sapi_rate is not None:
                self._sapi_rate = int(sapi_rate)

    def get_settings(self):
        with self._lock:
            return {"engine": self._engine, "voice": self._voice,
                    "rate": self._rate, "sapi_rate": self._sapi_rate}

    def engine_available(self, name):
        return self._available.get(name, False)

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True, name="TTSWorker")
        self._thread.start()

    def stop(self):
        self._running = False
        self.clear()
        try:
            self._queue.put_nowait(None)
        except Exception:
            pass
        if self._proc is not None:
            try:
                self._proc.kill()
            except Exception:
                pass
        if self._thread:
            self._thread.join(timeout=2)

    def clear(self):
        self.generation+=1
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break

    def speak(self, text, shift=0, settings=None):
        if text and isinstance(text, str) and text.strip():
            self._queue.put((text, shift, settings or self.get_settings()))

    def _run(self):
        while self._running:
            try:
                text = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue
            if text is None:
                break
            text,shift,profile = text
            generation=self.generation
            self.profile=profile
            self.shift=shift
            text = self._clean_for_tts(text)
            text=neural.pronounce(text,profile.get("pronounce",""))
            if not text:
                continue
            with self._lock:
                engine = profile["engine"]
            self.playing=True
            try:
                if engine=="edge" and self._available["edge"]:
                    self._speak_edge(text)
                else:
                    import winsound
                    data=neural.cached(text,profile.get("voice") or "vits:41",(profile.get("sapi_rate") or 165)/165*(1+shift/100))
                    if self._running and generation==self.generation:winsound.PlaySound(data,winsound.SND_MEMORY)
            except Exception as exc:
                self.last_error=str(exc)
                print("小芽语音合成失败",exc)
            finally:self.playing=False

    def _speak_edge(self, text):
        import asyncio
        import tempfile

        async def _gen(path):
            import edge_tts
            voice=self.profile["voice"]
            rate=self.profile["rate"]+self.shift
            communicate = edge_tts.Communicate(text, voice=voice, rate=f"{rate:+d}%")
            await communicate.save(path)

        path = os.path.join(tempfile.gettempdir(), f"deskpet_tts_{int(time.time() * 1000)}.mp3")
        try:
            asyncio.run(_gen(path))
            if os.path.exists(path):
                self._play_mp3(path)
        finally:
            try:
                os.remove(path)
            except Exception:
                pass

    @staticmethod
    def _play_mp3(path):
        import ctypes
        from ctypes import wintypes
        mci = ctypes.windll.winmm.mciSendStringW
        mci.restype = wintypes.DWORD
        alias = f"tts{id(path) % 100000}"
        p = path.replace("\\", "/")
        err = mci(f'open "{p}" type mpegvideo alias {alias}', None, 0, 0)
        try:
            if err == 0:
                mci(f"play {alias} wait", None, 0, 0)
        finally:
            mci(f"close {alias}", None, 0, 0)

    def _speak_pyttsx3(self, text):
        import pyttsx3
        voice=self.profile["voice"]
        sapi_rate=round(self.profile["sapi_rate"]*(1+self.shift/100))
        if self._pytts_engine is None or self._pytts_voice_used != voice:
            if self._pytts_engine is not None:
                try:
                    self._pytts_engine.stop()
                except Exception:
                    pass
            self._pytts_engine = self._create_pyttsx_engine(pyttsx3, voice, sapi_rate)
            self._pytts_voice_used = voice
        engine = self._pytts_engine
        engine.say(text)
        engine.runAndWait()

    @staticmethod
    def _create_pyttsx_engine(pyttsx3, voice, sapi_rate):
        engine = pyttsx3.init()
        try:
            engine.setProperty("rate", sapi_rate)
            engine.setProperty("volume", 1.0)
            if voice:
                engine.setProperty("voice", voice)
            else:
                for v in engine.getProperty("voices"):
                    vid = (getattr(v, "id", "") or "").lower()
                    vname = (getattr(v, "name", "") or "").lower()
                    if "zh" in vid or "chinese" in vname:
                        engine.setProperty("voice", v.id)
                        break
        except Exception:
            pass
        return engine

    @staticmethod
    def _list_pyttsx3_voices():
        voices = []
        try:
            import pyttsx3
            engine = pyttsx3.init()
            for v in engine.getProperty("voices"):
                vid = (getattr(v, "id", "") or "")
                vname = (getattr(v, "name", "") or "").strip()
                if "zh" in vid.lower() or "chinese" in vname.lower():
                    voices.append((f"{vname} [{vid.split('\\\\')[-1]}]", vid))
            try:
                engine.stop()
            except Exception:
                pass
        except Exception:
            pass
        return voices

    def _speak_via_powershell(self, text):
        encoded = base64.b64encode(text.encode("utf-16-le")).decode("ascii")
        choices=[v for _,v in local_voices()]
        key=self.profile.get("voice")
        if key not in choices:key=next(iter(choices),None)
        rate=max(-8,min(8,round(((self.profile.get("sapi_rate") or 165)-165)/22+self.shift/7)))
        script="$s=New-Object -ComObject SAPI.SpVoice;"
        if key:
            script+=("$t=New-Object -ComObject SAPI.SpObjectToken;"
                r"$t.SetId('HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices\Tokens\MSTTS_V110_zhCN_"+key+"M');$s.Voice=$t;")
        script+=f"$s.Rate={rate};$s.Speak([Text.Encoding]::Unicode.GetString([Convert]::FromBase64String('{encoded}')),16);"
        try:
            self._proc = subprocess.Popen(
                ["powershell", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden",
                 "-Command", script],
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            try:
                if not self._running:self._proc.kill()
                self._proc.communicate(timeout=30)
            except subprocess.TimeoutExpired:
                try:
                    self._proc.kill()
                except Exception:
                    pass
        finally:
            self._proc = None

    @staticmethod
    def _clean_for_tts(text):
        text = re.sub(r"[#*_`>|\-]{1,}", "", text)
        text = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u2190-\u21FF]", "", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()


class TTSDialog(QDialog):
    def __init__(self, config, tts_worker, parent=None):
        super().__init__(parent)
        self.config = config
        self.worker = tts_worker
        self.setWindowTitle("小芽 V3.3 · 音色与发音")
        self.resize(480, 460)
        layout = QVBoxLayout(self)

        layout.addWidget(QLabel("<b>语音合成引擎：</b>"))
        self.engine_combo = QComboBox()
        self.engine_combo.addItem("中文快速 · VITS 174 音色","vits")
        self.engine_combo.addItem("中英双语 · Kokoro 103 音色","kokoro")
        if self.worker.engine_available("edge"):
            self.engine_combo.addItem("Edge 神经语音 · 在线","edge")
        cur=config.get("tts",{}).get("engine","vits")
        idx = self.engine_combo.findData(cur)
        self.engine_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.engine_combo.currentIndexChanged.connect(self._on_engine_changed)
        layout.addWidget(self.engine_combo)

        layout.addWidget(QLabel("<b>音色：</b>"))
        self.voice_combo = QComboBox()
        layout.addWidget(self.voice_combo)

        layout.addWidget(QLabel("<b>语速：</b>"))
        rate_row = QHBoxLayout()
        self.rate_slider = QSlider(Qt.Horizontal)
        self.rate_value = QLabel("+0%")
        self.rate_value.setFixedWidth(50)
        rate_row.addWidget(self.rate_slider)
        rate_row.addWidget(self.rate_value)
        layout.addLayout(rate_row)
        self.rate_slider.valueChanged.connect(
            lambda v: self.rate_value.setText(self._rate_text(v)))

        row=QHBoxLayout()
        self.demo=[]
        for labels in (list(voice_lines.LINES),["安静","自然","活泼"],["低落","平静","愉快"]):
            box=QComboBox()
            box.addItems(labels)
            row.addWidget(box)
            self.demo.append(box)
        self.demo[2].setCurrentIndex(1)
        layout.addWidget(QLabel("试听场景   ·   动作 / 表达 / 心情"))
        layout.addLayout(row)
        self.bindings=dict(self.config.get("tts",{}).get("bindings",{}))
        bind=QPushButton("将离线音色分配给此场景")
        clear=QPushButton("恢复此场景默认音色")
        bind.clicked.connect(lambda:self.bind_voice(True))
        clear.clicked.connect(lambda:self.bind_voice(False))
        controls=QHBoxLayout()
        controls.addWidget(bind)
        controls.addWidget(clear)
        layout.addLayout(controls)
        self.sample=QLineEdit()
        self.sample.setPlaceholderText("自定义试听句，留空使用情境台词")
        self.sample.setMaxLength(140)
        layout.addWidget(self.sample)
        layout.addWidget(QLabel("读音替换 · 每行一组，例如  AI=人工智能  （只改朗读）"))
        from PyQt5.QtWidgets import QPlainTextEdit
        self.pronounce=QPlainTextEdit()
        self.pronounce.setMaximumHeight(64)
        self.pronounce.setPlainText(self.config.get("tts",{}).get("pronounce",""))
        layout.addWidget(self.pronounce)
        self.caption=QLabel("试听不改变已保存的音色。")
        self.caption.setWordWrap(True)
        layout.addWidget(self.caption)
        hint=QLabel("双语合成较慢。推荐小芽 055、森林学者 045、屿川 080。保存仅应用到当前角色。")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #888; font-size: 10px;")
        layout.addWidget(hint)

        layout.addStretch(1)
        btn_row = QHBoxLayout()
        btn_test = QPushButton("试听所选音色")
        btn_test.clicked.connect(self._test)
        btn_save = QPushButton("保存并应用")
        btn_save.setStyleSheet("background: #4CAF50; color: white; padding: 6px; border-radius: 4px;")
        btn_save.clicked.connect(self._save)
        btn_cancel = QPushButton("取消")
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_test)
        btn_row.addWidget(btn_save)
        btn_row.addWidget(btn_cancel)
        layout.addLayout(btn_row)

        self._populate_voices()
        for box in self.demo:box.currentIndexChanged.connect(self.binding_status)
        self.binding_status()

    def scene_key(self):
        a,b,m=self.demo
        return f"{a.currentText()}|{b.currentIndex()}|{m.currentIndex()}"

    def binding_status(self):
        names={key:name for name,key in neural.voices()+neural.bilingual()}
        name=names.get(self.bindings.get(self.scene_key()),"主音色")
        self.caption.setText("场景分配 · "+name+"   保存并应用后生效")

    def bind_voice(self,enabled):
        if enabled:
            if self.engine_combo.currentData() not in ("vits","kokoro") or not self.voice_combo.currentData():
                self.caption.setText("请先选择离线神经音色。")
                return
            self.bindings[self.scene_key()]=self.voice_combo.currentData()
        else:self.bindings.pop(self.scene_key(),None)
        self.binding_status()

    def _on_engine_changed(self):
        self._populate_voices()

    def _populate_voices(self):
        tts_cfg = self.config.get("tts", {})
        engine = self.engine_combo.currentData()
        self.voice_combo.clear()
        if engine == "edge":
            for label, vid in TTSWorker.EDGE_VOICES:
                self.voice_combo.addItem(label, vid)
            saved = tts_cfg.get("voice", "zh-CN-XiaoxiaoNeural")
        elif engine=="kokoro":
            for label,key in neural.bilingual():self.voice_combo.addItem(label,key)
            saved=tts_cfg.get("voice","")
            if not saved.startswith("kokoro:"):saved={"classic":"kokoro:55","forest":"kokoro:45","yu":"kokoro:80"}.get(self.config.get("skin"),"kokoro:45")
        else:
            for label,key in neural.voices():self.voice_combo.addItem(label,key)
            saved=tts_cfg.get("voice","vits:41")
        idx = self.voice_combo.findData(saved)
        self.voice_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.voice_combo.setEnabled(True)

        if engine == "edge":
            self.rate_slider.setRange(0, 30)
            self.rate_slider.setValue(int(tts_cfg.get("rate", 0)))
        else:
            self.rate_slider.setRange(80, 250)
            self.rate_slider.setValue(int(tts_cfg.get("sapi_rate", 165)))
        self.rate_value.setText(self._rate_text(self.rate_slider.value()))

    def _rate_text(self, v):
        engine = self.engine_combo.currentData()
        return f"+{v}%" if engine == "edge" else str(v)

    def _current_settings(self):
        engine = self.engine_combo.currentData()
        voice = self.voice_combo.currentData()
        if engine == "edge":
            return {"engine": engine, "voice": voice, "rate": self.rate_slider.value(), "sapi_rate": None}
        return {"engine": engine, "voice": voice, "rate": None, "sapi_rate": self.rate_slider.value()}

    def _test(self):
        s = self._current_settings()
        act,bond,mood=self.demo
        line,shift=voice_lines.reply(act.currentText(),[10,50,90][bond.currentIndex()],[20,60,90][mood.currentIndex()])
        line=self.sample.text().strip() or line
        self.caption.setText(line)
        self.worker.clear()
        s["pronounce"]=self.pronounce.toPlainText()
        self.worker.speak(line,shift,s)

    def _save(self):
        s = self._current_settings()
        self.worker.set_settings(**s)
        tts_cfg = self.config.setdefault("tts", {})
        tts_cfg["bindings"]=self.bindings
        tts_cfg["pronounce"]=self.pronounce.toPlainText()
        tts_cfg["engine"] = s["engine"]
        tts_cfg["voice"] = s["voice"]
        if s["rate"] is not None:
            tts_cfg["rate"] = s["rate"]
        if s["sapi_rate"] is not None:
            tts_cfg["sapi_rate"] = s["sapi_rate"]
        self.config.setdefault("cast_voices",{})[self.config.get("skin","forest")]=dict(tts_cfg)
        save_json(CONFIG_FILE, self.config)
        QMessageBox.information(self, "成功", "语音设置已保存并生效！")
        self.accept()


# ==================== 弹窗：历史记录查看与删除 ====================
class HistoryDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("对话历史记录 (物理抹除面板)")
        self.resize(500, 420)
        self.layout = QVBoxLayout(self)

        self.label_hint = QLabel("删除只移除这条聊天记录。管理长期记忆请到「互动 → 陪伴中心」。")
        self.layout.addWidget(self.label_hint)

        self.list_widget = QListWidget(self)
        self.layout.addWidget(self.list_widget)

        self.history_data = load_json(HISTORY_FILE, [])
        self.render_list()

    def render_list(self):
        self.list_widget.clear()
        for idx, item in enumerate(self.history_data):
            list_item = QListWidgetItem(self.list_widget)
            item_widget = QWidget()
            h_layout = QHBoxLayout(item_widget)
            h_layout.setContentsMargins(5, 2, 5, 2)

            time_str = item.get("time", "未知时间")
            role_str = "主人" if item.get("role") == "user" else "OC"
            role_str=cast.NAMES.get(item.get("skin"),"旧版")+" · "+role_str
            text_preview = f"[{time_str}] {role_str}: {item.get('content', '')}"

            lbl = QLabel(text_preview)
            lbl.setWordWrap(True)
            btn_del = QPushButton("删除")
            btn_del.setFixedWidth(55)
            btn_del.setStyleSheet("background-color: #ff6b6b; color: white; border-radius: 4px; padding: 3px;")
            btn_del.clicked.connect(lambda _, i=idx: self.delete_record(i))

            h_layout.addWidget(lbl, 1)
            h_layout.addWidget(btn_del, 0)
            list_item.setSizeHint(item_widget.sizeHint())
            self.list_widget.setItemWidget(list_item, item_widget)

    def delete_record(self, index):
        if 0 <= index < len(self.history_data):
            del self.history_data[index]
            save_json(HISTORY_FILE, self.history_data)
            self.render_list()


# ==================== 弹窗：首次运行 API 设置 ====================
class ApiSetupDialog(QDialog):
    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.config = config
        self.setWindowTitle("首次使用 · 填写 API 信息")
        self.resize(460, 260)
        layout = QVBoxLayout(self)

        layout.addWidget(QLabel("<b>首次使用请填写 API 信息（只需设置一次，之后可在右键菜单里修改）：</b>"))
        layout.addSpacing(6)

        layout.addWidget(QLabel("API URL:"))
        self.api_url_edit = QLineEdit(config.get("api_url", ""))
        layout.addWidget(self.api_url_edit)

        layout.addWidget(QLabel("API Key:"))
        self.api_key_edit = QLineEdit(config.get("api_key", ""))
        self.api_key_edit.setEchoMode(QLineEdit.Password)
        layout.addWidget(self.api_key_edit)

        layout.addWidget(QLabel("模型 (model):"))
        self.model_edit = QLineEdit(config.get("model", "deepseek-chat"))
        layout.addWidget(self.model_edit)

        layout.addSpacing(6)
        btn_save = QPushButton("保存并启动")
        btn_save.setStyleSheet(
            "background-color: #4CAF50; color: white; padding: 8px; font-weight: bold; border-radius: 4px;")
        btn_save.clicked.connect(self.save)
        layout.addWidget(btn_save)

    def save(self):
        self.config["api_url"] = self.api_url_edit.text().strip()
        self.config["api_key"] = self.api_key_edit.text().strip()
        self.config["model"] = self.model_edit.text().strip()
        save_json(CONFIG_FILE, self.config)
        self.accept()


# ==================== 弹窗：核心人设与系统设置 ====================
class SettingsDialog(QDialog):
    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.config = config
        self.setWindowTitle("桌宠核心设定与控制台")
        self.resize(520, 700)
        self.layout = QVBoxLayout(self)

        self.layout.addWidget(QLabel("<b>角色本体设定 (我是谁):</b>"))
        character = self.config.get("character", {})
        self.char_name_edit = QLineEdit(character.get("name", ""))
        self.char_species_edit = QLineEdit(character.get("species", ""))
        self.char_ref_edit = QLineEdit(character.get("self_reference", ""))
        self.layout.addWidget(QLabel("角色名字:"))
        self.layout.addWidget(self.char_name_edit)
        self.layout.addWidget(QLabel("种族:"))
        self.layout.addWidget(self.char_species_edit)
        self.layout.addWidget(QLabel("角色自称:"))
        self.layout.addWidget(self.char_ref_edit)
        self.layout.addWidget(QLabel("性格描述:"))
        self.char_persona_edit = QTextEdit(self)
        self.char_persona_edit.setPlainText(character.get("personality", ""))
        self.char_persona_edit.setFixedHeight(60)
        self.layout.addWidget(self.char_persona_edit)

        self.layout.addWidget(QLabel("<b>核心 System Prompt (人设/口癖/风格):</b>"))
        self.prompt_edit = QTextEdit(self)
        self.prompt_edit.setPlainText(self.config.get("system_prompt", ""))
        self.prompt_edit.setFixedHeight(90)
        self.layout.addWidget(self.prompt_edit)

        self.layout.addWidget(QLabel("<b>御主档案设置:</b>"))
        profile = self.config.get("master_profile", {})
        self.nick_edit = QLineEdit(profile.get("nickname", ""))
        self.birth_edit = QLineEdit(profile.get("birthday", ""))
        self.call_edit = QLineEdit(profile.get("oc_call_master", ""))
        self.rel_edit = QLineEdit(profile.get("relationship", ""))

        self.layout.addWidget(QLabel("你的昵称:"))
        self.layout.addWidget(self.nick_edit)
        self.layout.addWidget(QLabel("你的生日 (MM-DD):"))
        self.layout.addWidget(self.birth_edit)
        self.layout.addWidget(QLabel("OC 对你的称呼:"))
        self.layout.addWidget(self.call_edit)
        self.layout.addWidget(QLabel("你与 OC 的关系设定:"))
        self.layout.addWidget(self.rel_edit)

        self.layout.addWidget(QLabel("<b>OpenAI 兼容 API 设定:</b>"))
        self.api_url_edit = QLineEdit(self.config.get("api_url", ""))
        self.api_key_edit = QLineEdit(self.config.get("api_key", ""))
        self.api_key_edit.setEchoMode(QLineEdit.Password)
        self.model_edit = QLineEdit(self.config.get("model", "deepseek-chat"))
        self.layout.addWidget(QLabel("API URL:"))
        self.layout.addWidget(self.api_url_edit)
        self.layout.addWidget(QLabel("API Key（本机明文保存，留空可用环境变量 XIAOYA_API_KEY）:"))
        self.layout.addWidget(self.api_key_edit)
        self.layout.addWidget(QLabel("模型 (model):"))
        self.layout.addWidget(self.model_edit)

        self.btn_save = QPushButton("立即保存并应用新设定")
        self.btn_save.setStyleSheet(
            "background-color: #4CAF50; color: white; padding: 8px; font-weight: bold; border-radius: 4px;")
        self.btn_save.clicked.connect(self.save_settings)
        self.layout.addWidget(self.btn_save)

    def save_settings(self):
        self.config["system_prompt"] = self.prompt_edit.toPlainText().strip()

        if "character" not in self.config or not isinstance(self.config["character"], dict):
            self.config["character"] = {}
        self.config["character"]["name"] = self.char_name_edit.text().strip()
        self.config["character"]["species"] = self.char_species_edit.text().strip()
        self.config["character"]["self_reference"] = self.char_ref_edit.text().strip()
        self.config["character"]["personality"] = self.char_persona_edit.toPlainText().strip()

        if "master_profile" not in self.config or not isinstance(self.config["master_profile"], dict):
            self.config["master_profile"] = {}

        self.config["master_profile"]["nickname"] = self.nick_edit.text().strip()
        self.config["master_profile"]["birthday"] = self.birth_edit.text().strip()
        self.config["master_profile"]["oc_call_master"] = self.call_edit.text().strip()
        self.config["master_profile"]["relationship"] = self.rel_edit.text().strip()
        self.config["api_url"] = self.api_url_edit.text().strip()
        self.config["api_key"] = self.api_key_edit.text().strip()
        self.config["model"] = self.model_edit.text().strip() or "deepseek-chat"

        save_json(CONFIG_FILE, self.config)
        QMessageBox.information(self, "成功", "设置已更新，人设及上下文已即时生效！")
        self.accept()


# ==================== 主窗口：桌宠本体 ====================
class DesktopPet(QWidget):
    reply_ready = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.config = load_json(CONFIG_FILE, DEFAULT_CONFIG)
        self.config=dict(self.config,windows=False,document=False,ensemble=False)
        self.setAttribute(Qt.WA_ShowWithoutActivating,True)

        self.busy=False
        self._closing=False
        self.brain=Brain()
        from mind42.orchestrator import Mind
        self.mind=Mind(self.brain.directory/"陪伴记忆.sqlite3")
        self.pixmaps={}
        threading.Thread(target=self.brain.train,daemon=True).start()

        tts_cfg = self.cast_voice(self.config.get("skin","forest"))
        self.tts_enabled = tts_cfg.get("enabled", True)
        self.tts_worker = TTSWorker(
            engine=tts_cfg.get("engine", "edge"),
            voice=tts_cfg.get("voice", "zh-CN-XiaoxiaoNeural"),
            rate=tts_cfg.get("rate", 0),
            sapi_rate=tts_cfg.get("sapi_rate", 165))
        self.tts_worker.start()

        self.reply_ready.connect(self._on_ai_reply)

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.SubWindow)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self.mood_value = 60
        self.mood_state = "Happy"

        self.is_dragging = False
        self.drag_position = QPoint()
        self.is_sleeping = False
        self.is_speaking = False
        self.mouth_state = 1
        self.last_user_activity = time.time()
        self.last_clipboard_text = ""

        self.init_ui()

        self.bubble = GalBubble()
        self.bubble.finished_all.connect(self.stop_mouth_anim)

        self.mouth_timer = QTimer(self)
        self.mouth_timer.timeout.connect(self._toggle_mouth)

        from ledge import Ledge,Impacts
        self.partners=[]
        self.ledge=Ledge(self)
        self.impacts=Impacts(self)
        self.companion=Companion(self)
        self.motion=Motion(self)
        self.touch=Touch(self)
        from dictation40 import Dictation
        self.dictation=Dictation(self)
        import together
        together.hints(self);together.resize(self)
        self.duet=together.Duet(self)
        self.brain.reload(self.touch.skin)
        from mind42.trainer44 import Trainer
        self.trainer=Trainer(self)
        self.mind.sync(self)
        self.refresh_score()

        self.main_timer = QTimer(self)
        self.main_timer.timeout.connect(self._one_second_loop)
        self.main_timer.start(1000)

        self.update_character_image("normal1")
        QTimer.singleShot(800,lambda: self.pet_say("点下方「语料」可教我回复，点「房间」来小屋坐坐。") if not self._closing and self.config.get("chatter",True) and not self.mind.quiet(self.touch.skin) and not self.busy and not self.is_speaking else None)

    def init_ui(self):
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(5)

        self.image_label = QLabel(self)
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setFixedSize(220,260)
        self.main_layout.addWidget(self.image_label)

        self.badge=QLabel(self)
        self.badge.setAlignment(Qt.AlignCenter)
        self.badge.setStyleSheet("background:#194a3e;color:#fff1c7;border-radius:11px;padding:4px;font: bold 10pt Microsoft YaHei;")
        self.main_layout.addWidget(self.badge)
        self.voice_bar=QPushButton("暂无语音",self)
        self.voice_bar.setStyleSheet("QPushButton{background:#e4f3e7;color:#174939;border-radius:10px;padding:3px;font:9pt Microsoft YaHei} QPushButton:hover{background:#ffe0a1}")
        self.voice_bar.setCursor(Qt.PointingHandCursor)
        self.voice_bar.setEnabled(False)
        self.voice_bar.clicked.connect(self.replay_voice)
        self.voice_bar.setVisible(self.tts_enabled)
        self.main_layout.addWidget(self.voice_bar)
        self.input_edit = QLineEdit(self)
        self.input_edit.setPlaceholderText("按回车与我对话...")
        self.input_edit.setStyleSheet("""
            QLineEdit {
                background: rgba(255, 255, 255, 210);
                border: 1px solid rgba(200, 200, 220, 180);
                border-radius: 12px;
                padding: 4px 10px;
                font-family: 'Microsoft YaHei';
                font-size: 12px;
                color: #333;
            }
            QLineEdit:focus {
                background: rgba(255, 255, 255, 245);
                border: 1px solid #4a90e2;
            }
        """)
        self.input_edit.returnPressed.connect(self.handle_user_input)
        self.main_layout.addWidget(self.input_edit)
        self.quick={}
        shortcuts=QHBoxLayout()
        shortcuts.setSpacing(3)
        for name,fn in [("语料",self.open_corpus),("配饰",self.open_wardrobe),("房间",self.open_room),("语音",lambda:self.dictation.toggle())]:
            b=QPushButton(name,self)
            b.setFocusPolicy(Qt.NoFocus)
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet("QPushButton{background:#e6f3ea;color:#164c41;border:1px solid #95b8a9;border-radius:10px;font:bold 10pt Microsoft YaHei;padding:3px} QPushButton:hover{background:#ffe0a1}")
            b.clicked.connect(fn)
            self.quick[name]=b
            shortcuts.addWidget(b)
        self.main_layout.addLayout(shortcuts)
        self.input_edit.setFocusPolicy(Qt.ClickFocus)

        self.resize(220, 392 if self.tts_enabled else 364)
        rect=QApplication.primaryScreen().availableGeometry()
        self.move(rect.right()-260,rect.bottom()-370)

    def refresh_score(self):
        from mind42.emotion import describe
        pad=self.mind.pad(self.touch.skin)
        level=describe(pad)
        mode="API" if self.config["online"] else "本地"
        state=self.motion.state if self.config.get("animated",True) else "静态"
        self.badge.setText(f"{level}  ·  {state}  ·  {mode}")
        details="  ".join(k+" "+v[0] for k,v in (getattr(self,"analysis",None) or {}).items())
        self.badge.setToolTip("愉悦、活力、掌控感   "+" / ".join(f"{v:+.2f}" for v in pad)+"\n"+details)

    def _find_image_path(self, key_name):
        configured = self.config["images"].get(key_name, f"{key_name}.png")
        candidates = [
            configured,
            f"{key_name}.png",
            f"{key_name}.jpg",
            f"{key_name}.jpeg",
            f"{key_name} .jpg",
            f"{key_name} .png"
        ]
        for path in candidates:
            if os.path.exists(path):
                return path
        return None

    def update_character_image(self, key_name):
        if hasattr(self,"touch"):
            skin=self.touch.skin
            if skin!="classic" or self.config.get("images",{}).get(key_name)=="xiaoya.png":
                if self.config.get("animated",True) and self.isVisible() and hasattr(self,"ledge") and hasattr(self,"motion"):
                    self.motion.animate()
                else:
                    from frames40 import paint
                    pix,_=paint(skin,0,custom=self.config.get("part_textures",{}).get(skin,{}),hit=False)
                    self.image_label.setPixmap(pix)
                return
        path = self._find_image_path(key_name)
        if path:
            if path not in self.pixmaps:
                self.pixmaps[path]=QPixmap(path).scaled(200,260,Qt.KeepAspectRatio,Qt.SmoothTransformation)
            self.image_label.setPixmap(self.pixmaps[path])
        else:
            fallback_pix = QPixmap(200, 260)
            fallback_pix.fill(Qt.transparent)
            painter = QPainter(fallback_pix)
            painter.setBrush(QBrush(QColor(180, 210, 240, 220)))
            painter.drawRoundedRect(10, 10, 180, 240, 20, 20)
            painter.setPen(Qt.black)
            painter.drawText(fallback_pix.rect(), Qt.AlignCenter, f"立绘缺失\n[{key_name}]")
            painter.end()
            self.image_label.setPixmap(fallback_pix)

    def start_mouth_anim(self):
        self.is_speaking = True
        self.mouth_state = 1
        if self.config["images"]["normal2"]!=self.config["images"]["normal1"]:
            self.mouth_timer.start(180)

    def stop_mouth_anim(self):
        self.is_speaking = False
        self.mouth_timer.stop()
        if self.is_sleeping:
            self.update_character_image("normal5")
        else:
            self.update_character_image("normal1")

    def _toggle_mouth(self):
        if not self.is_speaking:
            return
        self.mouth_state = 2 if self.mouth_state == 1 else 1
        self.update_character_image(f"normal{self.mouth_state}")

    def mousePressEvent(self,event):
        if event.button()==Qt.LeftButton:
            self.touch.press(event)

    def mouseMoveEvent(self,event):
        self.touch.move(event)

    def mouseReleaseEvent(self,event):
        if event.button()==Qt.LeftButton:
            self.touch.release(event)

    def enterEvent(self, event):
        if not self.is_dragging and not self.is_speaking and not self.is_sleeping:
            self.update_character_image("normal4")
        super().enterEvent(event)

    def leaveEvent(self, event):
        if not self.is_dragging and not self.is_speaking:
            if self.is_sleeping:
                self.update_character_image("normal5")
            else:
                self.update_character_image("normal1")
        super().leaveEvent(event)

    def open_corpus(self):
        from corpus import Editor
        Editor(self).exec_()

    def open_wardrobe(self):
        from adorn import Decor
        dlg=Decor(self)
        dlg.finished.connect(dlg.deleteLater)
        if dlg.exec_():
            self.config.setdefault("part_textures",{})[self.touch.skin]=dlg.textures
            for partner in self.partners:partner.config["part_textures"]=self.config["part_textures"]
            self.config["animated"]=True
            save_json(CONFIG_FILE,self.config)
            self.motion.animate()

    def open_room(self):
        from room import Room
        if not hasattr(self,"room"):self.room=Room(self)
        self.room.show()
        self.room.raise_()

    def sync_partners(self):
        if getattr(self,"_closing",False):return
        self.duet.stop()
        from ensemble import Partner
        for other in self.partners:other.close()
        self.partners=[]
        if self.config.get("ensemble",False):
            for i,skin in enumerate(k for k in cast.NAMES if k!=self.touch.skin):
                self.partners.append(Partner(self,skin,-223*(i+1)))
            self.duet.prefer_trio=True
            self.duet.next=time.monotonic()+18

    def select_skin(self,skin):
        if self.busy:return
        self.ledge.stop()
        self.touch.skin=skin
        import together
        together.resize(self)
        self.config.update(animated=True,skin=skin)
        cfg=self.cast_voice(skin)
        self.tts_worker.set_settings(**{k:cfg.get(k) for k in ("voice","engine","rate","sapi_rate")})
        self.brain.reload(skin)
        self.mind.sync(self)
        self.analysis=None
        self.touch.mask=mask_for(skin)
        self.motion.play("挥手",1.7)
        save_json(CONFIG_FILE,self.config)
        self.update_character_image("normal1")
        self.sync_partners()

    def wheelEvent(self,event):
        import together
        together.wheel(self,event)
    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: rgba(255, 255, 255, 245);
                border: 1px solid #dcdde1;
                border-radius: 8px;
                padding: 5px;
                font-family: 'Microsoft YaHei';
            }
            QMenu::item {
                padding: 6px 20px;
                border-radius: 4px;
            }
            QMenu::item:selected {
                background-color: #e1f5fe;
                color: #0288d1;
            }
        """)

        editor=menu.addAction("互动规则与身体部件…")
        mask_editor=menu.addAction("蒙版编辑器…")
        themes=menu.addMenu("切换外观")
        skins={}
        for key,label in [("forest","森林学者 · 成年比例"),("classic","小芽 · 经典版"),("yu","屿川 · 星图馆员")]:
            item=themes.addAction(label)
            item.setCheckable(True)
            item.setChecked(self.touch.skin==key)
            skins[item]=key
        show_menu=menu.addMenu("小芽的动作")
        motions={show_menu.addAction("摆围巾" if name=="摇尾" and self.touch.skin=="yu" else name):name for name in ACTIONS}
        animate=menu.addAction("动态立绘")
        animate.setCheckable(True)
        animate.setChecked(self.config.get("animated",True))
        options={}
        for key,title,on in [("hand","手形光标",True),("gravity","甩动、重力与边框回弹",True),("collision","快速掠过时躲避",False)]:
            opt=menu.addAction(title)
            opt.setCheckable(True)
            opt.setChecked(self.config.get(key,on))
            options[opt]=key
        for key,title in [("autonomy","自主移动与互动"),("chatter","主动找我聊天"),("online","直接使用 API 聊天")]:
            opt=menu.addAction(title)
            opt.setCheckable(True)
            opt.setChecked(self.config.get(key,True))
            opt.setEnabled(not self.busy)
            options[opt]=key
        menu.addSeparator()
        learning44=menu.addAction("学习与审核 · 一键训练…")
        center=menu.addAction("陪伴中心 · 记忆与勿扰…")
        act_history = menu.addAction("📜 历史记录与抹除")
        act_settings = menu.addAction("⚙️ 核心人设与设置")
        act_tts = menu.addAction("🔊 语音朗读 (AI回复语音播报)")
        act_tts.setCheckable(True)
        act_tts.setChecked(self.tts_enabled)
        act_tts_set = menu.addAction("🎙️ 语音设置 (选择合成模型/音色)...")
        act_help = menu.addAction("📖 帮助中心")
        menu.addSeparator()
        act_exit = menu.addAction("🚪 退出桌宠")

        from ring import pick
        replay=menu.addAction("重播上一条语音")
        replay.setEnabled(bool(getattr(self,"last_voice","")) and self.tts_enabled)
        act_tts_set.setText("音色库与情境试听…")
        act_tts.setText("语音朗读")
        ensemble=menu.addAction("三人同屏")
        ensemble.setCheckable(True)
        ensemble.setChecked(self.config.get("ensemble",False))
        corpus=menu.addAction("自定义回复与聊天语料…")
        closet=menu.addAction("角色配饰…")
        room=menu.addAction("二维生活房间…")
        custom=menu.addAction("自定义行为与图集…")
        asr=menu.addAction("听写设置与错词修正…")
        mic=menu.addAction("取消听写" if self.dictation.active else "语音输入  "+(self.dictation.key or "快捷键被占用"))
        modes={menu.addAction("攀爬窗口侧边"):"攀爬",menu.addAction("侧坐到窗沿"):"窗沿"}
        for k,label in (("explore","自主探索窗口"),("impact","碰撞音效")):
            opt=menu.addAction(label)
            opt.setCheckable(True)
            opt.setChecked(self.config.get(k,True))
            options[opt]=k
        size41=menu.addAction("角色大小 · Ctrl + 滚轮")
        social=menu.addAction("伙伴一起玩")
        social.setEnabled(bool(self.partners))
        pairs=menu.addAction("伙伴自主互动")
        pairs.setCheckable(True);pairs.setChecked(self.config.get("duets41",True))
        front=menu.addAction("正坐到窗沿")
        groups={
            "互动":[learning44,center,editor,mask_editor,corpus,show_menu,social,pairs],
            "外观":[closet,themes,ensemble,animate,size41],
            "声音":[mic,asr,act_tts,act_tts_set,replay,list(options)[-1]],
            "行为":[custom,room,front,*modes,*list(options)[:4],list(options)[-2]],
            "历史":[act_history],
            "设置":[act_settings,list(options)[4],list(options)[5],act_help,act_exit]}
        action=pick(self,menu,self.mapToGlobal(event.pos()),groups)
        if action is None:return
        if action==replay:
            self.replay_voice()
            return
        if action in (center,learning44):
            if self.busy:return
            from mind42.panel import Center
            dlg=Center(self)
            if action==learning44:dlg.tabs.setCurrentIndex(2)
            dlg.exec_();dlg.deleteLater()
            self.mind.sync(self);self.refresh_score()
            return
        if action==custom:
            from custom_actions import Actions
            dlg=Actions(self)
            try:dlg.exec_()
            finally:dlg.deleteLater()
            return
        if action==asr:return self.dictation.settings()
        if action==mic:return self.dictation.toggle()
        if action==closet:return self.open_wardrobe()
        if action==room:return self.open_room()
        if action==corpus:
            from corpus import Editor
            Editor(self).exec_()
            return
        if action==size41:
            import together
            return together.size_dialog(self)
        if action==pairs:
            self.config["duets41"]=pairs.isChecked();save_json(CONFIG_FILE,self.config);return
        if action==social:return self.duet.start(True)
        if action==front:
            self.config["animated"]=True
            if not self.ledge.start("窗沿"):self.motion.preview("正坐")
            self.ledge.front=True
            return
        if action in modes:
            self.config["animated"]=True
            if not self.ledge.start(modes[action]):
                self.pet_say("拖到窗口上沿即可坐下，也可以拖到屏幕侧边攀爬。")
            return
        if action in (editor,mask_editor):
            dlg=Studio(self,int(action==mask_editor))
            try:dlg.exec_()
            finally:dlg.deleteLater()
            for other in self.partners:other.touch.rows=self.touch.rows
            return
        if action==ensemble:
            self.config["ensemble"]=ensemble.isChecked()
            save_json(CONFIG_FILE,self.config)
            self.sync_partners()
            return
        if action in skins:
            self.select_skin(skins[action])
            return
        if action in motions:
            self.config["animated"]=True
            save_json(CONFIG_FILE,self.config)
            self.motion.preview(motions[action])
            self.say_action(motions[action])
            self.refresh_score()
            return
        if action==animate:
            self.config["animated"]=animate.isChecked()
            save_json(CONFIG_FILE,self.config)
            self.update_character_image("normal5" if self.is_sleeping else "normal1")
            self.refresh_score()
            return
        if action in options:
            key=options[action]
            if action.isChecked() and key=="online":
                desc="开启后，主动输入的消息、角色和主人设定会发往配置的 API。"
                if QMessageBox.question(self,"确认开启",desc,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
                    return
            self.config[key]=action.isChecked()
            for other in self.partners:
                if key not in ("windows","document"):other.config[key]=self.config[key]
                if key in ("autonomy","explore") and not self.config[key]:other.ledge.stop()
            if key in ("autonomy","explore") and not self.config[key]:self.ledge.stop()
            save_json(CONFIG_FILE,self.config)
            self.refresh_score()
            if key=="autonomy" and not self.config[key]:
                self.is_sleeping=False
                self.update_character_image("normal1")
            return
        if action == act_history:
            HistoryDialog(self).exec_()
        elif action == act_settings:
            SettingsDialog(self.config, self).exec_()
        elif action == act_tts:
            self.toggle_tts(not self.tts_enabled)
        elif action == act_tts_set:
            TTSDialog(self.config, self.tts_worker, self).exec_()
        elif action == act_help:
            self.open_readme()
        elif action == act_exit:
            self.bubble.close()
            self.close()

    def pet_say(self, text):
        self._update_bubble_position()
        self.start_mouth_anim()
        self.bubble.speak(text)
        if self.motion.until>time.monotonic():
            self.motion.until+=min(12,len(text)*.045)
            self.motion.fade=self.motion.until+10
        self._update_bubble_position()

    def _update_bubble_position(self):
        pos = self.pos()
        rect=self.screen().availableGeometry()
        self.bubble.move(max(rect.left(),min(rect.right()-285,pos.x()-100)),
                         max(rect.top(),min(rect.bottom()-170,pos.y()-110)))

    def handle_user_input(self):
        user_text = self.input_edit.text().strip()
        if self.busy or not user_text:
            return
        self.dictation.edited()
        self.busy=True
        self.duet.stop()
        self.ledge.stop()
        self.is_sleeping=False
        self.companion.last_mouse=time.monotonic()
        self.input_edit.clear()
        self.input_edit.clearFocus()
        self.last_user_activity = time.time()

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        history = load_json(HISTORY_FILE, [])
        history.append({"skin":self.touch.skin,"time": now_str, "role": "user", "content": user_text})
        save_json(HISTORY_FILE, history)

        try:
            k=self.touch.skin
            result=self.mind.event(k,"消息",user_text,"聊天")
            self.mind.sync(self)
            self.cognitive_prompt=self.mind.prompt(k,result)
            self.local_answer=result.reply or self.brain.respond(user_text)[0]
            mood,pose=reaction(user_text,self.mind.tone(k),0)
            import multitask
            (mood,pose),self.analysis=multitask.choose(user_text,(mood,pose))
            if not result.reply and self.analysis and self.local_answer.startswith("这个说法我还不熟") and min(v[1] for v in self.analysis.values())>.78:
                self.local_answer={"互动":"好呀，看我来试试！","陪伴":"好，我就在这里，陪你坐一会儿。","阅读":"我们一起读一会儿吧。","安慰":"我在听。想慢慢说，还是让我陪你安静一会儿？","休息":"晚安，先好好休息。","音乐":"来，跟着我一起动一动。","分享":"太棒了！这一步值得庆祝。","问候":"你好，好久不见。","告别":"回头见，路上慢一点。","思考":"让我想想，先从哪一步说起呢？"}.get(self.analysis["意图"][0],self.local_answer)
            if result.pose:
                mood,pose=result.mood,result.pose
            if not result.reply and self.local_answer.startswith("这个说法我还不熟"):
                from mind42.orchestrator import sensitive
                if not sensitive(user_text):
                    with self.mind.s.db:self.mind.learn.collect(k,user_text,"","未识别输入")
            self.motion.pending=(mood,pose)
        except Exception as exc:
            self.busy=False
            self.pet_say("本地回复失败："+str(exc))
            return
        self.refresh_score()
        if self.config["online"] and not result.local:
            threading.Thread(target=self._call_ai_api,args=(user_text,),daemon=True).start()
        else:
            self._on_ai_reply(self.local_answer)

    def _call_ai_api(self, prompt):
        api_url = self.config.get("api_url", "")
        api_key = self.config.get("api_key", "")
        profile = self.config.get("master_profile", {}) or {}
        character = self.config.get("character", {}) or {}

        char_name = cast.NAMES[self.touch.skin]
        char_ref = (character.get("self_reference") or "").strip()
        char_species = (character.get("species") or "").strip()
        char_persona = (character.get("personality") or "").strip()

        identity_parts = []
        if char_name:
            identity_parts.append(f"你的名字叫{char_name}")
        if char_ref:
            identity_parts.append(f"自称'{char_ref}'")
        if char_species:
            identity_parts.append(f"是一只{char_species}桌宠")
        identity = "，".join(identity_parts)
        if identity:
            identity += "。"
        if char_persona:
            identity += f"性格：{char_persona}。"
        if identity:
            identity += "\n"

        nick = (profile.get("nickname") or "").strip()
        call = (profile.get("oc_call_master") or "").strip()
        rel = (profile.get("relationship") or "").strip()
        birth = (profile.get("birthday") or "").strip()
        profile_parts = []
        if nick:
            profile_parts.append(f"主人昵称：{nick}")
        if call:
            profile_parts.append(f"你称呼主人为：{call}")
        if rel:
            profile_parts.append(f"你与主人的关系：{rel}")
        if birth:
            profile_parts.append(f"主人生日：{birth}")
        profile_info = "；".join(profile_parts)
        if profile_info:
            profile_info += "。\n"

        reminder = ""
        if char_name and call:
            reminder = f"务必牢记：你是{char_name}，主人是主人；'{call}'是主人的称呼，绝不是你的名字；不要擅自创造其他身份。\n"
        elif char_name:
            reminder = f"务必牢记：你是{char_name}，不要擅自创造其他身份。\n"

        profile_header = ""
        if identity:
            profile_header += f"【你的身份】{identity}"
        if profile_info:
            profile_header += f"【御主档案】{profile_info}"
        profile_header += f"当前你的情绪状态：{self.mood_state}。\n" + reminder
        full_system_prompt = profile_header + self.config.get("system_prompt", "").replace("你是小芽","你是"+char_name) + "\n" + self.cognitive_prompt

        try:
            from urllib.parse import urlsplit
            endpoint=urlsplit(api_url)
            if endpoint.scheme!="https" and not (endpoint.scheme=="http" and endpoint.hostname in ("localhost","127.0.0.1","::1")):
                raise ValueError("请使用 HTTPS 或本机接口")
            headers={"Content-Type":"application/json"}
            api_key=api_key or os.getenv("XIAOYA_API_KEY","")
            if api_key:
                headers["Authorization"]="Bearer "+api_key
            messages=[{"role":"system","content":full_system_prompt},{"role":"user","content":prompt}]
            payload={"model":self.config["model"],"messages":messages,"max_tokens":150}
            req=urllib.request.Request(api_url,data=json.dumps(payload).encode(),headers=headers)
            class NoRedirect(urllib.request.HTTPRedirectHandler):
                def redirect_request(self,*args):
                    return None
            with urllib.request.build_opener(NoRedirect).open(req,timeout=25) as resp:
                reply=json.load(resp)["choices"][0]["message"]["content"].strip()
                if not reply:
                    raise ValueError("空回复")
        except Exception as exc:
            reply="API 未接通（"+str(getattr(exc,"code",type(exc).__name__))+"），改用本地。"+self.local_answer
        self.reply_ready.emit(reply)

    def _on_ai_reply(self,text):
        self.busy=False
        if self.motion.pending:
            mood,pose=self.motion.pending
            self.motion.pending=None
            self.motion.play(pose,3.9,mood)
        hist=load_json(HISTORY_FILE,[])
        hist.append({"skin":self.touch.skin,"time":datetime.now().strftime("%Y-%m-%d %H:%M"),"role":"assistant","content":text})
        save_json(HISTORY_FILE,hist)
        self.update_character_image("normal1")
        self.pet_say(text)
        self._speak_ai_reply(text)

    def say_action(self,action):
        line,shift=voice_lines.reply(action,self.mind.tone(self.touch.skin),self.mood_value)
        if self.touch.skin=="yu" and action=="摇尾":line="围巾也跟着风动起来了。"
        self.pet_say(line)
        self._speak_ai_reply(line,shift,action)

    def cast_voice(self,skin):
        enabled=self.config.get("tts",{}).get("enabled",False)
        cfg=dict(self.config.get("cast_voices",{}).get(skin,{}))
        if not cfg:
            cfg=dict(engine="vits",voice={"forest":"vits:41","classic":"vits:45","yu":"vits:21"}[skin],rate=0,sapi_rate=165)
        cfg["enabled"]=enabled
        self.config["tts"]=cfg
        return cfg

    def replay_voice(self):
        if self.tts_enabled and getattr(self,"last_voice",None):
            self.tts_worker.clear()
            self.tts_worker.speak(self.last_voice,self.last_shift,self.last_profile)

    def _speak_ai_reply(self, text, shift=None, action=None, score=None, mood=None):
        self.last_voice=text
        if shift is None:
            shift=voice_lines.shade(text,self.mind.tone(self.touch.skin),self.mood_value,self.motion.pose)[1]
        self.last_shift=shift
        if score is None:score=self.mind.tone(self.touch.skin)
        if mood is None:mood=self.mood_value
        key=f"{action or self.motion.pose}|{0 if score<30 else 1 if score<75 else 2}|{0 if mood<40 else 1 if mood<80 else 2}"
        bound=self.config.get("tts",{}).get("bindings",{}).get(key)
        self.last_profile=self.tts_worker.get_settings()
        self.last_profile["pronounce"]=self.config["tts"].get("pronounce","")
        if bound:
            self.last_profile.update(engine=bound.split(":")[0],voice=bound)
        self.voice_bar.setText("▶  "+text[:11]+("…" if len(text)>11 else "")+"  · 重播")
        self.voice_bar.setToolTip(text)
        self.voice_bar.setEnabled(True)
        if self.tts_enabled:
            self.tts_worker.speak(text,shift,self.last_profile)

    def toggle_tts(self, enabled):
        self.tts_enabled = enabled
        self.voice_bar.setVisible(enabled)
        import together
        together.resize(self)
        area=self.screen().availableGeometry()
        self.move(self.x(),max(area.top(),min(self.y(),area.bottom()-self.height()+1)))
        self.config.setdefault("tts", {})["enabled"] = enabled
        save_json(CONFIG_FILE, self.config)
        if not enabled:
            self.tts_worker.clear()
            self.pet_say("语音朗读已关闭，安静模式启动~")
        else:
            self.pet_say("语音朗读已开启！主人想听我说话吗？")

    def shutdown(self):
        if getattr(self,"_closing",False):return
        self._closing=True
        self.duet.stop();self.dictation.close()
        for timer in self.findChildren(QTimer):timer.stop()
        self.companion.stop()
        self.ledge.stop()
        for partner in list(self.partners):partner.close()
        self.partners.clear()
        for timer in self.bubble.findChildren(QTimer):timer.stop()
        self.bubble.close()
        for dialog in self.findChildren(QDialog):dialog.close()
        self.tts_worker.stop()
        self.trainer.close()
        self.mind.s.db.close()

    def closeEvent(self,event):
        try:self.shutdown()
        finally:
            event.accept()
            if getattr(self,"owns_event_loop",False):QApplication.instance().quit()

    def _one_second_loop(self):
        if self._closing:return
        if not (self.busy or self.dictation.active or self.duet.pair or QApplication.activeModalWidget()):
            for actor in [self]+self.partners:
                if actor.is_speaking or actor.touch.active:continue
                line=self.mind.reminder(actor.touch.skin)
                if line:
                    actor.pet_say(line)
                    if not self.mind.quiet(actor.touch.skin):actor._speak_ai_reply(line)
        self.mind.sync(self)
        self.refresh_score()

    def open_readme(self):
        dlg=Studio(self,2)
        try:dlg.exec_()
        finally:dlg.deleteLater()


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    app = QApplication(sys.argv)
    pet = DesktopPet()
    pet.owns_event_loop=True
    app.aboutToQuit.connect(pet.shutdown)
    pet.show()
    sys.exit(app.exec_())
