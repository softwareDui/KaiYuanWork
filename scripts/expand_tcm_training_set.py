"""Create a new TCM split version by moving compatible cases into training."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import random
from shutil import copyfile
from tempfile import TemporaryDirectory

from prepare_tcm_dataset import NON_ALPHANUMERIC, canonical_disease, normalized


TRAIN = "prediction_train.jsonl"
POOL = "collection_pool.jsonl"
COPIED_SPLITS = ("prediction_validation.jsonl", "prediction_test.jsonl", "collection_seed.jsonl")
PARENT_LABELS = {
    "急性支气管炎": "支气管炎",
    "慢性支气管炎": "支气管炎",
    "慢性萎缩性胃炎": "慢性胃炎",
    "慢性浅表性胃炎": "慢性胃炎",
    "急性上呼吸道感染": "上呼吸道感染",
    "病毒性上呼吸道感染": "上呼吸道感染",
    "1型糖尿病": "糖尿病",
    "2型糖尿病": "糖尿病",
    "高血压1级": "高血压",
    "高血压2级": "高血压",
    "高血压3级": "高血压",
    "神经根型颈椎病": "颈椎病",
    "椎动脉型颈椎病": "颈椎病",
    "腰椎间盘突出伴神经根病": "腰椎间盘突出",
    "非器质性失眠症": "失眠",
    "糜烂性胃炎": "胃炎",
    "萎缩性胃炎": "胃炎",
}


def rows(path):
    with path.open("rb") as handle:
        for line in handle:
            yield line, json.loads(line)


def description_group(row):
    return NON_ALPHANUMERIC.sub("", normalized(row["content"])) or row["id"]


def training_label(row):
    raw = row["western_diagnosis"]
    if not raw or not row["chief_complaint"]:
        return ""
    canonical = canonical_disease(raw)
    return PARENT_LABELS.get(canonical, canonical)


def select_cases(pool, label_counts, blocked_groups, needed):
    groups = {}
    for _, row in rows(pool):
        key = description_group(row)
        label = training_label(row)
        if key in blocked_groups:
            continue
        if key not in groups:
            groups[key] = (label, [row["id"]])
        else:
            first_label, ids = groups[key]
            ids.append(row["id"])
            if label != first_label:
                groups[key] = ("", ids)

    by_label = defaultdict(list)
    for label, ids in reversed(groups.values()):
        if label in label_counts:
            by_label[label].append(ids)
    selection = {}
    sizes = Counter(label_counts)
    while len(selection) < needed:
        left = needed - len(selection)
        labels = [label for label in by_label if any(len(ids) <= left for ids in by_label[label])]
        if not labels:
            raise ValueError("Insufficient compatible cases to reach the target with intact groups")
        label = min(labels, key=lambda value: (sizes[value], value))
        index = next(i for i in range(len(by_label[label]) - 1, -1, -1)
                     if len(by_label[label][i]) <= left)
        ids = by_label[label].pop(index)
        selection.update(dict.fromkeys(ids, label))
        sizes[label] += len(ids)
    return selection


def expand(source, destination, target):
    if destination.exists():
        raise FileExistsError(destination)
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    base_count = manifest["files"][TRAIN]["count"]
    if target <= base_count:
        raise ValueError("Target must exceed the existing training count")
    training = [row for _, row in rows(source / TRAIN)]
    counts = Counter(row["type"] for row in training)
    if len(training) != base_count:
        raise ValueError("Training count does not match the source manifest")
    blocked = {description_group(row) for row in training}
    blocked.update(description_group(row) for name in COPIED_SPLITS for _, row in rows(source / name))
    selection = select_cases(source / POOL, counts, blocked, target - base_count)

    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent, prefix=".tcm-expand-") as staging:
        output = Path(staging) / "dataset"
        output.mkdir()
        (output / ".gitignore").write_text("*\n", encoding="utf-8")
        for name in COPIED_SPLITS:
            copyfile(source / name, output / name)
        moved = defaultdict(Counter)
        with (output / POOL).open("wb") as handle:
            for line, row in rows(source / POOL):
                label = selection.get(row["id"])
                if label is None:
                    handle.write(line)
                    continue
                raw = row["western_diagnosis"]
                row["type"] = label
                row["aliases"] = manifest["aliases"].get(label, [])
                if canonical_disease(raw) != label:
                    row["training_label_relation"] = "parent"
                training.append(row)
                moved[label][raw] += 1

        order = list(range(manifest["source_count"]))
        random.Random(manifest["random_seed"]).shuffle(order)
        rank = {index: position for position, index in enumerate(order)}
        training.sort(key=lambda row: rank[row["source_index"]])
        with (output / TRAIN).open("w", encoding="utf-8", newline="\n") as handle:
            for row in training:
                handle.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")

        manifest["files"][TRAIN]["count"] = target
        manifest["files"][POOL]["count"] -= len(selection)
        for name in (TRAIN, POOL):
            with (output / name).open("rb") as handle:
                manifest["files"][name]["sha256"] = sha256_digest(handle)
        for label, raw_counts in moved.items():
            manifest["label_counts"][label]["prediction_train"] += sum(raw_counts.values())
        manifest["training_expansion"] = {
            "base_version": source.name,
            "base_training_count": base_count,
            "added": len(selection),
            "selection": "prioritize classes with fewer training cases; preserve normalized description groups",
            "parent_label_mapping": PARENT_LABELS,
            "added_by_label_and_original_diagnosis": moved,
            "base_model_split_ratios_apply_before_expansion": True,
        }
        (output / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        output.rename(destination)
    return moved


def sha256_digest(handle):
    digest = sha256()
    for chunk in iter(lambda: handle.read(1024 * 1024), b""):
        digest.update(chunk)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--target", type=int, default=3500)
    args = parser.parse_args()
    additions = expand(args.source, args.destination, args.target)
    print(json.dumps({label: sum(counts.values()) for label, counts in additions.items()},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
