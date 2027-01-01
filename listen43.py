"""单句本地听写。独立进程退出时释放麦克风和模型，不保存录音。"""
import sys,time,wave,re
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
DATA=ROOT/"sense43"
sys.path.insert(0,str(ROOT/"neural_runtime"))
import sherpa_onnx as so

def detector():
    cfg=so.VadModelConfig()
    cfg.silero_vad.model=str(DATA/"silero_vad.onnx")
    cfg.silero_vad.threshold=.43
    cfg.silero_vad.min_speech_duration=.18
    cfg.silero_vad.min_silence_duration=1.08
    cfg.silero_vad.max_speech_duration=18
    cfg.sample_rate=16000
    return so.VoiceActivityDetector(cfg,buffer_size_in_seconds=23)

def recognizer():
    return so.OfflineRecognizer.from_sense_voice(model=str(DATA/"model.int8.onnx"),
        tokens=str(DATA/"tokens.txt"),language="zh",use_itn=True,num_threads=3)

def mono(pcm,rate,channels):
    x=np.frombuffer(pcm,dtype="<i2").astype(np.float32)/32768
    if channels>1:x=x.reshape(-1,channels).mean(axis=1)
    if rate!=16000:
        from scipy.signal import resample_poly
        x=resample_poly(x,16000,rate)
    return np.ascontiguousarray(x,dtype=np.float32)

def wav(path):
    with wave.open(str(path),"rb") as f:
        if f.getsampwidth()!=2:raise ValueError("仅支持 PCM16")
        return mono(f.readframes(f.getnframes()),f.getframerate(),f.getnchannels())

def speech(blocks):
    vad=detector()
    pending=np.empty(0,dtype=np.float32)
    count=0;started=False
    for chunk in blocks:
        pending=np.concatenate((pending,chunk))
        while len(pending)>=512:
            vad.accept_waveform(pending[:512])
            pending=pending[512:];count+=512
            if vad.is_speech_detected():started=True
            if not vad.empty():return np.array(vad.front.samples,dtype=np.float32)
            if (not started and count>=8*16000) or count>=21*16000:break
        else:continue
        break
    vad.flush()
    if not vad.empty():return np.array(vad.front.samples,dtype=np.float32)
    return np.empty(0,dtype=np.float32)

def correct(t):
    t=re.sub(r"<\|[^|]*\|>","",t).strip()
    t=re.sub(r"(?<=[\u4e00-\u9fff]) +(?=[\u4e00-\u9fff])","",t)
    # 只在独立呼唤时消除角色名的同音误识。
    greeting=r"^(你好[，, ]*)?"
    context=r"(?=[，。！？,!? ]|你好|帮我|陪我|你在|出来|听我|今天|$)"
    t=re.sub(greeting+r"(?:小[雅牙丫亚鸭]|萧牙|晓芽)"+context,r"\1小芽",t)
    t=re.sub(greeting+r"(?:玉川|雨川|宇川|羽川|语川)"+context,r"\1屿川",t)
    t=re.sub(r"(?<=森林)学[着这](?=添加|换|戴|[，。！？]|$)","学者",t)
    return re.sub(r"(?<=打开)(?:盟版|蒙板|蒙版)","蒙版",t)

def decode(model,x):
    if len(x)<2800:return ""
    x=x-x.mean()
    peak=float(np.max(np.abs(x)))
    if peak<.001:return ""
    x=np.clip(x*min(9,.88/peak),-1,1)
    stream=model.create_stream()
    stream.accept_waveform(16000,np.pad(x,(2560,4800)).astype(np.float32))
    model.decode_stream(stream)
    return correct(stream.result.text)

def microphone():
    from PyQt5.QtCore import QCoreApplication
    from PyQt5.QtMultimedia import QAudio,QAudioDeviceInfo,QAudioFormat,QAudioInput
    app=QCoreApplication([])
    device=QAudioDeviceInfo.defaultInputDevice()
    if device.isNull():raise RuntimeError("未找到默认麦克风")
    fmt=QAudioFormat()
    fmt.setCodec("audio/pcm");fmt.setSampleType(QAudioFormat.SignedInt)
    fmt.setSampleSize(16);fmt.setByteOrder(QAudioFormat.LittleEndian)
    for rate,channels in ((16000,1),(48000,1),(48000,2),(44100,1),(44100,2)):
        fmt.setSampleRate(rate);fmt.setChannelCount(channels)
        if device.isFormatSupported(fmt):break
    else:raise RuntimeError("麦克风不支持常用 PCM 格式")
    if rate!=16000:from scipy.signal import resample_poly
    audio=QAudioInput(device,fmt)
    audio.setBufferSize(rate*channels*2)
    pipe=audio.start()
    try:
        if not pipe or audio.error()!=QAudio.NoError:raise RuntimeError("无法打开麦克风")
        print("READY",flush=True)
        size=rate//10*channels*2
        data=bytearray();deadline=time.monotonic()+23
        while time.monotonic()<deadline:
            app.processEvents()
            if audio.state()==QAudio.StoppedState:raise RuntimeError("麦克风停止工作")
            data.extend(bytes(pipe.readAll()))
            while len(data)>=size:
                yield mono(data[:size],rate,channels)
                del data[:size]
            time.sleep(.015)
    finally:audio.stop()

def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv)>1:
        print("READY",flush=True)
        x=speech([wav(sys.argv[1])])
    else:
        from contextlib import closing
        with closing(microphone()) as blocks:x=speech(blocks)
    if not len(x):return 2
    print("DECODING",file=sys.stderr,flush=True)
    text=decode(recognizer(),x)
    if not text:return 2
    print("TEXT");print(text,flush=True)
    return 0
if __name__=="__main__":sys.exit(main())
