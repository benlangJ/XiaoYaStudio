"""针对每个角色保存覆盖条目，原始训练文件不改动。"""
from pathlib import Path
import json
from PyQt5.QtWidgets import (QDialog,QListWidget,QLineEdit,QPlainTextEdit,QHBoxLayout,QVBoxLayout,QPushButton,QLabel,QMessageBox)
from model import clean
from interaction import atomic
from cast import NAMES

MORE="""窗口散步|坐窗边/窗边风景/去窗边|把窗口往下挪一点，给我留块坐的地方吧。/窗沿刚好能坐下，我们在这里歇一会儿。
攀岩|爬窗户/会爬墙吗/攀岩吗|先找个稳稳的落脚点，再伸手向上够。/你可以在行为菜单里让我试试攀爬。
落地感受|摔疼了吗/落地还好吗|没事，刚才屈膝缓冲了一下。/站稳了，差一点就滚走啦。
看星星|看星空/今晚有星星吗/一起看星星|如果今晚有流星，你想许什么愿？/我想把今天最亮的一颗星画下来。
小小成就|今天做到了/有进展了/又完成了一点|先别急着开下一项。今天哪一步最让你满意？/这一步值得记下来，明天回头看就知道自己走了多远。
放空一下|不想动脑/想放空/陪我发呆|那我们就坐一会儿，什么都不用想。/我去窗边坐好，想说话再叫我。
雨天散步|雨声好听/外面下雨了/雨天散步|我喜欢听雨点落在不同叶子上的声音。/雨停后的小路闻起来像刚翻过的书页。
翻书时间|读给我听/你在读什么/讲个小片段|一粒种子搭上了风的便车，落在一封没有地址的信上。/森林里有间只在下雨时开门的图书馆。
等我回来|我出去一下/等我一会/等我回来|好，忙你的。我替你守着这里。/慢慢来，回来时给我讲讲路上看到了什么。
傍晚|日落了/夕阳好美/晚霞|把今天最好的那一刻，放进橘子色的晚霞里吧。/天色慢慢暗下去，今天也到了收尾的时候。
专注陪伴|别打扰我/安静陪我/我需要专注|我陪你安静一会儿。需要长时间安静可以关掉自主互动。/先做手边这一件就好。
选择困难|帮我选一个/选择困难/纠结怎么办|把两个选项都说出来，听听自己更希望我选哪一个。/先试那个花十分钟就能验证的吧。
灵感记录|有个点子/突然有灵感/想记下来|趁还记得，先写最重要的一句。/这个想法最有趣的地方是什么？
晚归|刚到家/终于回来了/忙完了|欢迎回来，先找个舒服的位置坐好吧。/今天路上有没有什么好玩的事？
小礼物|送你一朵花/给你礼物/送你的|让我找个地方好好收起来。/谢谢你，我会记得收到它时的心情。
整理桌面|桌面太乱了/整理文件/好多窗口|可以先收起今天用不到的窗口，给眼睛腾点空间。/我觉得桌面右边正好能留块空地。
想念朋友|想朋友了/很久没联系/想见老朋友|也许发一句刚刚想到你了，就能重新聊起来。/你最怀念你们一起做的哪件事？
清晨计划|今天做什么/早上计划/新的一天|先挑一件今天结束时希望完成的事吧。/给自己留一点没安排的时间，遇到好玩的就停一停。
周末时光|周末计划/周末想干嘛/周末快乐|找棵树坐下读书，读不进去就看云。/今天想出门走走，还是在家舒舒服服地待着？
伸懒腰|活动一下/伸个懒腰/一起运动|好，肩膀放松，跟我一起伸个懒腰。/要不要站起来走两步，再回来继续？
故事接龙|接着编/故事接龙/我们编故事|夜里，桌上的铅笔忽然开始画一张地图。下一笔画在哪里？/一扇绿色的小门出现在书架上，你想打开吗？
安静的夜|夜深了/睡不着呀/深夜陪伴|我们把声音放轻一点吧。今天有什么事还挂在心上？/不用急着把今天想明白，留一点给明天也好。
窗边植物|种点什么/想养植物/窗台花盆|我会先挑一盆薄荷，叶子香香的。/给新植物起个名字怎么样？
小小冒险|想去冒险/去探险/冒险故事|地图上有两条路，一条通向溪边，一条通向山顶。你选哪条？/收好地图和水，我们从桌面左上角出发。
夸夸今天|夸夸我吧/我想被鼓励/鼓励一下我|你愿意再试一次，这件事就已经很难得。/今天哪怕只做完一小步，也给自己一点肯定吧。"""

def parse(text):
    result={}
    for line in text.splitlines():
        if not line.strip() or line.startswith("#"):continue
        k,q,a=line.split("|")
        result[k]=[q.split("/"),a.split("/")]
    return result

