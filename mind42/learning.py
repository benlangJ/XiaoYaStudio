"""审核语料实时查询与 Transformer 推理。保留旧版近邻评估接口。"""
import json,re,math
from collections import Counter

def norm(t):return re.sub(r"[\s。！？!?，,]+","",t.lower())
def features(text):
    s=norm(text)
    return Counter(s[i:i+n] for n in (1,2,3) for i in range(len(s)-n+1))
def similarity(a,b):
    return sum(v*b.get(k,0) for k,v in a.items())/max(1,math.sqrt(sum(v*v for v in a.values())*sum(v*v for v in b.values())))
def predict(model,q):
    words=features(q)
    ranked=sorted(((similarity(words,w),answer) for w,answer in model),reverse=True)
    if not ranked or ranked[0][0]<.81:return None
    if len(ranked)>1 and ranked[0][0]-ranked[1][0]<.08 and ranked[0][1]!=ranked[1][1]:return None
    return ranked[0][1]
class Pipeline:
    def __init__(self,s):self.s=s
    def collect(self,k,q,a,source):
        if not norm(q) or len(q)>160 or len(a)>240:return
        if not a.strip() and self.s.db.execute("SELECT 1 FROM samples WHERE skin=? AND question=?",(k,norm(q))).fetchone():return
        self.s.db.execute("""INSERT INTO samples(skin,question,answer,source,ts,status) VALUES(?,?,?,?,?,'待审核')
            ON CONFLICT(skin,question) DO UPDATE SET answer=excluded.answer,source=excluded.source,ts=excluded.ts,status='待审核'""",
            (k,norm(q),a,source,self.s.clock()))
    def samples(self,k):
        return [dict(r) for r in self.s.db.execute("SELECT * FROM samples WHERE skin=? ORDER BY ts DESC",(k,))]
    def review(self,k,i,answer):
        row=self.s.db.execute("SELECT question FROM samples WHERE skin=? AND id=?",(k,i)).fetchone()
        if not row:raise ValueError("样本已移除")
        self.approve(k,row[0],answer)
    def approve(self,k,q,a):
        q=norm(q);a=a.strip()
        if not q or not a or len(q)>160 or len(a)>240:raise ValueError("请填写问题和正确回答，问题最多160字，回答最多240字")
        from .orchestrator import sensitive
        if sensitive(q):raise ValueError("请勿添加敏感信息")
        with self.s.db:
            self.s.db.execute("""INSERT INTO samples(skin,question,answer,source,ts,status) VALUES(?,?,?,'手动添加',?,'已审核')
                ON CONFLICT(skin,question) DO UPDATE SET answer=excluded.answer,status='已审核',ts=excluded.ts""",(k,q,a,self.s.clock()))
            self.s.db.execute("""INSERT INTO approved VALUES(?,?,?,?)
                ON CONFLICT(skin,question) DO UPDATE SET answer=excluded.answer,ts=excluded.ts WHERE approved.answer!=excluded.answer""",(k,q,a,self.s.clock()))
    def drop(self,k,q):
        with self.s.db:
            for table in ("approved","samples"):
                self.s.db.execute("DELETE FROM "+table+" WHERE skin=? AND question=?",(k,norm(q)))
    def approved(self,k):
        return {q:[a,t] for q,a,t in self.s.db.execute("SELECT question,answer,ts FROM approved WHERE skin=? ORDER BY question",(k,))}
    def exact(self,k,q):
        row=self.s.db.execute("SELECT answer FROM approved WHERE skin=? AND question=?",(k,norm(q))).fetchone()
        return row[0] if row else ""
    def blob(self,k):
        row=self.s.db.execute("SELECT weights FROM networks WHERE skin=? AND id=?",(k,self.s.get(k,"network",0))).fetchone()
        return row[0] if row else b""
    def infer(self,k,q):
        v=self.s.get(k,"network",0)
        if not v:return "",0.
        from .net44 import unpack,classify
        if getattr(self,"cache",None)!=(k,v):
            self.weights=unpack(self.blob(k));self.cache=(k,v)
        return classify(self.weights,q,self.approved(k))
    def current(self,k):
        row=self.s.db.execute("SELECT model FROM versions WHERE skin=? AND id=?",(k,self.s.get(k,"version",0))).fetchone()
        return json.loads(row[0]) if row else []
    def evaluate(self,k,tests):
        rows=[r for r in self.samples(k) if r["status"]=="已审核"]
        if not rows:raise ValueError("还没有审核通过的样本。")
        if not tests or any(not norm(q) or norm(q) in {r["question"] for r in rows} for q,a in tests):
            raise ValueError("请用未参加训练的另一种问法测试。")
        model=[(features(r["question"]),r["answer"]) for r in rows]
        old=self.current(k)
        def grade(m):return sum(predict(m,q)==a for q,a in tests)
        metrics=dict(old=grade(old),new=grade(model),total=len(tests))
        if metrics["new"]!=len(tests):raise ValueError("独立测试未全部通过，保留旧模型。"+str(metrics))
        with self.s.db:
            ident=self.s.db.execute("INSERT INTO versions(skin,ts,model,metric) VALUES(?,?,?,?)",(k,self.s.clock(),json.dumps(model),json.dumps(metrics))).lastrowid
            self.s.set(k,"version",ident)
        return metrics
    def rollback(self,k):
        with self.s.db:
            previous=self.s.db.execute("SELECT max(id) FROM versions WHERE skin=? AND id<?",(k,self.s.get(k,"version",0))).fetchone()[0]
            self.s.set(k,"version",previous or 0)
