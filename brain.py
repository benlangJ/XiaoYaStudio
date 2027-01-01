"""词典优先，V1 做补充。不参与记忆与情感判断。"""
import json, os, time, re, random
from pathlib import Path
from model import clean, mood
from chat import Chat

class Brain:
    def __init__(self, directory=Path(__file__).parent):
        self.directory=directory
        # 旧 friendship.json 仅留作归档。V1 只负责语料检索。
        self.likes=json.loads((directory/"兴趣.json").read_text("utf-8-sig"))
        self.chat=None
        self.words={}
        self.answers={}
        self.count={}
        self.last=None
        self.name=""
        self.reload("forest")

    def reload(self,skin):
        from corpus import library
        rows,self.edits,_=library(self.directory,skin)
        self.name=""
        self.character=skin
        self.last=None
        self.count={}
        self.words={}
        self.answers={}
        for topic,(questions,answers) in rows.items():
            self.answers[topic]=answers
            for key in questions+[topic]:
                self.words.setdefault(clean(key),topic)
        for topic,record in self.likes.items():
            if topic in self.edits:continue
            for key in [topic]+record["词汇"]:
                self.words[clean(key)]=topic
        for topic,record in self.edits.items():
            if record:
                for key in record[0]+[topic]:self.words[clean(key)]=topic
        self.keys=sorted((w for w in self.words if len(w)>=2),key=len,reverse=True)

    def train(self):
        self.chat=Chat()

    def topic(self,text):
        value=clean(text)
        if value in self.words:
            return self.words[value]
        tag=mood(value)
        if tag in self.answers:
            return tag
        for w in self.keys:
            if w.isascii():
                if not re.search(r"(?<![a-z0-9])"+re.escape(w)+r"(?![a-z0-9])",text.lower()):
                    continue
            elif w not in value:
                continue
            return self.words[w]
        if self.chat and len(value)>2:
            guess=self.chat.model.analyze(text)[0]
            return guess if guess in self.answers and guess not in self.edits else None
        return None

    def respond(self,text,now=None):
        text=text.strip().rstrip("。！？!?")
        now=time.time() if now is None else now

        match_topic=self.words.get(clean(text))
        if match_topic in self.edits and self.edits[match_topic]:
            self.last=match_topic
            n=self.count.get(match_topic,0)
            self.count[match_topic]=n+1
            lines=self.answers[match_topic]
            return lines[n%len(lines)],0
        if text in ("好感度","关系","亲密度"):
            return "我会记住你说过的事，不再累加好感分数。",0
        if text in ("兴趣","爱好","你喜欢什么","你有什么爱好"):
            return "我喜欢"+"、".join(self.likes)+"。挑一个，咱们接着聊吧！",0
        if text=="话题":
            return "试试输入“猫咪”“像素游戏”“讲个笑话”或“兴趣”。",0
        if text in ("我叫什么名字","我叫什么","我是谁","你记得我吗"):
            return ("你叫"+self.name+"呀！" if self.name else "还不知道呢，你可以说“我叫小林”。"),0
        match=re.fullmatch(r"(?:我叫|叫我|我的名字是)\s*([\w·]{1,12})",text)
        if match:
            self.name=match[1]
            return f"记住啦，{self.name}！",0
        if self.chat and re.search("几点|现在时间|几月几号|星期几|今天几号",text):
            return self.chat.reply(text)[0],0
        again=text in ("再来一个","换一个","还有吗","再讲一个")
        topic=self.last if again else self.topic(text)
        if not topic:
            return "这个说法我还不熟。换个关键词试试，或者输入“兴趣”吧。",0
        self.last=topic
        delta=0
        answers=self.answers.get(topic,[])
        if topic in self.likes:
            record=self.likes[topic]
            if topic not in self.edits:answers=record["回答"]+answers
        n=self.count.get(topic,0)
        self.count[topic]=n+1
        return answers[n%len(answers)],delta

