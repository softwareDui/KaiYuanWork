"""Class-conditional symptom questions and label facets for the teaching UI."""
from functools import lru_cache
import json
from medical_app.common.paths import DATA

OPTIONS = {
    "寒热": "怕冷 畏寒 发热 潮热 手足冷 五心烦热",
    "出汗": "自汗 盗汗 无汗 汗多",
    "口感": "口苦 口干 口渴 口淡 口黏",
    "饮食": "食欲不振 纳差 食少 恶心 腹胀 反酸",
    "睡眠": "失眠 多梦 易醒 入睡困难",
    "二便": "便秘 大便干 便溏 腹泻 尿频 夜尿多",
    "痰咳": "干咳 白痰 黄痰 痰多 气短 胸闷",
    "伴随症状": "乏力 心悸 头晕 头痛 腰酸 水肿",
    "舌象": "舌淡 舌红 舌暗 苔白 苔黄 苔腻 苔少",
    "脉象": "脉弦 脉细 脉滑 脉沉 脉弱 脉数 脉浮",
}


def facets(label):
    # 标签来自证型名称中已有的字词，仅用于解释候选，不参与模型打分。
    return [tag for tag in "肝 心 脾 肺 肾 胃 胆 气 血 痰 湿 寒 热 瘀 风 阴 阳 虚 实".split() if tag in label]


@lru_cache(maxsize=1)
def profile():
    path = DATA / "syndrome/inquiry.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def questions(candidates, text):
    profiles = profile()
    def contrast(term):
        values = [profiles.get(c["name"],{}).get(term,0) for c in candidates]
        return max(values)-min(values)
    result = []
    for key, terms in OPTIONS.items():
        words = terms.split()
        if any(t in text for t in words):
            continue
        result.append(dict(title=key, options=sorted(words,key=contrast,reverse=True)))
    return sorted(result,key=lambda q:contrast(q["options"][0]),reverse=True)

