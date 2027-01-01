"""单层、单头 Transformer 编码器。只用 NumPy，@ 表示矩阵乘法。"""
import os
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
import numpy as np

D = 32        # 每个字有 32 个可学习的数
LIMIT = 32    # 最长输入


def softmax(x):
    exp = np.exp(x - x.max(axis=-1, keepdims=True))
    return exp / exp.sum(axis=-1, keepdims=True)


def normalize(x):
    # 对每个字的 32 个数做 LayerNorm，省去额外的可学习缩放和平移。
    centered = x - x.mean(axis=-1, keepdims=True)
    scale = np.sqrt((centered**2).mean(axis=-1, keepdims=True) + 1e-5)
    return centered / scale, scale


def initialize(vocab_size, topics):
    rng = np.random.default_rng(42)

    def matrix(rows, cols, std=None):
        return rng.normal(0, std or rows**-0.5, (rows, cols)).astype("float32")

    return dict(E=matrix(vocab_size, D, 0.3), P=matrix(LIMIT, D, 0.04),
                Wq=matrix(D, D), Wk=matrix(D, D), Wv=matrix(D, D),
                Wo=matrix(D, D), W1=matrix(D, 2*D), W2=matrix(2*D, D),
                classifier=matrix(D, topics))


def forward(w, ids):
    # ids 是一批句子的编号表，0 代表补齐用的空位。
    valid = (ids != 0)
    length = ids.shape[1]
    x = w["E"][ids] + w["P"][:length]   # 字向量 + 位置向量

    # 每个字提出查询 q，用 k 匹配其他字，按注意力比例汇总 v。
    q = x @ w["Wq"]
    k = x @ w["Wk"]
    v = x @ w["Wv"]
    scores = (q @ k.transpose(0, 2, 1)) / D**0.5
    scores = np.where(valid[:, None, :], scores, -1e9)
    attention = softmax(scores)
    context = attention @ v

    # 两次残差连接和归一化，中间是两层前馈网络。
    h, scale1 = normalize(x + context @ w["Wo"])
    hidden = np.maximum(0, h @ w["W1"])
    out, scale2 = normalize(h + hidden @ w["W2"])

    # 只平均真实的字，得到整句话的向量，再计算各话题的占比。
    pool = valid[:, :, None] / valid.sum(axis=1)[:, None, None].clip(min=1)
    pool = pool.astype(x.dtype)
    sentence = (out * pool).sum(axis=1)
    probs = softmax(sentence @ w["classifier"])
    cache = (ids, x, q, k, v, attention, context, h, scale1,
             hidden, out, scale2, pool, sentence)
    return probs, cache


def norm_grad(dy, y, scale):
    """反向传播经过 LayerNorm。d 开头的变量表示损失对该变量的导数。"""
    return (dy - dy.mean(-1, keepdims=True)
            - y * (dy*y).mean(-1, keepdims=True)) / scale


def backward(w, probs, targets, cache):
    # 按 forward 的相反顺序计算梯度。把所有句子的字合并来累加权重梯度。
    ids, x, q, k, v, a, context, h, s1, hidden, out, s2, pool, sentence = cache
    g = {}

    def linear_grad(inputs, delta):
        left = inputs.reshape(-1, inputs.shape[-1])
        right = delta.reshape(-1, delta.shape[-1])
        return left.T @ right

    logits_grad = (probs - targets) / len(ids)
    g["classifier"] = sentence.T @ logits_grad
    ds = logits_grad @ w["classifier"].T
    dz = norm_grad(ds[:, None, :] * pool, out, s2)
    g["W2"] = linear_grad(hidden, dz)
    dhidden = (dz @ w["W2"].T) * (hidden > 0)
    g["W1"] = linear_grad(h, dhidden)
    dh = dz + dhidden @ w["W1"].T

    dr = norm_grad(dh, h, s1)
    g["Wo"] = linear_grad(context, dr)
    dc = dr @ w["Wo"].T
    dv = a.transpose(0, 2, 1) @ dc
    da = dc @ v.transpose(0, 2, 1)
    # softmax 的反向传播
    dscore = a * (da - (da*a).sum(-1, keepdims=True)) / D**0.5
    dq = dscore @ k
    dk = dscore.transpose(0, 2, 1) @ q
    dx = dr.copy()
    for key, delta in [("Wq", dq), ("Wk", dk), ("Wv", dv)]:
        g[key] = linear_grad(x, delta)
        dx += delta @ w[key].T

    g["P"] = np.zeros_like(w["P"])
    g["P"][:ids.shape[1]] = dx.sum(axis=0)
    g["E"] = np.zeros_like(w["E"])
    np.add.at(g["E"], ids, dx)  # 同一个字可能出现很多次，梯度相加。
    return g


def train(w, ids, labels, epochs=80, verbose=False, report=None, optimizer=None):
    """全批次 Adam 优化。每一轮都使用全部训练句子。"""
    targets = np.eye(w["classifier"].shape[1], dtype="float32")[labels]
    state = {} if optimizer is None else optimizer
    m = state.setdefault("m",{key: 0 for key in w})
    v = state.setdefault("v",{key: 0 for key in w})
    for step in range(1, epochs + 1):
        p, cache = forward(w, ids)
        if verbose and (step == 1 or step % 10 == 0):
            loss = -np.log(p[np.arange(len(ids)), labels].clip(min=1e-12)).mean()
            accuracy = (p.argmax(1) == labels).mean()
            print(f"第 {step:2} 轮更新前   损失 {loss:.4f}   训练集准确率 {accuracy:.1%}")
        state["updates"] = updates = state.get("updates",0)+1
        gradients = backward(w, p, targets, cache)
        for key, grad in gradients.items():
            m[key] = 0.9*m[key] + 0.1*grad
            v[key] = 0.999*v[key] + 0.001*grad**2
            direction = m[key] / (1 - 0.9**updates)
            size = np.sqrt(v[key] / (1 - 0.999**updates))
            w[key] -= 0.009 * direction / (size + 1e-8)

        if report is not None:
            loss=float(-np.log(p[np.arange(len(ids)), labels].clip(min=1e-12)).mean())
            report(step,loss,float((p.argmax(1)==labels).mean()))
