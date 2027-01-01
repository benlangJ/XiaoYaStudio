"""动作调度。心情会回落，角色状态由认知调度器更新。"""
import math,random,time,re
from PyQt5.QtCore import QTimer
from sprite import Sprite
import pastime

ACTIONS=("挥手","眨单眼","笑眼","歪头","读书","欢呼","害羞","鼓腮","撒娇","律动","睡觉","跳跃","翻阅","思考","摇尾")+pastime.EXTRA
SCENES={"paper":"读书","sheet":"读书","code":"思考","music":"律动",
        "game":"欢呼","video":"读书","error":"歪头"}
MOODS={"跳跃":"欢喜","翻阅":"专注","摇尾":"俏皮","读书":"专注","思考":"专注","歪头":"好奇","害羞":"害羞","撒娇":"撒娇",
       "笑眼":"欢喜","欢呼":"欢喜","鼓腮":"委屈","律动":"欢喜","睡觉":"困倦",
       "挥手":"开心","眨单眼":"俏皮"}

def reaction(text,score,gain):
    if re.search("难过|不开心|心情不好|失落|伤心|想哭|好累|压力|焦虑|失败",text):
        return "心疼","歪头"
    if re.search("笨蛋|讨厌你|坏猫|生气|不理你|鼓腮",text):
        return "委屈","鼓腮"
    if re.search("可爱|真棒|喜欢你|抱抱|摸摸|夸你|漂亮",text):
        return ("害羞","害羞") if score<30 else ("撒娇","笑眼" if score<75 else "撒娇")
    if re.search("成功|太好|赢了|好开心|庆祝|欢呼",text):
        return "欢喜","欢呼"
    if re.search("跳舞|跳个舞|音乐|唱歌",text):
        return "欢喜","律动"
    if re.search("看书|读书|学习|论文",text):
        return "专注","读书"
    if re.search("晚安|睡觉|困了",text):
        return "困倦","睡觉"
    if gain:
        return "欢喜",("笑眼" if score<30 else "眨单眼" if score<75 else "欢呼")
    if re.search("你好|早安|早上好|再见|拜拜",text):
        return "开心","挥手" if score<30 else "眨单眼"
    return "好奇","歪头"


class Motion:
    def __init__(self,pet,shared=None):
        self.p=pet
        import cast
        self.cast=shared.cast if shared else cast.Cast()
        self.sprite=shared.sprite if shared else Sprite()
        from forest import Forest
        self.forest=shared.forest if shared else Forest()
        self.birth=time.monotonic()
        self.blink=self.birth+2
        self.recover=self.birth+45
        self.phase=0
        self.direction=1
        self.walk_until=0
        self.until=self.fade=0
        self.since=self.birth
        self.pose=self.state="待机"
        self.emotion="平静"
        self.next_idle=self.birth+12
        self.pending=None
        self.timer=QTimer(pet)
        self.timer.timeout.connect(self.animate)
        self.timer.start(40)

    def preview(self,action):
        self.p.ledge.stop()
        self.p.is_sleeping=False
        self.p.last_user_activity=time.time()
        self.p.companion.target=None
        self.play(action,9 if action in ("正坐","侧坐") else 4)

    def play(self,action,duration=2.6,mood=None):
        self.pose=action
        self.since=time.monotonic()
        self.until=self.since+duration
        self.fade=self.until+10
        self.emotion=mood or MOODS.get(action,"平静")
        self.p.mood_state=self.emotion
        self.next_idle=self.until+random.uniform(9,17)

    def step(self,dx,dy):
        if dx:
            self.direction=1 if dx>0 else -1
        self.phase+=math.hypot(dx,dy)/20
        self.walk_until=time.monotonic()+.115

    def touch(self):
        level=self.p.mind.tone(self.p.touch.skin)
        self.play("挥手" if level<30 else "眨单眼" if level<75 else "撒娇")

    def animate(self):
        p=self.p
        if not p.isVisible() or not p.config.get("animated",True):
            return
        images=p.config["images"]
        if p.touch.skin=="classic" and (images["normal1"]!="xiaoya.png" or (p.is_sleeping and images["normal5"]!="sleep.png")):
            return
        if p.touch.skin=="classic" and any(images[k]!="xiaoya.png" for k in ("normal2","normal3","normal4")) and (
                p.is_speaking or p.underMouse() or p.is_dragging):
            return
        now=time.monotonic()
        t=now-self.birth
        if now>self.recover:
            p.mind.sync(p)
            self.recover=now+10
        if now>self.blink+.20:
            self.blink=now+random.uniform(2.4,5.4)
        blink=max(0,1-abs(now-self.blink-.10)*10)
        mouth=0
        if p.is_dragging or p.touch.falling:
            action="拖拽" if p.is_dragging else "腾空"
        elif p.ledge.state:
            action=p.ledge.state
        elif now<self.until and self.pose=="落地":
            action="落地"
        elif getattr(p,"paired",False) and now<self.until and now>=self.walk_until:
            action=self.pose
        elif p.is_sleeping:
            action="睡觉"
        elif now<self.until and self.pose in pastime.SPECIAL and now>=self.walk_until:
            action=self.pose
        elif p.is_speaking and p.bubble.is_typing:
            action="说话"
            char=p.bubble.current_sentence[max(0,p.bubble.char_index-1):p.bubble.char_index]
            if char and char not in " ，。！？、：；,.!?…":
                mouth=(.25,.72,1,.65,.15,.05,.65,.94)[p.bubble.char_index%8]
        elif now<self.walk_until:
            action="走路"
        elif p.busy:
            action="思考"
        elif now<self.until:
            action=self.pose
        else:
            action="待机"
            if p.config["autonomy"] and now>=self.next_idle and not p.is_speaking:
                import custom_actions
                if not custom_actions.idle(self):
                    act=p.mind.activity(p.touch.skin,self.pose)
                    self.play(act,8 if act in ("读书","正坐","侧坐","泡泡浴") else 4)
        if action!=self.state or getattr(self,"last_mood",None)!=(self.emotion,p.mood_value):
            self.last_mood=(self.emotion,p.mood_value)
            self.state=action
            p.refresh_score()
        interval=65 if action in ("读书","睡觉") else 33
        if self.timer.interval()!=interval:
            self.timer.setInterval(interval)
        if action.startswith("自定·") and hasattr(self,"custom"):
            from custom_actions import frames
            seq=frames(self.custom["file"])
            if seq:
                p.image_label.setPixmap(seq[int((now-self.since)*self.custom["fps"])%8])
                p.touch.dynamic=None
                return
        import frames40
        skin=p.touch.skin
        if getattr(self,"body_skin",None)!=skin or not hasattr(self,"player"):
            self.player=frames40.Player()
        visual="走路" if p.ledge.approaching and action not in ("拖拽","腾空","落地") else action
        scale=p.ledge.scale if visual in ("窗沿","攀爬") else 1
        custom=p.config.get("part_textures",{}).get(skin,{})
        if visual=="窗沿":visual="正坐" if getattr(p.ledge,"front",False) else "侧坐"
        if getattr(self,"current_visual",None)!=visual:
            self.current_visual=visual;self.visual_since=now
        if visual in pastime.SPECIAL:
            frame,self.body_map=pastime.render(skin,visual,now-self.visual_since,custom,
                self.direction if visual in ("侧坐","浇水","送心意","收心意","问好","回应") else 1,scale)
        else:
            frame,self.body_map=self.player.frame(skin,visual,now,self.phase,self.direction,p.x(),custom,scale,blink,mouth)
        self.body_skin=skin
        p.image_label.setPixmap(frame)
        p.touch.dynamic=self.body_map
