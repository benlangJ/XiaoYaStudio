"""对话层。只有调用 analyze 的地方才用到神经网络。"""
import re
from datetime import datetime
from model import Model


class Chat:
    def __init__(self):
        self.model = Model()
        self.name = ""
        self.last = None
        self.count = {}

    def choose(self, topic):
        # 按顺序轮换这个话题的回复。
        replies = self.model.answers[topic]
        n = self.count.get(topic, 0)
        self.count[topic] = n + 1
        self.last = topic
        return replies[n % len(replies)]

    def reply(self, text):
        text = text.strip().rstrip("。！？!?，~～")
        rule = "本轮使用手写规则，\n没有调用神经网络。\n\n见 chat.py 的 reply 方法。"
        if text in ("我叫什么", "我叫什么名字", "你记得我吗", "我是谁", "还记得我叫什么吗"):
            answer = f"你叫{self.name}呀！" if self.name else "还不知道呢。告诉我该怎么称呼你吧，用“我叫”加上名字就行。"
            return answer, rule
        match = re.fullmatch(r"(?:我叫|我的名字是|叫我)\s*([\w·]{1,12})", text)
        if match:
            self.name = match[1]
            return f"很高兴认识你，{self.name}！今天过得怎么样？", rule
        if text in ("再来一个", "再讲一个", "换一个", "再来个", "还有吗"):
            if self.last and len(self.model.answers[self.last]) > 1:
                return self.choose(self.last), rule + "\n\n沿用上一话题 · " + self.last
            return "要不要听个笑话？我会讲几个。", rule
        if re.search("几点|现在时间|几月几号|星期几|今天几号", text):
            now = datetime.now()
            day = "一二三四五六日"[now.weekday()]
            return now.strftime(f"现在是 %Y 年 %m 月 %d 日，星期{day} %H:%M。"), rule
        if text == "话题":
            return "我学过这些话题——" + "、".join(self.model.labels), rule

        topic, detail = self.model.analyze(text)
        if topic is None:
            self.last = None
            return "这句话我还没学会。能换个说法吗？输入“话题”可以看我学过什么。", detail
        answer = self.choose(topic)
        if self.name and topic in ("问候", "鼓励", "告别"):
            answer = self.name + "，" + answer
        return answer, detail


if __name__ == "__main__":
    bot = Chat()
    print("小芽已就绪。输入“退出”结束，输入“话题”查看范围。")
    while True:
        line = input("你 > ").strip()
        if line == "退出":
            break
        if line:
            answer, detail = bot.reply(line)
            print("小芽 >", answer)
            print(detail)

