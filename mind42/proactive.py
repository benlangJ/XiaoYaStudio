from datetime import datetime,date
import random
from .adaptation import prefs
from .personality import get_personality

def quiet(s,k):
    h=datetime.fromtimestamp(s.clock()).hour
    a,b=s.get("*","quiet",[23,7])
    return prefs(s,k).get("主动")=="暂停" or (a<=h<b if a<=b else h>=a or h<b)
def evaluate_actions(s,k,pad,idle,busy=False):
    now=s.clock();dt=datetime.fromtimestamp(now)
    if busy or quiet(s,k) or idle<35:return None
    pref=prefs(s,k);person=get_personality(k)
    feedback=s.get(k,"feedback",{}).get("estimate",.5)
    interval={"少说":1150,"积极":240}.get(pref.get("主动"),560)
    elapsed=now-s.get(k,"last_chat",0)
    if elapsed<max(140,interval*(1.45-feedback)*(.85+.45*person.independence)):return None
    recent=s.get(k,"history",[])
    candidates=[]
    def add(key,motive,relevance,line,act,event=None):
        cost=.36 if idle<60 else .08
        score=.42*motive+.24*relevance+.16*min(idle/110,1)+.18*feedback-.3*cost-.16*recent.count(key)
        candidates.append((score,key,line,act,event))
    for r in s.rows(k,"情景"):
        if r["status"]!="待回访" or not r["due"]:continue
        age=(dt.date()-date.fromisoformat(r["due"])).days
        if age>3:
            s.db.execute("UPDATE memory SET status='过期' WHERE id=?",(r["id"],));continue
        if age==0 and dt.hour>=17 or 0<age<=3:
            add("回访",1,.99,"你之前提到的"+r["topic"]+"，进展怎么样了？","歪头",r)
    if 0<now-s.get(k,"stress",0)<6*3600:add("关心",.91,person.warmth,"刚才听你说有些不容易，现在好一点了吗？","正坐")
    interests=[r for r in s.rows(k,"用户偏好") if r["topic"].startswith("兴趣·")]
    if interests:
        topic=random.choice(interests)["content"]
        add("兴趣",person.curiosity,.85,"你说过喜欢"+topic+"，最近有什么新发现吗？","笑眼")
    if pad[1]<0 or idle>90:add("邀请",.57,.5,"要不要一起歇一会儿？我去泡杯茶。","喝茶")
    add("日常",min(1,person.sociability+pad[0]*.3+elapsed/9000),.46,None,"挥手")
    best=max(candidates,key=lambda c:c[0])
    return best if best[0]>=.51 else None

def activity(person,pad,hour,previous):
    if hour>=23 or hour<6 or pad[1]<-.35:pool=["打盹","正坐","侧坐","看星星"]
    elif pad[1]>.4:pool=["跳绳","运动","律动","庆祝"]
    else:pool=list(person.activities)*2+["正坐","侧坐","喝茶","运动","泡泡浴","背面","听歌","读书","浇水","接雪花","思考","摇尾"]
    return random.choice([x for x in pool if x!=previous] or pool)
