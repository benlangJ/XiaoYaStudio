"""共用 V1 Transformer 编码器，三个分类头分别学习意图、情绪和动作。
用独立小语料训练，避免覆盖原有 300 多个话题的分类器。
"""
from pathlib import Path
from model import clean
from transformer import initialize,forward,backward,softmax,np,LIMIT
from functools import lru_cache
# 每个样本组给出三项监督标签。标签允许跨意图复用。
DATA="""问候|开心|挥手|你好呀/早上好/晚上好/我回来了/来打个招呼/早安/你好小芽/嗨/好久不见
安慰|心疼|歪头|我今天不开心/我有点难过/我很伤心/我想哭/我好失落/心情不好/我失败了/压力好大/有点焦虑/我很累/今天特别累
分享|欢喜|欢呼|我成功了/我完成啦/今天好开心/我赢了/终于做好了/好高兴/我通过了/考试过了/庆祝一下
陪伴|害羞|害羞|我喜欢你/你很可爱/你好漂亮/你好帅/你真棒/夸夸你/今天想你了/特别喜欢你
陪伴|开心|笑眼|陪我聊聊/陪我一会儿/我想和你说话/想听你说话/陪我坐一会儿/聊聊天/有你真好
休息|困倦|睡觉|睡觉吧/该睡了/我困了/我要睡觉/晚安/困死了/早点睡/打个盹
阅读|专注|读书|看看书吧/读书/陪我学习/我要看论文/我们去看书/一起学习/看一会儿书/去书桌
音乐|欢喜|律动|跳个舞/一起听音乐/跟着音乐摇摆/想看你跳舞/唱首歌/来跳舞/律动一下
告别|开心|挥手|再见/拜拜/我先走了/下次聊/回头见/明天见
思考|好奇|思考|这是为什么/你怎么看/想一想/帮我想想/我有个问题/想个办法/思考一下
互动|欢喜|跳跃|跳一下/跳起来/蹦一下/跳给我看/你会跳吗/蹦蹦跳跳
互动|好奇|歪头|看看我/歪个头/歪头看看/转过头来/你在看什么
互动|开心|挥手|挥挥手/招招手/挥手一下/跟我挥手/打个招呼
聊天|平静|待机|我在工作/今天天气/我在电脑前/你叫什么名字/你有什么功能/现在几点了/聊聊游戏/今天吃什么/我喜欢猫咪/随便说说"""
PATH=Path(__file__).with_name("任务模型.npz")
TASKS=("意图","情绪","动作")
def data():
    return [(clean(x),[a,b,c]) for line in DATA.splitlines() for a,b,c,examples in [line.split("|")] for x in examples.split("/")]
def structure():
    rows=data()
    labels=[sorted(set(tags[j] for _,tags in rows)) for j in range(3)]
    vocab={c:i+1 for i,c in enumerate(sorted(set("".join(t for t,_ in rows))))}
    return rows,labels,vocab
def heads(w,ids,labels):
    _,cache=forward(w,ids)
    z=cache[-1]@w["classifier"]
    scores=[softmax(s) for s in np.split(z,np.cumsum([len(a) for a in labels])[:-1],axis=1)]
    return scores,cache
def train():
    rows,labels,vocab=structure()
    ids=np.zeros((len(rows),max(len(x) for x,_ in rows)),dtype=int)
    for i,(x,_) in enumerate(rows):ids[i,:len(x)]=[vocab[c] for c in x]
    targets=np.concatenate([np.eye(len(head),dtype="float32")[[head.index(y[j]) for _,y in rows]] for j,head in enumerate(labels)],axis=1)
    w=initialize(len(vocab)+1,targets.shape[1])
    m={k:0 for k in w};v=m.copy()
    for n in range(1,96):
        scores,cache=heads(w,ids,labels)
        # 分头归一化后拼接梯度，等价于三项交叉熵之和。
        grads=backward(w,np.concatenate(scores,axis=1),targets,cache)
        for k,g in grads.items():
            m[k]=.9*m[k]+.1*g
            v[k]=.999*v[k]+.001*g*g
            w[k]-=.007*(m[k]/(1-.9**n))/(np.sqrt(v[k]/(1-.999**n))+1e-8)
    np.savez_compressed(PATH,**w)
    load.cache_clear()
@lru_cache(maxsize=1)
def load():
    with np.load(PATH,allow_pickle=False) as f:return dict(f),structure()
def predict(text):
    if not PATH.is_file():return None
    w,(_,labels,vocab)=load()
    x=clean(text)
    ids=[vocab[c] for c in x if c in vocab]
    if not ids or len(x)>LIMIT or len(ids)<.75*len(x):return None
    scores,_=heads(w,np.array([ids]),labels)
    return {k:(names[int(s.argmax())],float(s.max())) for k,names,s in zip(TASKS,labels,scores)}
def choose(text,fallback):
    result=predict(text)
    if result and min(prob for _,prob in result.values())>.78 and result["意图"][0]!="聊天" and fallback==("好奇","歪头"):
        return (result["情绪"][0],result["动作"][0]),result
    return fallback,result
if __name__=="__main__":
    train()
    print(len(data()),[predict(s) for s in ("我很伤心","陪我坐一会儿","跳起来","早上好")])

