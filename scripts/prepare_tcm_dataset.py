"""Prepare disjoint modeling and replay datasets from SFT_structGeneral_310860."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import random
import re
from tempfile import TemporaryDirectory
import unicodedata


SOURCE = "SylvanL/Traditional-Chinese-Medicine-Dataset-SFT/SFT_structGeneral_310860.json"
MODEL_SPLITS = ("prediction_train", "prediction_validation", "prediction_test")
REPLAY_SPLITS = ("collection_seed", "collection_pool")
SPLIT_RATIOS = (0.8, 0.1, 0.1)
ALIASES = {"过敏性鼻炎": ("变应性鼻炎",)}
INPUT_FIELDS = (
    "年龄", "性别", "身高", "体重", "心率", "低压", "高压", "主诉",
    "现病史", "既往史", "体格检查", "辅助检查", "西医诊断", "中医诊断",
    "证型", "诊断", "初步诊断", "治疗方案", "方剂", "中药",
)
OUTPUT_FIELDS = ("诊断", "西医诊断", "中医诊断", "证型", "治疗方案", "方剂", "中药")


def field_pattern(names):
    names = sorted(names, key=len, reverse=True)
    return re.compile(r"(?<!\S)(" + "|".join(names) + r")\s*[:：]\s*")


INPUT_PATTERN = field_pattern(INPUT_FIELDS)
OUTPUT_PATTERN = field_pattern(OUTPUT_FIELDS)
CURRENT_VISIT = re.compile(r"(?:^|(?<=\s))基本信息\s*[:：]\s*")
NON_ALPHANUMERIC = re.compile(r"[^\w]+|_", re.UNICODE)


def extract_fields(text, pattern):
    fields = {}
    markers = list(pattern.finditer(text))
    for index, marker in enumerate(markers):
        end = markers[index + 1].start() if index + 1 < len(markers) else len(text)
        value = " ".join(text[marker.end():end].split())
        if value:
            fields.setdefault(marker[1], value)
    return fields


def normalized(text):
    return unicodedata.normalize("NFKC", text).casefold()


def number(text):
    return float(text) if re.fullmatch(r"\d+(?:\.\d+)?", text) else None


def canonical_disease(raw):
    value = normalized(raw)
    for disease, aliases in ALIASES.items():
        forms = {disease, *aliases}
        for alias in aliases:
            forms.update((f"{disease}[{alias}]", f"{disease}({alias})"))
        if value in forms:
            return disease
    # Spaces at top level may separate multiple diagnoses. Keep these for replay.
    unbracketed = re.sub(r"\[[^\]]*\]|\([^)]*\)", "", value)
    if re.search(r"[\s、,;|/]", unbracketed):
        return ""
    return raw


def parse_record(index, raw):
    current = CURRENT_VISIT.search(raw["input"])
    fields = extract_fields(raw["input"][current.end():], INPUT_PATTERN) if current else {}
    result = extract_fields(raw["output"], OUTPUT_PATTERN)
    complaint = fields.get("主诉", "")
    history = fields.get("现病史", "")
    content = "。".join(part for part in (complaint, history) if part)
    disease_raw = result.get("西医诊断", "")
    record = {
        "id": f"tcm-310860-{index + 1:06}",
        "source_index": index,
        "content": content,
        "chief_complaint": complaint,
        "present_illness": history,
        "age": number(fields.get("年龄", "")),
        "sex": fields.get("性别", ""),
        "height_cm": number(fields.get("身高", "")),
        "weight_kg": number(fields.get("体重", "")),
        "western_diagnosis": disease_raw,
        "tcm_diagnosis": result.get("中医诊断", ""),
        "syndrome": result.get("证型", ""),
        "formula": result.get("方剂", ""),
        "herbs": result.get("中药", ""),
    }
    disease = canonical_disease(disease_raw) if complaint and disease_raw else ""
    group = NON_ALPHANUMERIC.sub("", normalized(content)) or record["id"]
    return record, disease, group


def split_model_groups(groups, assignments, minimum_samples):
    by_disease = defaultdict(list)
    for entries in groups.values():
        labels = {label for _, label in entries}
        if len(labels) == 1 and "" not in labels:
            by_disease[labels.pop()].append(entries)

    counts = {}
    for label, entries in sorted(by_disease.items()):
        total = sum(map(len, entries))
        if total < minimum_samples or len(entries) < 10:
            continue
        targets = [total * ratio for ratio in SPLIT_RATIOS]
        sizes = [0] * len(MODEL_SPLITS)
        allocated = []
        # Balance per disease while keeping identical normalized descriptions together.
        for group in sorted(entries, key=len, reverse=True):
            split = min(range(len(sizes)), key=lambda i: (sizes[i] + len(group)) / targets[i])
            sizes[split] += len(group)
            allocated.append((split, group))
        if not all(sizes):
            continue
        counts[label] = dict(zip(MODEL_SPLITS, sizes))
        for split, group in allocated:
            for record, _ in group:
                record["type"] = label
                record["aliases"] = ALIASES.get(label, ())
                assignments[record["id"]] = MODEL_SPLITS[split]
    return counts


def prepare(source, destination, seed, seed_cases, minimum_samples):
    if destination.exists():
        raise FileExistsError(destination)
    data = source.read_bytes()
    source_hash = sha256(data).hexdigest()
    raw_rows = json.loads(data)
    order = list(range(len(raw_rows)))
    random.Random(seed).shuffle(order)
    groups = defaultdict(list)
    records = []
    seen = set()
    for index in order:
        raw = raw_rows[index]
        duplicate_key = "\0".join(
            " ".join(normalized(raw[field]).split()) for field in ("input", "output")
        )
        fingerprint = sha256(duplicate_key.encode()).digest()
        if fingerprint in seen:
            continue
        seen.add(fingerprint)
        record, disease, group = parse_record(index, raw)
        records.append(record)
        groups[group].append((record, disease))
    del data, raw_rows, seen

    assignments = {}
    labels = split_model_groups(groups, assignments, minimum_samples)
    if not labels:
        raise ValueError("No disease reaches the configured minimum after grouping")

    replay_count = len(records) - len(assignments)
    if replay_count <= seed_cases:
        raise ValueError("The seed would leave no cases for replay")
    actual_seed = 0
    for entries in groups.values():
        if actual_seed == seed_cases:
            break
        ids = [record["id"] for record, _ in entries]
        if ids[0] in assignments or actual_seed + len(ids) > seed_cases:
            continue
        for case_id in ids:
            assignments[case_id] = REPLAY_SPLITS[0]
        actual_seed += len(ids)
    if actual_seed != seed_cases:
        raise ValueError("Could not fill the seed while keeping description groups intact")

    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent, prefix=".tcm-build-") as staging:
        output = Path(staging) / "dataset"
        output.mkdir()
        (output / ".gitignore").write_text("*\n", encoding="utf-8")
        counts = Counter()
        hashes = {}
        from contextlib import ExitStack
        with ExitStack() as stack:
            handles = {
                split: stack.enter_context((output / f"{split}.jsonl").open("wb"))
                for split in MODEL_SPLITS + REPLAY_SPLITS
            }
            checksums = {split: sha256() for split in handles}
            for record in records:
                split = assignments.get(record["id"], REPLAY_SPLITS[1])
                line = (json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
                handles[split].write(line)
                checksums[split].update(line)
                counts[split] += 1
            hashes = {split: checksum.hexdigest() for split, checksum in checksums.items()}
        manifest = {
            "source": SOURCE,
            "source_sha256": source_hash,
            "source_count": len(order),
            "duplicates_removed": len(order) - len(records),
            "random_seed": seed,
            "model_split_ratios": dict(zip(MODEL_SPLITS, SPLIT_RATIOS)),
            "minimum_samples_per_disease": minimum_samples,
            "case_id_basis": "one-based original row position; source_index is zero-based",
            "grouping": "identical current complaint and present illness after case, width, whitespace and punctuation normalization",
            "replay_order": "JSONL file order; collection_seed is preloaded, collection_pool is consumed sequentially",
            "time_fields": "assign simulated collection time on ingestion",
            "aliases": ALIASES,
            "label_counts": labels,
            "files": {
                f"{split}.jsonl": {"count": counts[split], "sha256": hashes[split]}
                for split in MODEL_SPLITS + REPLAY_SPLITS
            },
        }
        (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        output.rename(destination)
    return counts, len(labels), len(order) - len(records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--seed-cases", type=int, default=1000)
    parser.add_argument("--min-label-samples", type=int, default=100)
    args = parser.parse_args()
    if args.seed_cases < 1 or args.min_label_samples < 1:
        parser.error("seed-cases and min-label-samples must be positive")
    counts, labels, duplicates = prepare(
        args.source, args.destination, args.seed, args.seed_cases, args.min_label_samples
    )
    print(json.dumps({"counts": counts, "diseases": labels, "duplicates_removed": duplicates}, indent=2))


if __name__ == "__main__":
    main()
