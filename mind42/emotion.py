import math

IMPACT={"喜悦":(.36,.32,.19),"压力":(-.26,.21,-.16),"疲惫":(-.14,-.31,-.07),
        "陪伴":(.15,-.06,.05),"触摸":(.1,.05,.04),"同伴":(.18,.16,.07),
        "休息":(.05,-.24,.13),"探索":(.08,.18,.09),"纠错":(-.08,.09,-.12)}
def clip(v):return max(-1.,min(1.,v))
def update_emotion(person,state,now,event=""):
    dt=max(0,now-state.get("at",now))
    fast=state.get("fast",[0]*3);slow=state.get("slow",[0]*3)
    power=1
    if event and event==state.get("last"):power=.15+.85*(1-math.exp(-max(0,now-state["last_at"])/110))
    impulse=IMPACT.get(event,(0,0,0))
    for i,v in enumerate(impulse):
        v*=power*(.78+.3*person.warmth)
        fast[i]=clip(fast[i]*math.exp(-dt/(100+80*person.patience))+v*.82*(1-abs(fast[i])))
        slow[i]=clip(slow[i]*math.exp(-dt/10800)+v*.18*(1-abs(slow[i])))
    state.update(fast=fast,slow=slow,at=now)
    if event:state.update(last=event,last_at=now)
    return tuple(clip(b+f+s) for b,f,s in zip(person.baseline,fast,slow))

def describe(pad):
    p,a,d=pad
    if p<-.1:return "担心" if a>0 else "低落"
    if a<-.35:return "安静"
    if p>.48:return "兴奋" if a>.42 else "开心"
    return "好奇" if a>.27 else "从容" if d>.3 else "平静"
