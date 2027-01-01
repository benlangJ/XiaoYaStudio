"""把语料转换为编号，训练 Transformer，解释它的判断。"""
from pathlib import Path
import re
from transformer import LIMIT, initialize, train, forward, np


def clean(text):
    return "".join(re.findall(r"[a-z0-9\u4e00-\u9fff]", text.lower()))


def mood(text):
    # 扩大到数百话题后，单头模型容易忽略否定词，先辨别明确的情绪表达。
    if re.search(r"(?:不|没|并非|谈不上)(?:太|很|怎么|那么|特别|大)?(?:开心|快乐|高兴)",text):
        return "难过"
    if re.search(r"(?:特别|很|非常|超级|真|太|好)(?:开心|快乐|高兴)(?:啊|了|呀|啦)?$",text):
        return "开心"


class Model:
    def __init__(self, path=Path(__file__).with_name("语料.txt"), verbose=False):
        self.samples = []
        self.answers = {}
        for n, line in enumerate(Path(path).read_text(encoding="utf-8-sig").splitlines(), 1):
            if not line.strip() or line.startswith("#"):
                continue
            fields = line.strip().split("|")
            if len(fields) != 3 or not all(fields):
                raise ValueError(f"语料第 {n} 行需要 话题|例句|回答")
            label, questions, answers = fields
            if label in self.answers:
                raise ValueError("重复话题 " + label)
            self.answers[label] = answers.split("/")
            for q in questions.split("/"):
                text = clean(q)
                if not 1 <= len(text) <= LIMIT:
                    raise ValueError(f"语料第 {n} 行的例句需要 1 到 {LIMIT} 个有效字符")
                self.samples.append((text, label))

        self.labels = list(self.answers)
        if len(self.labels) < 2:
            raise ValueError("训练至少需要两个话题")
        chars = sorted(set("".join(q for q, label in self.samples)))
        # 字典中用字查编号。编号只决定查嵌入表的哪一行。
        self.vocab = {char: i for i, char in enumerate(chars, start=1)}
        self.w = initialize(len(chars)+1, len(self.labels))
        length = max(len(q) for q, label in self.samples)
        ids = np.zeros((len(self.samples), length), dtype=int)
        labels = []
        for i, (q, label) in enumerate(self.samples):
            ids[i, :len(q)] = self.encode(q)
            labels.append(self.labels.index(label))
        train(self.w, ids, np.array(labels), verbose=verbose)

    def encode(self, text):
        return [self.vocab[c] for c in text if c in self.vocab]

    def analyze(self, text):
        tag=mood(clean(text))
        if tag in self.answers:
            return tag,"情绪词及否定规则" 
        text = clean(text)
        if len(text) > LIMIT:
            return None, f"这句话超过 {LIMIT} 个字符，请分成短句。"
        ids = self.encode(text)
        if not ids or len(ids) < len(text) * 0.5:
            return None, "认识的字太少，暂时无法判断。"
        chars = [c for c in text if c in self.vocab]
        probs, cache = forward(self.w, np.array([ids]))
        p = probs[0]
        order = np.argsort(-p)
        label = self.labels[order[0]]
        attention = cache[5][0]
        detail = "话题占比（前三名）\n" + "\n".join(
            f"{self.labels[i]}    {p[i]:.1%}" for i in order[:3])
        detail += "\n\n字 → 编号\n" + "  ".join(f"{c} → {i}" for c, i in zip(chars, ids))
        detail += f"\n\n“{chars[0]}”的嵌入向量（前 4 维）\n"
        detail += "  ".join(f"{x:.2f}" for x in self.w["E"][ids[0], :4])
        detail += f"\n\n首字“{chars[0]}”分配的注意力\n"
        detail += "\n".join(f"{i+1}  {c}   {a:.1%}" for i, (c, a) in enumerate(zip(chars, attention[0])))
        if len(chars) < len(text):
            detail += "\n\n已跳过字表外字符。"
        # 小模型对陌生问题也可能非常自信。至少要与预测话题共享一个连续字对。
        if len(text) == 1 and (text, label) not in self.samples:
            return None, detail + "\n\n请补充几个字。"
        if len(text) > 1:
            pairs = {text[i:i+2] for i in range(len(text)-1)}
            if not any(pair in q for q, topic in self.samples if topic == label for pair in pairs):
                return None, detail + "\n\n没有匹配到同话题的连续字对，暂不作答。"
        if p.max() < 0.55:
            return None, detail + "\n\n最高占比低于 55%，请换个说法。"
        return label, detail

