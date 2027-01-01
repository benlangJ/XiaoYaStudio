import re,time
from datetime import datetime,timedelta
from dataclasses import dataclass
from .personality import get_personality
from .emotion import update_emotion,describe
from .memory import Store
from .adaptation import prefs,observe,update_profile
from .learning import Pipeline,predict
from .proactive import evaluate_actions,activity,quiet

@dataclass
class InteractionEvent:
    skin:str
    event_type:str
    content:str
    source:str="聊天"

@dataclass
class CognitionResult:
    reply:str=""
    intent:str="交谈"
    strategy:str="自然回应"
    pose:str=""
    mood:str=""
    local:bool=False

def sensitive(t):
    return bool(re.search(r"开玩笑|假如|如果|假设|假装|比如说|验证码|卡号|密码|密钥|sk-|身份证|我朋友|他明天|她明天|我是亿万富翁|别记|不要记",t,re.I))

class Mind:
    def __init__(self,path,clock=time.time):
        self.s=Store(path,clock);self.clock=clock;self.learn=Pipeline(self.s)
        self.last={};self.last_check={}
    def pad(self,k,event=""):
        old=self.s.get(k,"pad",{})
        result=update_emotion(get_personality(k),old,self.clock(),event)
        if event:self.s.set(k,"pad",old)
        return result
    def tone(self,k):
        p,a,d=self.pad(k)
        return round(max(0,min(100,40+35*a+32*p+12*d)))
    def sync(self,p):
        pad=self.pad(p.touch.skin)
        p.mood_value=round(50+pad[0]*50)
        p.mood_state=describe(pad)
    def event(self,k,kind,text,source="桌面"):
        return self.process_interaction(InteractionEvent(k,kind,text,source))
    def process_interaction(self,event):
        k=event.skin;s=self.s;now=self.clock()
        with s.db:
            if event.event_type!="消息":
                kind=event.event_type;act=event.content
                impact={"触摸":"触摸","伙伴":"同伴"}.get(kind,"休息" if act in ("正坐","睡觉","侧坐","喝茶","打盹") else "探索")
                self.pad(k,impact)
                s.store(k,"互动" if kind=="触摸" else "虚拟经历",kind+"·"+act,act,event.source,importance=.32)
                return
            self.feedback(k,True,event.content)
            s.prune(k)
            t=event.content.strip().rstrip("。！？!?")
            previous=s.get(k,"context",{})
            if now-previous.get("at",0)>1800:previous={}
            result=self.interpret(k,t,previous)
            self.last[k]=result
            if not sensitive(t) and result.intent!="纠错":
                s.set(k,"context",dict(text=t[:160],at=now,intent=result.intent))
            return result
    def feedback(self,k,answered=False,text=""):
        s=self.s;pending=s.get(k,"pending")
        if not pending:return
        age=self.clock()-pending
        if age>180:observe(s,k,"未回应")
        elif answered and len(text.strip())>=6:observe(s,k,"延续")
        elif not answered:return
        s.set(k,"pending",None)
    def interpret(self,k,t,prev):
        s=self.s;person=get_personality(k);now=self.clock()
        today=datetime.fromtimestamp(now).date()
        def respond(text,intent="回忆",act="笑眼",strategy="按用户陈述回应",private=True):
            return CognitionResult(text,intent,strategy,act,describe(self.pad(k)),private)
        if t in ("好感度","关系","亲密度"):return respond("我会记得你告诉我的事，也会尊重你的习惯。我们之间不用分数来衡量。")
        if sensitive(t):return CognitionResult()
        setting=update_profile(s,k,t)
        if setting:
            s.set(k,"pending",None)
            return respond(setting,"偏好","正坐","尊重边界")
        hit=self.learn.exact(k,t)
        if hit:return respond(hit,"审核语料")
        settings=prefs(s,k)
        from model import mood as language_mood
        distressed=language_mood(t)=="难过" or bool(re.search("紧张|焦虑|难过|失败|压力|伤心|没通过|不顺利|没完成",t))
        if distressed:
            self.pad(k,"压力");s.set(k,"stress",now)
        elif re.search("好累|疲惫|累坏|太累|很累",t):self.pad(k,"疲惫")
        elif re.search("完成|成功|不错|通过|开心|谢谢|喜欢你",t):
            self.pad(k,"喜悦");s.set(k,"stress",0)
        elif re.search("你好|晚安|抱抱",t):self.pad(k,"陪伴")
        fix=re.fullmatch(r"(?:纠正[：:]?|记住[：:]?)(.{1,48}?)(?:是|[=＝])(.{1,100})",t)
        if fix:
            key,val=fix.groups();s.store(k,"知识",key,val,"用户纠正")
            self.pad(k,"纠错")
            return respond(f"记下了，你告诉我{key}是{val}。","纠错","思考")
        edit=re.match(r"(?:答错了[，,：:]?|应该回答[：:]?|正确回答是[：:]?)(.+)",t)
        if edit and prev.get("text"):
            self.learn.collect(k,prev["text"],edit[1],"用户纠错")
            self.pad(k,"纠错")
            return respond("这条纠正已放入待审核样本，你可以在陪伴中心确认。","纠错","思考")
        name=re.fullmatch(r"(?:我叫|叫我|我的名字是)([\w·]{1,12})",t)
        if name:
            s.store(k,"用户偏好","称呼",name[1]);return respond("记住啦，"+name[1]+"！","偏好")
        if t in ("我是谁","你记得我吗","我叫什么","我叫什么名字"):
            return respond("你叫"+settings["称呼"]+"呀！" if "称呼" in settings else "我还不知道该怎么称呼你。")
        if t in ("我喜欢什么","我有哪些爱好","还记得我喜欢什么吗"):
            topics=[v for a,v in settings.items() if a.startswith("兴趣·")]
            return respond("你说过喜欢"+"、".join(topics)+"。" if topics else "还没听你明确说过。")
        like=re.fullmatch(r"我(?:现在|最近)?(不再喜欢|不喜欢|喜欢|爱好是)([^，。！？?]{1,26})",t)
        if like and like[2] not in ("你","小芽"):
            topic=like[2].removesuffix("了")
            if like[1].startswith("不"):
                s.db.execute("DELETE FROM memory WHERE skin=? AND topic=?",(k,"兴趣·"+topic))
                return respond("好，以后不再把"+topic+"当成你的兴趣。","偏好")
            s.store(k,"用户偏好","兴趣·"+topic,topic)
            return respond("原来你也喜欢"+topic+"！" if k=="classic" else "我记住了，你喜欢"+topic+"。","偏好")
        reminder=re.fullmatch(r"(今天|明天|后天)?(上午|下午|晚上)?(\d{1,2})(?:[：:](\d{1,2})|点(?:(\d{1,2})分?)?)提醒我(.{1,70})",t)
        if reminder:
            day,period,hour,minute,minute2,task=reminder.groups()
            h=int(hour);minute=int(minute or minute2 or 0)
            if period in ("下午","晚上") and h<12:h+=12
            if h>23 or minute>59:return respond("时间不太对，请用 24 小时制再说一次。","澄清")
            date=today+timedelta(days={None:0,"今天":0,"明天":1,"后天":2}[day])
            target=datetime.combine(date,datetime.min.time()).replace(hour=h,minute=minute)
            if target.timestamp()<=now:return respond("这个时间已经过了。你想改到什么时候？","澄清")
            s.store(k,"提醒",task,task,"明确请求",target.isoformat(timespec="minutes"),"待提醒",1,1)
            return respond(f"记下了，{date.month}月{date.day}日 {h:02}:{minute:02} 提醒你{task}。需要保持这个角色运行。","提醒")
        if t.startswith("取消提醒"):
            s.db.execute("DELETE FROM memory WHERE skin=? AND kind='提醒' AND topic=?",(k,t[4:].strip(" ：:")))
            return respond("已检查并移除匹配的提醒。","取消")
        if re.search("刚才.*(说了|说的|说过|聊了)",t) and prev:return respond("刚才你说的是“"+prev["text"]+"”。")
        if re.search("你刚才在做什么|你刚才做了什么|你今天做了什么",t):
            life=s.rows(k,"虚拟经历")
            return respond("我在桌面上"+life[0]["content"]+"。" if life else "今天还没记录到活动。")
        if re.search("我平时|我通常|我每天",t) and not re.search("吗|什么|几点",t):
            category="作息" if re.search("睡|起床|醒",t) else "工作" if re.search("工作|上班|学习|下班",t) else "生活习惯"
            s.store(k,"用户偏好",category,t)
            return respond("记住了，你说的是“"+t+"”。","偏好")
        topics=re.findall(r"核磁共振实验|核磁实验|面试|考试|答辩|开会|会议|实验|出差|比赛|汇报|项目|旅行|约会|演讲|上课|复试|毕业|论文",t)
        day=re.search(r"今天|明天|后天|大后天|下周[一二三四五六日天]|\d{1,2}月\d{1,2}日",t)
        history=s.rows(k,"情景")
        pending=[r for r in history if r["status"] in ("待回访","已回访")]
        topic=topics[0] if topics else ""
        if not topic and len(pending)==1 and re.search("改到|推迟|取消|改期|结束了|完成了|还不错|通过了|没通过|不去了",t):topic=pending[0]["topic"]
        if not topic and day and re.search("我要|我打算|我计划|我准备",t):
            topic=re.split("[，,。]",re.split("我要|我打算|我计划|我准备",t)[-1])[0].replace(day[0],"")[:28]
        if topic and re.search("取消|不去了|不参加了",t):
            s.db.execute("UPDATE memory SET status='取消',updated=? WHERE skin=? AND topic=? AND kind='情景'",(now,k,topic))
            return respond("好的，不再回访这件事。","取消")
        if topic and day and not re.search("还记得|什么|吗$|有没有|结束了|完成了|已经|不打算|不想|不去|是否|可能|也许|不确定|他要|她要|朋友|听说",t):
            label=day[0]
            if "月" in label:
                m,d=map(int,re.findall(r"\d+",label))
                try:
                    due=today.replace(month=m,day=d)
                    if due<today:due=due.replace(year=today.year+1)
                except ValueError:return respond("日期没有对上，可以再说一遍吗？","澄清")
            elif label.startswith("下周"):due=today+timedelta(days=7-today.weekday()+"一二三四五六日".index(label[-1].replace("天","日")))
            else:due=today+timedelta(days={"今天":0,"明天":1,"后天":2,"大后天":3}[label])
            for old in history:
                if old["topic"]==topic and old["status"]=="完成":
                    s.db.execute("UPDATE memory SET topic=? WHERE id=?",(topic+"·记录"+str(old["id"]),old["id"]))
            s.store(k,"情景",topic,t,"对话计划",due.isoformat(),"待回访",.91)
            s.set(k,"last_chat",now)
            line=f"记住了，{due.month}月{due.day}日的{topic}。"
            if "紧张" in t:line+="紧张也没关系，慢慢来。我在这里陪你。"
            return respond(line,"计划","正坐","先倾听")
        if topic and re.search("结束了|完成|成功|通过|失败|还不错|顺利|没过|做完|搞定",t) and not re.search("希望|能否|会不会|祝|了吗|了吗|怎么样",t):
            bad=bool(re.search("失败|没过|没通过|不顺利|没完成",t))
            if "没完成" in t:return respond("还在进行中，我先不把它记成完成。","进度")
            outcome="不顺利" if bad else "顺利" if re.search("成功|通过|还不错|顺利|搞定",t) else "已结束"
            s.store(k,"情景",topic,t,"用户报告",status="完成",outcome=outcome)
            s.set(k,"stress",now if bad else 0)
            return respond("这次不太顺利，辛苦了。想说的话我在听。" if bad else topic+"结束了，辛苦啦！"+("真替你开心。" if outcome=="顺利" else ""),"结果","歪头" if bad else "欢呼")
        if re.search("记得|计划|安排|什么是|是什么|怎么样了|上次|什么时候|哪天|刚才|之前",t):
            r=s.retrieve(k,t)
            if not r and history and re.search("有什么安排|什么计划|有什么计划",t):r=next(iter(pending),None)
            if r:
                answer=r["topic"]+"是"+r["content"] if r["kind"]=="知识" else r["content"]
                if r["kind"]=="情景":answer=r["topic"]+"，"+(r["due"]+" 计划进行" if r["due"] else r["outcome"])
                return respond(("在虚拟房间里，" if r["kind"]=="虚拟经历" else "你之前说过，")+answer+"。")
            if "刚才" in t and prev:return respond("刚才你说的是“"+prev["text"]+"”。")
            if "记得" in t:return respond("我这里没有能确认的相关记忆。","澄清","思考")
        if distressed or "累" in t:
            style=settings.get("陪伴","倾听")
            answer=person.comfort
            if settings.get("陪伴")=="倾听":answer="不用急着找办法，我在听。"
            if style=="建议":answer="先缓口气吧。可以把眼前的事拆小，只做最容易的一步。"
            if settings.get("表达")=="简短":answer="辛苦了，我在。"
            return respond(answer,"倾诉","正坐",style,False)
        if prev.get("intent")=="倾诉" and t in ("我想听建议","给点建议","那我该怎么办","怎么办","怎么做"):
            return respond("先选一件最小的事，给自己十分钟。要是现在太累，就从喝杯水开始。","建议","思考")
        if prev.get("intent")=="倾诉" and t in ("好多了","我没事了","我好了"):
            s.set(k,"stress",0);self.pad(k,"陪伴")
            return respond("好些了就好。我们慢慢来。","反馈")
        learned=self.learn.infer(k,t)[0]
        if learned:return respond(learned,"Transformer","笑眼")
        return CognitionResult()
    def reminder(self,k):
        with self.s.db:
            for r in self.s.rows(k,"提醒"):
                if r["status"]!="待提醒":continue
                age=self.clock()-datetime.fromisoformat(r["due"]).timestamp()
                if age<0:continue
                self.s.db.execute("UPDATE memory SET status=? WHERE id=?",("已提醒" if age<=1800 else "过期",r["id"]))
                if age<=1800:return "你让我提醒你："+r["content"]
    def decide(self,k,idle,busy=False):
        with self.s.db:
            self.feedback(k)
            best=evaluate_actions(self.s,k,self.pad(k),idle,busy)
            if not best:return
            score,key,line,act,event=best
            if event:self.s.db.execute("UPDATE memory SET status='已回访',accessed=? WHERE id=?",(self.clock(),event["id"]))
            self.s.set(k,"history",(self.s.get(k,"history",[])+[key])[-3:])
            self.s.set(k,"last_chat",self.clock());self.s.set(k,"pending",self.clock())
            self.s.store(k,"互动","主动·"+key,key,"调度器",importance=.3)
            return key,line,act
    def activity(self,k,prev):
        act=activity(get_personality(k),self.pad(k),datetime.fromtimestamp(self.clock()).hour,prev)
        self.event(k,"活动",act)
        return act
    def quiet(self,k):return quiet(self.s,k)
    def prompt(self,k,result):
        p=get_personality(k)
        return f"角色为{p.name}。{p.expression}。遵循{'、'.join(p.values)}。当前状态{describe(self.pad(k))}。策略{result.strategy}。表达长度{prefs(self.s,k).get('表达','适中')}。不虚构现实经历。"