def library(directory,skin):
    rows=parse((directory/"语料.txt").read_text("utf-8-sig"))
    for k,v in parse(MORE).items():rows.setdefault(k,v)
    rows["身份"]=[rows.get("身份",[[],[]])[0]+["你叫什么"],[{"classic":"我是小芽，最喜欢在桌面上探险。","forest":"我是森林学者，正在整理沿途收集的植物笔记。","yu":"我是屿川，负责保管星图和旧书。要一起读一页吗？"}[skin]]]
    rows["打招呼"]=[["来打个招呼","你在做什么呀"],[{"classic":"在练习沿着窗口爬上去！","forest":"刚在图鉴里找到一种新的蕨类。","yu":"我在给星图编号，正好缺个一起看星星的人。"}[skin]]]
    path=directory/("语料编辑_"+skin+".json")
    changes=json.loads(path.read_text("utf-8-sig")) if path.exists() else {}
    for k,v in changes.items():
        if v is None:rows.pop(k,None)
        else:rows[k]=v
    return rows,changes,path

class Editor(QDialog):
    def __init__(self,p):
        super().__init__(p)
        self.brain=p.brain
        self.skin=self.brain.character
        self.setWindowTitle(NAMES[self.skin]+"  ·  自定义回复与聊天语料")
        self.resize(740,510)
        self.learn=getattr(getattr(p,"mind",None),"learn",None)
        self.load_rows()
        self.setStyleSheet("QDialog{background:#eff6f1} QWidget{font:10pt 'Microsoft YaHei';color:#153b36} QPushButton{background:#d2e9de;border-radius:6px;padding:8px} QPushButton:hover{background:#abd4c3} QLineEdit,QPlainTextEdit,QListWidget{background:white;border:1px solid #b9d6cb;padding:6px}")
        box=QHBoxLayout(self)
        left=QVBoxLayout()
        right=QVBoxLayout()
        box.addLayout(left,2);box.addLayout(right,5)
        self.search=QLineEdit()
        self.search.setPlaceholderText("搜索话题、例句、回复")
        left.addWidget(self.search)
        self.items=QListWidget()
        left.addWidget(self.items)
        self.title=QLineEdit()
        self.questions=QPlainTextEdit()
        self.answers=QPlainTextEdit()
        for label,w in [("话题名称",self.title),("触发词或例句 · 一行一条",self.questions),("回复 · 每行一句，轮流使用",self.answers)]:
            right.addWidget(QLabel(label));right.addWidget(w)
        self.info=QLabel("仅当前角色生效。保存后立即更新本地聊天，原始训练文件保留。")
        self.info.setWordWrap(True)
        right.addWidget(self.info)
        bar=QHBoxLayout();right.addLayout(bar)
        for label,func in [("新增",lambda:self.select("")),("删除",self.remove),("保存并生效",self.save)]:
            b=QPushButton(label);b.clicked.connect(func);bar.addWidget(b)
        self.search.textChanged.connect(self.refresh)
        self.items.currentTextChanged.connect(self.select)
        self.refresh("")
        self.items.setCurrentRow(0)
    def load_rows(self):
        self.rows,self.edits,self.file=library(self.brain.directory,self.skin)
        self.live={"审核 · "+q:([q],[a]) for q,(a,_) in self.learn.approved(self.skin).items()} if self.learn else {}
        self.rows={**self.live,**self.rows}
    def refresh(self,q):
        self.items.clear()
        self.items.addItems([k for k,(a,b) in self.rows.items() if q.lower() in (k+" ".join(a+b)).lower()])
    def select(self,k):
        self.key=k
        self.title.setReadOnly(k in self.live);self.questions.setReadOnly(k in self.live)
        self.title.setText(k)
        q,a=self.rows.get(k,([],[]))
        self.questions.setPlainText("\n".join(q))
        self.answers.setPlainText("\n".join(a))
    def save(self):
        key=self.title.text().strip()
        q,a=([s.strip() for s in w.toPlainText().splitlines() if s.strip()] for w in (self.questions,self.answers))
        if self.key in self.live:
            try:self.learn.approve(self.skin,q[0],self.answers.toPlainText())
            except ValueError as e:self.info.setText(str(e));return
            self.reload_rows(key);return
        if key.startswith("审核 · "):self.info.setText("这个前缀保留给审核语料");return
        if not clean(key) or not q or not a or any(not clean(x) for x in q) or (key!=self.key and key in self.rows):
            self.info.setText("请填入不重复的话题、有效例句和回复。");return
        changes=dict(self.edits)
        if self.key and self.key!=key:changes[self.key]=None
        changes[key]=[q,a]
        self.commit(changes,key)
    def remove(self):
        if self.key and QMessageBox.question(self,"删除话题","仅从当前角色移除「"+self.key+"」？")==QMessageBox.Yes:
            if self.key in self.live:
                self.learn.drop(self.skin,self.live[self.key][0][0]);self.reload_rows("");return
            self.commit({**self.edits,self.key:None},"")
    def commit(self,changes,key):
        try:atomic(self.file,changes)
        except OSError as err:self.info.setText(str(err));return
        self.brain.reload(self.skin)
        self.reload_rows(key)
    def reload_rows(self,key):
        self.load_rows()
        self.search.clear()
        self.refresh("")
        self.items.setCurrentRow(list(self.rows).index(key) if key else 0)
        self.info.setText(f"已保存 · 当前共 {len(self.rows)} 个话题")

