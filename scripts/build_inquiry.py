"""Fit question profiles using training descriptions only. Audit labels separately."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from medical_app.prediction.inquiry import OPTIONS
from medical_app.prediction.text import ROOT, read

labels = set(read("meta.json")["labels"])
terms = " ".join(OPTIONS.values()).split()
profiles = defaultdict(Counter)
counts = Counter()
texts = defaultdict(set)
for _, chief, text, label in read("train.json"):
    texts[text].add(label)
    if label in labels:
        counts[label] += 1
        profiles[label].update(t for t in terms if t in text)
rates = {label:{t:round(n/(counts[label]+30),5) for t,n in freq.items()} for label,freq in profiles.items()}
(ROOT/"inquiry.json").write_text(json.dumps(rates,ensure_ascii=False),encoding="utf8")
external = json.loads((ROOT.parent/"Train_TCM_Data_v1.json").read_text(encoding="utf-8-sig"))
pairs = Counter()
for group in texts.values():
    if len(group)>1:
        pairs[tuple(sorted(group))] += 1
audit = dict(conflicts=sum(pairs.values()), review=pairs.most_common(40),
             external=len(external), matched=sum(r["TCM Syndrome"].removesuffix("证")+"证" in labels for r in external))
(ROOT/"label_review.json").write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding="utf8")
print(audit["conflicts"],audit["matched"])

