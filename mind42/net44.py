"""V1 的角色问答分类器。0 类为其他问题，只有审核语料能成为回答。"""
import base64,io,json,sys,time
from pathlib import Path
from transformer import initialize,train,forward,np,LIMIT
from model import clean

EPOCHS=60
def encode(weights,info):
    buf=io.BytesIO()
    np.savez_compressed(buf,meta=json.dumps(info,ensure_ascii=False),**weights)
    return buf.getvalue()

def unpack(blob):
    if not blob:return None
    with np.load(io.BytesIO(blob),allow_pickle=False) as data:
        return ({k:data[k] for k in data.files if k!="meta"},json.loads(str(data["meta"])))

def classify(network,question,approved):
    if not network:return "",0.
    weights,meta=network
    q=clean(question)
    if not q or len(q)>LIMIT:return "",0.
    ids=[meta["vocab"][c] for c in q if c in meta["vocab"]]
    if len(ids)<len(q)*.6:return "",0.
    prob,_=forward(weights,np.array([ids]))
    idx=int(prob[0].argmax());score=float(prob[0,idx])
    if not idx or score<.68:return "",score
    # 模型不保存回答文本，使用当前库中仍然有效的绑定。
    choices=meta["groups"][idx-1]
    pairs={q[j:j+2] for j in range(len(q)-1)}
    for key,stamp in choices:
        live=approved.get(key)
        if not live or live[1]!=stamp:continue
        original=clean(key)
        common=sum(pair in original for pair in pairs)
        if q==original or common>=max(1,round((min(len(q),len(original))-1)*.42)):
            return live[0],score
    return "",score

def check_issues(approved,checks):
    answers={clean(q):a for q,(a,_) in approved.items() if 0<len(clean(q))<=LIMIT}
    seen=set();issues={}
    for i,(q,a) in enumerate(checks,1):
        x=clean(q)
        if not x or not a.strip():reason="缺少有效问题或回答"
        elif len(x)>LIMIT:reason=f"超过 {LIMIT} 字"
        elif x in answers:reason="和审核原题重复"+("，且预期回答不同" if answers[x]!=a else "")
        elif x in seen:reason="和之前的测试题重复"
        else:seen.add(x);continue
        issues[i]=f"第 {i} 题{reason}"
    return issues

