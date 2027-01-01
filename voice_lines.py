"""按动作、好感和心情选择本地台词。语速偏移独立于用户基础设置。"""
import random

LINES = {
    "挥手": ("你好，我是小芽。", "你来得正好，看看我找到了什么。", "等到你了，今天想从哪件事聊起？"),
    "眨单眼": ("你好呀。", "咱们打个暗号吧。", "眨一下眼，你就知道我在想什么了。"),
    "笑眼": ("谢谢你。", "有你在，心情轻松多了。", "看到你，我就忍不住笑。"),
    "歪头": ("有什么事吗？", "嗯？说来听听。", "又有什么小秘密要告诉我？"),
    "读书": ("我在看森林图鉴。", "这一页很有趣，一起看吗？", "我把你喜欢的那一页留着呢。"),
    "欢呼": ("太好了！", "我们做到了！", "我要把这一刻记进我们的日记！"),
    "害羞": ("我有点不好意思。", "让我缓一缓，脸有点热。", "你总有办法让我脸红。"),
    "鼓腮": ("让我安静一下。", "我还有一点点不服气。", "好吧，再哄我一句就好。"),
    "撒娇": ("能陪我一会儿吗？", "今天借我五分钟吧。", "再坐一会儿嘛，我想听你说话。"),
    "律动": ("这个节拍很好听。", "一起跟着节奏摇一摇？", "来，还是我们的老舞步！"),
    "睡觉": ("我要休息了。", "晚安，明天见。", "今天有你陪着，能做个好梦了。"),
    "跳跃": ("让我试试。", "看我跳得高不高？", "接住我，准备好了吗？"),
    "翻阅": ("下一页写了什么呢？", "这里有一片压干的叶子。", "这张书签送给你。"),
    "思考": ("让我想想。", "我好像有点头绪了。", "我们一起想，肯定有办法。"),
    "摇尾": ("尾巴有点不听话。", "你发现我在偷乐啦？", "瞧，我的尾巴比我先认出你。"),
    "落地": ("站稳了。", "呼，安全着陆。", "刚才像在飞，下次提前告诉我呀。")
}
import talk41
LINES.update({a:tuple(v.split("|")) for a,v in talk41.ACTIONS.items()})
def reply(action, score, mood):
    tier = 0 if score < 30 else 1 if score < 75 else 2
    base=LINES.get(action,("我来试试。","准备好啦。","看我的！"))[tier]
    key=("动作",action,tier)
    if not talk41.recent[key]:
        talk41.recent[key].append(base);text=base
    else:
        extra=talk41.EXTRA.get(action,"").split("|")
        pool=[base]+[s for s in extra if s]
        if len(pool)==1:pool+=["我来啦。"+base,"嗯，"+base]
        text=talk41.pick(key,pool)
    return shade(text,score,mood,action)

def shade(text,score,mood,action):
    if not text:return "",0
    tier = 0 if score < 30 else 1 if score < 75 else 2
    if action=="睡觉":return text,-18
    if mood<40:
        return ("嗯……","让我慢慢说。","还好你在。")[tier]+text,-14+tier
    if mood>=80:
        return ("嘿，","嘿嘿，","告诉你呀，")[tier]+text,7+tier
    return text,(-3,0,3)[tier]
