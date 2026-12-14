"""Rank local training cases and expose only allowlisted symptom snippets."""
from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json
import re
from medical_app.prediction.inquiry import OPTIONS
from .models.seven_models import TOP7
from .text import clean, read

PATH = TOP7 / "cases"
TERMS = set((" ".join(OPTIONS.values()) + """
咳嗽 咳痰 痰粘 痰黏 气喘 喘息 鼻塞 流涕 流清涕 打喷嚏 鼻痒 咽痛 咽干 咽痒 咽喉干燥 声音嘶哑
恶寒 怕风 恶风 发冷 手脚冰凉 全身痛 身痛 头晕 眩晕 耳鸣 头胀 偏头痛 眼干 目眩 心烦 烦躁 焦虑
入睡难 早醒 易醒 睡眠差 睡眠不好 睡眠正常 胸痛 心慌 心悸 心痛 气短 呼吸困难 倦怠 疲倦 四肢无力
腹痛 胃痛 胃胀 胃脘痛 胃胀痛 呕吐 嗳气 泛酸 反胃 烧心 消化不良 食欲差 胃口差 食欲中等
大便正常 小便正常 大便干结 大便秘结 大便干 大便稀 大便不成形 大便次数多 大便粘马桶 小便赤涩 尿急 尿痛
月经量少 月经量多 月经不调 痛经 白带多 月经提前 月经推迟 小腹疼痛 下腹痛 腹部疼痛
腰痛 腰疼 腰酸背痛 腰骶疼痛 腰部疼痛 背痛 腿痛 膝痛 关节疼痛 关节痛 四肢疼痛 下肢疼痛 膝关节疼痛
颈部疼痛 颈痛 肩痛 肢体麻木 手麻 脚麻 下肢水肿 浮肿 皮肤瘙痒 皮疹 瘙痒 口臭 口淡 口黏
""").split())
PATTERN = re.compile("|".join(sorted(TERMS,key=lambda t:(-len(t),t))))


def snippets(text):
    return list(dict.fromkeys(m.group() for m in PATTERN.finditer(text)
                              if not text[max(0,m.start()-2):m.start()].endswith(("无","否认","未见","没有","不伴"))))


def digest(text):
    return sha256(text.encode()).hexdigest()


def training_formulas(ids):
    from medical_app.collection.source import DATASET, verify
    files = sorted(DATASET.glob("*.jsonl"))
    verify([p.name for p in files])
    result = {}
    for file in files:
        with file.open(encoding="utf8") as stream:
            for line in stream:
                row = json.loads(line)
                if row["id"] not in ids:
                    continue
                name = row["formula"].strip()
                if re.fullmatch(r"[一-龥]{2,22}",name) and name not in {"不详","未记录","无方","自拟方"}:
                    result[row["id"]] = name
    return result


def build():
    import numpy as np
    from sklearn.feature_extraction.text import TfidfVectorizer
    from scipy.sparse import save_npz
    PATH.mkdir(exist_ok=True)
    labels = set(json.loads((TOP7/"counts.json").read_text("utf8")))
    cases, texts = [], []
    train = read("train.json")
    formulas = training_formulas({r[0] for r in train if r[3] in labels})
    for rid, chief, text, label in train:
        if label not in labels:
            continue
        terms = snippets(text)
        if not terms:
            continue
        cases.append([label,terms,digest(text),formulas.get(rid)])
        texts.append(text)
    vectorizer = TfidfVectorizer(analyzer="char",ngram_range=(1,2),min_df=5,dtype=np.float32)
    matrix = vectorizer.fit_transform(texts)
    save_npz(PATH/"matrix.npz",matrix)
    np.save(PATH/"idf.npy",vectorizer.idf_)
    (PATH/"cases.json").write_text(json.dumps(cases,ensure_ascii=False),"utf8")
    (PATH/"vocab.json").write_text(json.dumps({k:int(v) for k,v in vectorizer.vocabulary_.items()},ensure_ascii=False),"utf8")
    print(matrix.shape)


@lru_cache(maxsize=1)
def index():
    import numpy as np
    from scipy.sparse import load_npz
    from sklearn.feature_extraction.text import TfidfVectorizer
    # 恢复建索引时的词表和逆文档频率，保证查询与历史矩阵的列一一对应。
    vocab = json.loads((PATH/"vocab.json").read_text("utf8"))
    vec = TfidfVectorizer(analyzer="char",ngram_range=(1,2),vocabulary=vocab,dtype=np.float32)
    vec.idf_ = np.load(PATH/"idf.npy")
    return vec,load_npz(PATH/"matrix.npz"),json.loads((PATH/"cases.json").read_text("utf8"))


def retrieve(text, targets):
    # 缺少检索索引时单独报告不可用，七证分类结果仍可返回。
    if not (PATH/"vocab.json").exists():
        return False
    vec,matrix,rows = index()
    text = clean(text)
    # 向量已做归一化，稀疏矩阵点积可直接比较文本相似程度。
    scores = (matrix @ vec.transform([text]).T).toarray().ravel()
    query = digest(text)
    terms = {word for word in snippets(text) if not word.endswith("正常")}
    counts = {label:Counter() for label in targets}
    seen = set()
    for i in scores.argsort()[::-1]:
        # 结果已按分数降序排列，第一条低于阈值时后续记录也不会入选。
        if scores[i]<.12:
            break
        label,words,key,*extra = rows[i]
        # 排除与输入完全相同的文本，同一候选下只保留有共同症状的不同描述。
        if label not in targets or key==query or (label,key) in seen or not terms.intersection(words):
            continue
        seen.add((label,key))
        item = targets[label]
        if extra and extra[0]:
            counts[label][extra[0]] += 1
        # 展示列表最多三条，方剂计数继续累积所有符合条件的记录。
        if len(item["cases"])<3:
            item["cases"].append(dict(label=label,terms=words[:12],similarity=round(float(scores[i]),3)))
    for label,item in targets.items():
        # 方剂至少出现三次才展示，计数只描述检索到的历史记录。
        item["formulas"] = [dict(name=name,count=n) for name,n in counts[label].most_common(3) if n>=3]
    return True


if __name__=="__main__":
    build()