def examples(approved,checks):
    issues=check_issues(approved,checks)
    if issues:raise ValueError("；".join(issues.values())+"。请修改「设置测试题」。")
    groups={};skipped=[];seen={}
    for key,(answer,stamp) in sorted(approved.items()):
        q=clean(key)
        if not q or len(q)>LIMIT:skipped.append(key);continue
        if q in seen and seen[q]!=answer:raise ValueError("清洗后有冲突的问法，请修改："+q)
        seen[q]=answer
        groups.setdefault(answer,[]).append((key,stamp))
    if not groups:raise ValueError("没有可训练的问题。请审核至少一条含 1～32 个汉字、字母或数字的问题。")
    tests=[];reserved=set()
    for q,a in checks:
        text=clean(q)
        if not text or len(text)>LIMIT or text in seen or text in reserved or not a.strip():
            raise ValueError("测试问题需要独立、不重复且不超过 32 字："+q)
        reserved.add(text);tests.append((q,a,"自填"))
    # 这里自动产生的改写仅用于冒烟检查，不作为人工独立测试。
    for q,a in seen.items():
        for alt in (q+"呀","请问"+q,q+"呢"):
            if len(alt)<=LIMIT and alt not in seen and alt not in reserved:
                reserved.add(alt);tests.append((alt,a,"自动改写"));break
    pairs=[];labels=list(groups)
    for label,keys in enumerate(groups.values(),1):
        for key,_ in keys:
            q=clean(key)
            pairs.append((q,label))
            for alt in (q+"吗","我想问"+q,"请问"+q+"呢"):
                if len(alt)<=LIMIT and alt not in seen and alt not in reserved:pairs.append((alt,label))
    if len(pairs)<16:pairs*=max(1,16//len(pairs))
    # 旧语料用于学习何时把问题交还给原本的聊天引擎，避免只有一个类别时永远回答同一句。
    deny=reserved|{q for q,i in pairs}
    others=[]
    for line in (Path(__file__).resolve().parent.parent/"语料.txt").read_text("utf-8-sig").splitlines():
        if line.startswith("#") or line.count("|")!=2:continue
        for phrase in line.split("|")[1].split("/"):
            x=clean(phrase)
            if x and len(x)<=LIMIT and x not in deny and x not in others:others.append(x)
    if not others:raise ValueError("基础语料没有可用的对照例句")
    control=others[::max(1,len(others)//12)][:12]
    tests.extend((q,"","其他话题") for q in control)
    negative=[q for q in others if q not in control]
    pairs.extend((q,0) for q in negative[::max(1,len(negative)//48)][:48])
    return pairs,list(groups.values()),tests,skipped

def fit(approved,checks,old,send,epochs=EPOCHS):
    start=time.monotonic()
    pairs,groups,tests,skipped=examples(approved,checks)
    vocab={c:i+1 for i,c in enumerate(sorted(set("".join(q for q,_ in pairs))))}
    ids=np.zeros((len(pairs),max(len(q) for q,_ in pairs)),dtype=int)
    for i,(q,_) in enumerate(pairs):ids[i,:len(q)]=[vocab[c] for c in q]
    y=np.array([i for _,i in pairs])
    w=initialize(len(vocab)+1,len(groups)+1)
    curve=[]
    def log(step,loss,accuracy):
        if not np.isfinite(loss):raise ValueError("损失异常，已停止训练")
        curve.append([step,round(loss,6),round(accuracy,5)])
        send({"progress":curve[-1],"epochs":epochs})
    # 分批限制注意力矩阵峰值内存。小语料沿用 V1 的全批次 Adam。
    if len(y)<=256:
        train(w,ids,y,epochs=epochs,report=log)
    else:
        rng=np.random.default_rng(44);optimizer={}
        for step in range(1,epochs+1):
            shuffled=rng.permutation(len(y));metrics=[]
            for chunk in np.array_split(shuffled,(len(y)+127)//128):
                train(w,ids[chunk],y[chunk],epochs=1,optimizer=optimizer,report=lambda n,l,a:metrics.append((l,a)))
            log(step,*np.mean(metrics,axis=0))
    meta=dict(vocab=vocab,groups=groups)
    network=(w,meta)
    rows=[]
    for q,a,kind in tests:
        before,_=classify(old,q,approved)
        after,score=classify(network,q,approved)
        rows.append([kind,q,a,before,after,round(score,4)])
    hit=sum(classify(network,q,approved)[0]==a for q,(a,ts) in approved.items() if q not in skipped)
    passed=hit==len(approved)-len(skipped) and all(a==after for kind,q,a,before,after,score in rows if kind!="自动改写" or before==a)
    variants=[r for r in rows if r[0]=="自动改写"]
    if variants and sum(r[2]==r[4] for r in variants)<len(variants)*.6:passed=False
    report=dict(curve=curve,rows=rows,skipped=skipped,hit=hit,total=len(approved)-len(skipped),passed=passed,
                elapsed=round(time.monotonic()-start,2),count=len(pairs),params=sum(int(a.size) for a in w.values()))
    return report,encode(w,meta)

def main():
    def send(d):print(json.dumps(d,allow_nan=False),flush=True)
    req=json.loads(sys.stdin.buffer.readline())
    old=unpack(base64.b64decode(req["old"]))
    try:
        report,blob=fit(req["approved"],req["checks"],old,send)
        send({"report":report,"weights":base64.b64encode(blob).decode("ascii") if report["passed"] else ""})
    except Exception as e:send({"error":str(e)[:300]})
if __name__=="__main__":main()
