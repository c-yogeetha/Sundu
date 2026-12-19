#!/usr/bin/env python3
"""Build Sundu v3 YOLO data using file lists and targeted symlinks.

The 454 existing Aquarium QLNY exam images are also present in the newer 638
image HF mirror by original filename. This script uses each once, re-splits the
existing exam by MOV frame group after recording the v2 baseline, and adds only
the 184 additional mirror images. Existing v2 image/label trees remain read-only.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

import yaml

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
HF_LICENSE = "CC BY 4.0"
HF_SOURCE = "LibreYOLO/aquarium-qlnqy"
HF_URL = "https://huggingface.co/datasets/LibreYOLO/aquarium-qlnqy"


def names_map(value):
    if isinstance(value, dict):
        return {int(k): str(v) for k, v in value.items()}
    if isinstance(value, list):
        return {i: str(v) for i, v in enumerate(value)}
    raise ValueError(f"Unsupported class-name mapping: {type(value).__name__}")


def group_key(filename: str) -> str:
    stem = Path(filename).stem
    return re.sub(r"_MOV-\d+.*$", "_MOV", stem, flags=re.IGNORECASE)


def link_file(src: Path, dst: Path):
    if not src.is_file():
        raise FileNotFoundError(f"Missing source file; refusing broken symlink: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() or dst.is_symlink():
        dst.unlink()
    dst.symlink_to(src.resolve())


def write_fish_only_label(src: Path, dst: Path, fish_class: int):
    if not src.is_file():
        raise FileNotFoundError(f"Missing HF annotation; refusing to infer a negative: {src}")
    kept, invalid = [], 0
    for line in src.read_text(errors="replace").splitlines():
        parts = line.strip().split()
        if not parts:
            continue
        if len(parts) != 5:
            invalid += 1
            continue
        try:
            class_id = int(float(parts[0]))
            xywh = [float(v) for v in parts[1:]]
        except ValueError:
            invalid += 1
            continue
        if class_id != fish_class:
            continue
        if not all(math.isfinite(v) and 0 <= v <= 1 for v in xywh) or xywh[2] <= 0 or xywh[3] <= 0:
            invalid += 1
            continue
        kept.append("0 " + " ".join(f"{v:.7f}" for v in xywh))
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text("\n".join(kept) + ("\n" if kept else ""))
    return len(kept), invalid


def stratified_group_split(exam_rows, seed, ratios=(0.65, 0.15, 0.20)):
    groups = defaultdict(list)
    for row in exam_rows:
        groups[group_key(Path(row["orig_path"]).name)].append(row)
    group_split = {}
    rng = random.Random(seed)
    kinds = defaultdict(list)
    for key, rows in groups.items():
        kinds["positive" if any(int(r["n_boxes"]) > 0 for r in rows) else "negative_only"].append(key)
    for keys in kinds.values():
        rng.shuffle(keys)
        n_train = round(len(keys) * ratios[0])
        n_val = round(len(keys) * ratios[1])
        for key in keys[:n_train]:
            group_split[key] = "train"
        for key in keys[n_train:n_train + n_val]:
            group_split[key] = "val"
        for key in keys[n_train + n_val:]:
            group_split[key] = "test"
    return group_split, groups


def write_image_lists(out: Path, files_by_split):
    for split, paths in files_by_split.items():
        p = out / f"{split}.txt"
        # Preserve the local symlink path for HF images so YOLO resolves the
        # rewritten labels under this output tree, not the original multi-class labels.
        p.write_text("\n".join(str(Path(x).absolute()) for x in paths) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="/kaggle/input/notebooks/cyogeetha/sundu-dataset/sundu_dataset")
    ap.add_argument("--aquarium", default="/kaggle/temp/aquarium-qlnqy")
    ap.add_argument("--out", default="/kaggle/temp/sundu_v3_dataset")
    ap.add_argument("--seed", type=int, default=20261219)
    ap.add_argument("--negative-oversample-factor", type=int, default=3)
    args = ap.parse_args()

    base, aquarium, out = Path(args.base), Path(args.aquarium), Path(args.out)
    if not (base / "manifest.csv").is_file() or not (aquarium / "data.yaml").is_file():
        raise FileNotFoundError("Base manifest or Aquarium QLNY data.yaml is missing")

    hf_cfg = yaml.safe_load((aquarium / "data.yaml").read_text())
    class_names = names_map(hf_cfg["names"])
    fish_ids = [i for i, n in class_names.items() if n.strip().casefold() == "fish"]
    if len(fish_ids) != 1:
        raise ValueError(f"Expected one fish class, got {class_names}")
    fish_id = fish_ids[0]

    with (base / "manifest.csv").open(newline="", encoding="utf-8") as f:
        base_rows = list(csv.DictReader(f))
    exam_rows = [r for r in base_rows if r.get("source") == "hf_aquarium_qlnqy" and r.get("split") == "exam"]
    if len(exam_rows) != 454:
        raise ValueError(f"Expected 454 aquarium exam rows, found {len(exam_rows)}")

    # Validate the old train/val/test files from directory listings, not by
    # repeatedly opening each image in the mounted Kaggle input filesystem.
    base_splits = {s: [r for r in base_rows if r.get("split") == s] for s in ("train", "val", "test")}
    for split, rows in base_splits.items():
        image_names = {p.name for p in (base / "images" / split).iterdir() if p.is_file()}
        label_names = {p.name for p in (base / "labels" / split).iterdir() if p.is_file()}
        missing_images = [r["file"] for r in rows if r["file"] not in image_names]
        missing_labels = [Path(r["file"]).stem + ".txt" for r in rows if Path(r["file"]).stem + ".txt" not in label_names]
        if missing_images or missing_labels:
            raise FileNotFoundError(f"Base {split}: missing {len(missing_images)} images and {len(missing_labels)} labels")

    # Index the HF export and prove that all 454 old exam originals overlap.
    hf_items = {}
    hf_original_split = {"train": "train", "valid": "val", "test": "test"}
    for hf_split in ("train", "valid", "test"):
        image_dir, label_dir = aquarium / hf_split / "images", aquarium / hf_split / "labels"
        if not image_dir.is_dir() or not label_dir.is_dir():
            raise FileNotFoundError(f"Missing HF image/label split: {hf_split}")
        labels = {p.name for p in label_dir.glob("*.txt")}
        for p in image_dir.iterdir():
            if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES:
                if p.stem + ".txt" not in labels:
                    raise FileNotFoundError(f"Missing HF label for image: {p.name}")
                hf_items[p.name] = (hf_split, p, label_dir / (p.stem + ".txt"))

    exam_original_names = {Path(r["orig_path"]).name for r in exam_rows}
    overlap = exam_original_names & set(hf_items)
    if len(overlap) != 454:
        raise ValueError(f"Expected exact filename overlap for all 454 exam images; found {len(overlap)}")
    hf_unique = {n: item for n, item in hf_items.items() if n not in overlap}

    group_split, exam_groups = stratified_group_split(exam_rows, args.seed)
    # Additional frames from the same MOV sequence must inherit its split.
    extra_groups = defaultdict(list)
    for name, item in hf_unique.items():
        extra_groups[group_key(name)].append((name, item))
    extra_split = {}
    for key, members in extra_groups.items():
        if key in group_split:
            split = group_split[key]
        else:
            votes = Counter(hf_original_split[item[0]] for _, item in members)
            split = votes.most_common(1)[0][0]
        for name, _ in members:
            extra_split[name] = split

    if out.exists():
        import shutil
        shutil.rmtree(out)
    for split in ("train", "val", "test"):
        (out / "images" / split).mkdir(parents=True, exist_ok=True)
        (out / "labels" / split).mkdir(parents=True, exist_ok=True)

    files_by_split = {s: [] for s in ("train", "val", "test")}
    manifest = []
    counts = {s: Counter() for s in ("train", "val", "test")}
    source_counts = Counter()
    invalid_labels = 0

    # Existing v2 data stays in-place: image paths point directly at Kaggle Input.
    for split, rows in base_splits.items():
        for r in rows:
            image_path = base / "images" / split / r["file"]
            label_path = base / "labels" / split / (Path(r["file"]).stem + ".txt")
            files_by_split[split].append(str(image_path))
            n = int(r["n_boxes"])
            counts[split]["images"] += 1
            counts[split]["positive_images"] += int(n > 0)
            counts[split]["negative_images"] += int(n == 0)
            counts[split]["boxes"] += n
            source_counts[(split, r["source"])] += 1
            manifest.append({
                "image": str(image_path), "label": str(label_path), "split": split,
                "source": r["source"], "license": r["licence"], "target_boxes": n,
                "target_fish_present": bool(n), "group": r["group"],
            })

    # After keeping the full v2 baseline, split exam data by video group.
    # Base labels are already converted to one-class fish-only YOLO labels.
    exam_negative_train = []
    for r in exam_rows:
        key = group_key(Path(r["orig_path"]).name)
        split = group_split[key]
        image_path = base / "exam" / "images" / r["file"]
        label_path = base / "exam" / "labels" / (Path(r["file"]).stem + ".txt")
        if not image_path.is_file() or not label_path.is_file():
            raise FileNotFoundError(f"Missing exam pair: {image_path} / {label_path}")
        files_by_split[split].append(str(image_path))
        n = int(r["n_boxes"])
        counts[split]["images"] += 1
        counts[split]["positive_images"] += int(n > 0)
        counts[split]["negative_images"] += int(n == 0)
        counts[split]["boxes"] += n
        source_counts[(split, "existing_aquarium_exam_group_split")] += 1
        manifest.append({
            "image": str(image_path), "label": str(label_path), "split": split,
            "source": "existing_aquarium_exam_group_split", "license": "CC BY 4.0 (Roboflow 100)",
            "target_boxes": n, "target_fish_present": bool(n), "group": key,
        })
        if split == "train" and n == 0:
            exam_negative_train.append(image_path)

    # Add only new images outside the 454-image exam overlap. Their image bytes
    # are symlinked; labels are rewritten to keep only the fish class as id 0.
    for name, (hf_split, image_path, label_path) in sorted(hf_unique.items()):
        split = extra_split[name]
        dst_name = "aqqlnqy_" + name
        dst_image = out / "images" / split / dst_name
        dst_label = out / "labels" / split / (Path(dst_name).stem + ".txt")
        link_file(image_path, dst_image)
        fish_boxes, invalid = write_fish_only_label(label_path, dst_label, fish_id)
        invalid_labels += invalid
        files_by_split[split].append(str(dst_image))
        counts[split]["images"] += 1
        counts[split]["positive_images"] += int(fish_boxes > 0)
        counts[split]["negative_images"] += int(fish_boxes == 0)
        counts[split]["boxes"] += fish_boxes
        source_counts[(split, "aquarium_qlnqy_unique")] += 1
        manifest.append({
            "image": str(dst_image), "label": str(dst_label), "split": split,
            "source": "aquarium_qlnqy_unique", "license": HF_LICENSE + " (Hugging Face; cite Roboflow 100)",
            "target_boxes": fish_boxes, "target_fish_present": bool(fish_boxes), "group": group_key(name),
        })

    if invalid_labels:
        raise ValueError(f"{invalid_labels} HF label files contain malformed/out-of-range fish boxes")

    # Oversample only the verified negative training images. The holdout partitions
    # remain unique and group-disjoint; duplicate samples change sampling weight only.
    factor = max(1, args.negative_oversample_factor)
    oversampled = 0
    for original in exam_negative_train:
        original_label = base / "exam" / "labels" / (original.stem + ".txt")
        for repeat in range(1, factor):
            dst_name = f"negdup{repeat}_" + original.name
            dst_image = out / "images" / "train" / dst_name
            dst_label = out / "labels" / "train" / (Path(dst_name).stem + ".txt")
            link_file(original, dst_image)
            dst_label.write_text("")
            files_by_split["train"].append(str(dst_image))
            counts["train"]["images"] += 1
            counts["train"]["negative_images"] += 1
            source_counts[("train", "aquarium_negative_oversample")] += 1
            manifest.append({
                "image": str(dst_image), "label": str(dst_label), "split": "train",
                "source": "aquarium_negative_oversample", "license": "same source; duplicate used for sampling weight",
                "target_boxes": 0, "target_fish_present": False, "group": group_key(original.name),
            })
            oversampled += 1

    write_image_lists(out, files_by_split)
    data_yaml = {
        "path": str(out),
        "train": str(out / "train.txt"),
        "val": str(out / "val.txt"),
        "test": str(out / "test.txt"),
        "names": {0: "fish"},
    }
    (out / "data.yaml").write_text(yaml.safe_dump(data_yaml, sort_keys=False))
    with (out / "manifest.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(manifest[0].keys()))
        w.writeheader()
        w.writerows(manifest)

    report = {
        "dataset": "Sundu v3 single-class fish detection",
        "seed": args.seed,
        "negative_oversample_factor": factor,
        "negative_oversampled_copies": oversampled,
        "hf_dataset": HF_SOURCE,
        "hf_license": HF_LICENSE,
        "hf_source_url": HF_URL,
        "hf_total_images": len(hf_items),
        "hf_exact_filename_overlap_with_existing_exam": len(overlap),
        "hf_unique_additional_images": len(hf_unique),
        "hf_fish_class_id": fish_id,
        "hf_class_names": class_names,
        "exam_groups": len(exam_groups),
        "exam_group_split_counts": dict(Counter(group_split.values())),
        "images_per_split": {s: dict(v) for s, v in counts.items()},
        "source_images_per_split": {f"{s}:{src}": n for (s, src), n in source_counts.items()},
        "split_policy": "v2 train/val/test preserved; 454 exam items re-split by MOV group after v2 baseline; exact HF duplicates excluded; only unique HF items added; training negatives oversampled only",
        "warning": "The former full 454-image exam is no longer an independent v3 test after some groups enter training. Report the pre-v3 v2 baseline separately and v3 metrics on only the new group-held-out test partition.",
    }
    (out / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True))
    print(json.dumps(report, indent=2))
    print("DATASET_READY", out, "SYMLINKED_INPUT_IMAGES_ONLY")


if __name__ == "__main__":
    main()
