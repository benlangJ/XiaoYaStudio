"""按需加载 AISHELL-3，所有推理都在桌宠的语音线程。"""
from pathlib import Path
import sys,io,wave,threading
import numpy as np
BASE=Path(__file__).resolve().parent
DATA=BASE/"vits-icefall-zh-aishell3"
sys.path.insert(0,str(BASE/"neural_runtime"))
SPEAKERS=(DATA/"speakers.txt").read_text().splitlines()
model=None
kokoro=None
K=BASE/"kokoro-int8-multi-lang-v1_1"
def bilingual():
    names={0:"轻快",5:"清亮",45:"森林学者推荐",55:"小芽推荐",80:"屿川推荐",102:"低沉"}
    return [(f"中英双语 {i:03d}   "+names.get(i,""),f"kokoro:{i}") for i in range(103)]
def new_model(so):
    k=so.OfflineTtsKokoroModelConfig(model=str(K/"model.int8.onnx"),voices=str(K/"voices.bin"),
        tokens=str(K/"tokens.txt"),data_dir=str(K/"espeak-ng-data"),
        lexicon=",".join(str(K/n) for n in ["lexicon-us-en.txt","lexicon-zh.txt"]))
    cfg=so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(kokoro=k,num_threads=3),
        rule_fsts=",".join(str(K/n) for n in ["phone-zh.fst","date-zh.fst","number-zh.fst"]))
    return so.OfflineTts(cfg)

guard=threading.Lock()
def voices():
    return [(f"中文 {i:03d}    ·    {label}",f"vits:{i}") for i,label in enumerate(SPEAKERS)]
def synth(text,voice="vits:21",speed=1):
    global model,kokoro
    import sherpa_onnx as so
    with guard:
        dual=voice.startswith("kokoro:")
        if dual and kokoro is None:kokoro=new_model(so)
        if not dual and model is None:
            vits=so.OfflineTtsVitsModelConfig(model=str(DATA/"model.onnx"),lexicon=str(DATA/"lexicon.txt"),tokens=str(DATA/"tokens.txt"))
            cfg=so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(vits=vits,num_threads=2),
                rule_fsts=",".join(str(DATA/n) for n in ("phone.fst","date.fst","number.fst")))
            model=so.OfflineTts(cfg)
        active=kokoro if dual else model
        sid=int(voice.split(":")[-1]) if dual or voice.startswith("vits:") else 21
        if not 0<=sid<active.num_speakers:raise ValueError("音色编号超出范围")
        audio=active.generate(text,sid=sid,speed=max(.65,min(1.55,speed)))
        pcm=(np.clip(audio.samples,-1,1)*30000).astype("<i2")
        if not pcm.size or not pcm.any():raise ValueError("没有可合成的中文")
        result=io.BytesIO()
        with wave.open(result,"wb") as w:
            w.setparams((1,2,audio.sample_rate,0,"NONE","not compressed"))
            w.writeframes(pcm.tobytes())
        return result.getvalue()
if __name__=="__main__":
    for i in (21,41,45):
        b=synth("今天想聊点什么？我在窗边等你。",f"vits:{i}")
        print(i,len(b),model.num_speakers,len(SPEAKERS))
        (BASE/f"试听{i}.wav").write_bytes(b)


from functools import lru_cache
import re
def pronounce(text,pairs):
    mapping={}
    for row in pairs.splitlines()[:80]:
        key,_,value=row.partition("=")
        if key.strip() and value.strip():mapping[key.strip()]=value.strip()[:60]
    if mapping:text=re.sub("|".join(map(re.escape,sorted(mapping,key=len,reverse=True))),lambda m:mapping[m[0]],text)
    return text[:1800]
@lru_cache(maxsize=12)
def cached(text,voice,speed):
    return synth(text,voice,speed)
