#!/usr/bin/env python3
"""Prepare Sundu v3 detection data without copying the original image trees.

The existing 454-image Aquarium QLNY exam overlaps the newer 638-image export
by original filename. This builder uses the existing exam annotations as a
group-held-out/trainable source after recording the pre-v3 v2 baseline, excludes
the duplicated copies from the HF export, and keeps whole MOV frame groups in
one split. Images are symlinked; only rewritten labels and metadata are written.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import random
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path

import yaml

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
HF_LICENSE = "CC BY 4.0"
HF_SOURCE = "LibreYOLO/aquarium-qlnqy"
SOURCE_URL = "https://huggingface.co/datasets/LibreYOLO/aquarium-qlnqy"


def parse_names(value):
    if isinstance(value, dict):
        return {int(k): str(v) for k, v in value.items()}
    if isinstance(value, list):
        return {i: str(v) for i, v in enumerate(value)}
    raise ValueError(f"Unsupported class-name format: {type(value).__name__}")


def group_key(filename: str) -> str:
    """Group frame sequences named *_MOV-0, *_MOV-1, etc. together."""
    stem = Path(filename).stem
    stem = re.sub(r"_MOV-\d+.*$", "_MOV", stem, flags=re.IGNORECASE)
    return stem


def safe_link(src: Path, dst: Path) -> None:
    if not src.is_file():
        raise FileNotFoundError(f"Source image/label missing; refusing to create a broken link: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() or dst.is_symlink():
        dst.unlink()
    dst.symlink_to(src.resolve())


def copy_target_labels(src: Path, dst: Path, fish_class: int) -> tuple[int, bool]:
    """Write only target-fish boxes as class 0; empty file means no target fish."""
    kept = []
    bad = 0
    if not src.is_file():
        raise FileNotFoundError(f"Missing HF annotation; refusing to infer a negative: {src}")
    if src.exists():
        for line in src.read_text(errors="replace").splitlines():
            parts = line.strip().split()
            if not parts:
                continue
            if len(parts) != 5:
                bad += 1
                continue
            try:
                class_id = int(float(parts[0]))
                coords = [float(x) for x in parts[1:]]
            except ValueError:
                bad += 1
                continue
            if class_id != fish_class:
                continue
            if not all(math.isfinite(x) and 0 <= x <= 1 for x in coords):
                bad += 1
                continue
            if coords[2] <= 0 or coords[3] <= 0:
                bad += 1
                continue
            kept.append("0 " + " ".join(f"{x:.7f}" for x in coords))
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text("\n".join(kept) + ("\n" if kept else ""))
    return len(kept), bad > 0


def read_base_manifest(path: Path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def allocate_group_splits(exam_rows, seed: int, ratios=(0.65, 0.15, 0.20)):
    """Deterministic, label-stratified group assignment; no MOV group crosses splits."""
    groups = defaultdict(list)
    for row in exam_rows:
        key = group_key(Path(row["orig_path"]).name)
        groups[key].append(row)

    by_kind = defaultdict(list)
    for key, rows in groups.items():
        kind = "positive" if any(int(r["n_boxes"]) > 0 for r in rows) else "negative_only"
        by_kind[kind].append(key)

    rng = random.Random(seed)
    group_split = {}
    for kind, keys in by_kind.items():
        rng.shuffle(keys)
        n = len(keys)
        n_train = int(round(n * ratios[0]))
        n_val = int(round(n * ratios[1]))
        # The remainder is held out for v3 test.
        for key in keys[:n_train]:
            group_split[key] = "train"
        for key in keys[n_train:n_train + n_val]:
            group_split[key] = "val"
        for key in keys[n_train + n_val:]:
            group_split[key] = "test"
    return group_split, groups


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="/kaggle/input/notebooks/cyogeetha/sundu-dataset/sundu_dataset")
    ap.add_argument("--aquarium", default="/kaggle/temp/aquarium-qlnqy")
    ap.add_argument("--out", default="/kaggle/temp/sundu_v3_dataset")
    ap.add_argument("--seed", type=int, default=20261219)
    ap.add_argument("--negative-oversample-factor", type=int, default=3,
                    help="Total training appearances per verified negative-only exam image.")
    args = ap.parse_args()

    base, aquarium, out = Path(args.base), Path(args.aquarium), Path(args.out)
    if not (base / "manifest.csv").is_file():
        raise FileNotFoundError(f"Missing base manifest: {base / 'manifest.csv'}")
    if not (aquarium / "data.yaml").is_file():
        raise FileNotFoundError(f"Missing Aquarium QLNY data.yaml: {aquarium / 'data.yaml'}")

    hf_cfg = yaml.safe_load((aquarium / "data.yaml").read_text())
    names = parse_names(hf_cfg["names"])
    fish_matches = [i for i, name in names.items() if name.strip().casefold() == "fish"]
    if len(fish_matches) != 1:
        raise ValueError(f"Expected exactly one class named fish; got {names}")
    fish_class = fish_matches[0]

    all_rows = read_base_manifest(base / "manifest.csv")
    exam_rows = [r for r in all_rows if r.get("source") == "hf_aquarium_qlnqy" and r.get("split") == "exam"]
    if len(exam_rows) != 454:
        raise ValueError(f"Expected the audited 454-image QLNY exam set, found {len(exam_rows)}")

    # All 454 existing exam source filenames occur in the new 638-image mirror.
    # Use each original once via the base exam tree, never via a duplicate HF copy.
    exam_source_names = {Path(r["orig_path"]).name for r in exam_rows}
    hf_images = {}
    hf_split_dirs = {"train": "train", "valid": "val", "test": "test"}
    for hf_split, out_split in hf_split_dirs.items():
        image_dir = aquarium / hf_split / "images"
        label_dir = aquarium / hf_split / "labels"
        if not image_dir.is_dir() or not label_dir.is_dir():
            raise FileNotFoundError(f"Missing HF split image/label directory: {hf_split}")
        for image_path in image_dir.iterdir():
            if image_path.is_file() and image_path.suffix.lower() in IMAGE_SUFFIXES:
                hf_images[image_path.name] = (hf_split, image_path, label_dir / (image_path.stem + ".txt"))

    matched_exam = exam_source_names & set(hf_images)
    if len(matched_exam) != 454:
        raise ValueError(f"Expected all 454 exam names to match HF mirror, found {len(matched_exam)}")
    hf_unique = {name: item for name, item in hf_images.items() if name not in matched_exam}

    group_split, exam_groups = allocate_group_splits(exam_rows, args.seed)
    # Keep any extra frames from an already-known MOV sequence in the same split.
    unique_by_group = defaultdict(list)
    for name, item in hf_unique.items():
        unique_by_group[group_key(name)].append((name, item))

    unique_split = {}
    for key, members in unique_by_group.items():
        if key in group_split:
            split = group_split[key]
        else:
            votes = Counter(hf_split_dirs[item[0]] for _, item in members)
            split = votes.most_common(1)[0][0]
        for name, item in members:
            unique_split[name] = split

    if out.exists():
        shutil.rmtree(out)
    for split in ("train", "val", "test"):
        (out / "images" / split).mkdir(parents=True, exist_ok=True)
        (out / "labels" / split).mkdir(parents=True, exist_ok=True)

    manifest = []
    bad_labels = 0
    label_counts = Counter()
    split_image_counts = Counter()
    split_positive_images = Counter()
    split_negative_images = Counter()
    source_counts = Counter()

    def add_record(src_image: Path, src_label: Path | None, split: str,
                   source: str, license_name: str, relabel_fish_class: int | None,
                   prefix: str = ""):
        nonlocal bad_labels
        dst_name = prefix + src_image.name
        dst_image = out / "images" / split / dst_name
        dst_label = out / "labels" / split / (Path(dst_name).stem + ".txt")
        safe_link(src_image, dst_image)
        if relabel_fish_class is None:
            if src_label is not None and src_label.is_file():
                safe_link(src_label, dst_label)
                raw = src_label.read_text(errors="replace").strip()
                n_boxes = len(raw.splitlines()) if raw else 0
                # Existing Sundu labels must remain the one-class fish contract.
                for line in raw.splitlines():
                    if line.strip() and line.split()[0] not in {"0", "0.0"}:
                        raise ValueError(f"Non-zero class found in base single-class label: {src_label}")
            else:
                dst_label.write_text("")
                n_boxes = 0
        else:
            n_boxes, had_bad = copy_target_labels(src_label or Path("/__missing__"),
                                                  dst_label, relabel_fish_class)
            bad_labels += int(had_bad)
        split_image_counts[split] += 1
        split_positive_images[split] += int(n_boxes > 0)
        split_negative_images[split] += int(n_boxes == 0)
        source_counts[(split, source)] += 1
        label_counts[(split, source)] += n_boxes
        manifest.append({
            "image": f"images/{split}/{dst_name}",
            "label": f"labels/{split}/{Path(dst_name).stem}.txt",
            "split": split,
            "source": source,
            "licence": license_name,
            "original_image": str(src_image),
            "target_boxes": n_boxes,
            "target_fish_present": bool(n_boxes),
            "group": group_key(src_image.name),
        })
        return dst_image, dst_label, n_boxes

    # Preserve the existing v2 train/validation/test examples and annotations.
    for split in ("train", "val", "test"):
        for image_path in sorted((base / "images" / split).iterdir()):
            if not image_path.is_file() or image_path.suffix.lower() not in IMAGE_SUFFIXES:
                continue
            label_path = base / "labels" / split / (image_path.stem + ".txt")
            if not label_path.is_file():
                raise FileNotFoundError(f"Missing base YOLO label; refusing to infer a negative: {label_path}")
            add_record(image_path, label_path,
                       split, "existing_v2_" + split, "per_v2_manifest.csv",
                       relabel_fish_class=None)

    # Re-use the original 454 labelled aquarium images, now group-split after
    # the pre-v3 v2 baseline was recorded. This provides real non-target negatives.
    exam_image_by_file = {r["file"]: r for r in exam_rows}
    train_negative_pairs = []
    for row in exam_rows:
        orig_name = Path(row["orig_path"]).name
        key = group_key(orig_name)
        split = group_split[key]
        image_path = base / "exam" / "images" / row["file"]
        label_path = base / "exam" / "labels" / (Path(row["file"]).stem + ".txt")
        if not label_path.is_file():
            raise FileNotFoundError(f"Missing aquarium exam label; refusing to infer a negative: {label_path}")
        _, label_dst, n_boxes = add_record(
            image_path, label_path, split,
            "existing_aquarium_exam_group_split", "CC BY 4.0 (Roboflow 100)",
            relabel_fish_class=None, prefix="exam_qlnqy_")
        if split == "train" and n_boxes == 0:
            train_negative_pairs.append((image_path, label_dst))

    # Add only the 184 genuinely new HF images; exclude all 454 duplicate exam
    # images. Any shared MOV sequence follows the exam group's split assignment.
    for name, (hf_split, image_path, label_path) in sorted(hf_unique.items()):
        split = unique_split[name]
        add_record(image_path, label_path, split, "aquarium_qlnqy_unique",
                   HF_LICENSE + " (Hugging Face mirror; cite Roboflow 100)",
                   relabel_fish_class=fish_class, prefix="aqqlnqy_")

    if bad_labels:
        raise ValueError(f"Found {bad_labels} HF label files with malformed/out-of-range fish boxes; inspect before training")

    # Oversample only verified negative-only exam images in TRAIN. The validation
    # and test partitions stay un-oversampled and group-disjoint.
    factor = max(1, args.negative_oversample_factor)
    oversampled = 0
    for image_path, label_dst in train_negative_pairs:
        for repeat in range(1, factor):
            dst_name = f"negdup{repeat}_" + image_path.name
            safe_link(image_path, out / "images" / "train" / dst_name)
            (out / "labels" / "train" / (Path(dst_name).stem + ".txt")).write_text("")
            split_image_counts["train"] += 1
            split_negative_images["train"] += 1
            source_counts[("train", "aquarium_negative_oversample")] += 1
            manifest.append({
                "image": f"images/train/{dst_name}",
                "label": f"labels/train/{Path(dst_name).stem}.txt",
                "split": "train",
                "source": "aquarium_negative_oversample",
                "licence": "same as source image; duplicate used only for sampling weight",
                "original_image": str(image_path),
                "target_boxes": 0,
                "target_fish_present": False,
                "group": group_key(image_path.name),
            })
            oversampled += 1

    data_yaml = {
        "path": str(out),
        "train": "images/train",
        "val": "images/val",
        "test": "images/test",
        "names": {0: "fish"},
    }
    (out / "data.yaml").write_text(yaml.safe_dump(data_yaml, sort_keys=False))
    with (out / "manifest.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(manifest[0].keys()))
        writer.writeheader()
        writer.writerows(manifest)

    report = {
        "dataset": "Sundu v3 single-class fish detection",
        "seed": args.seed,
        "negative_oversample_factor": factor,
        "negative_oversampled_copies": oversampled,
        "hf_dataset": HF_SOURCE,
        "hf_license": HF_LICENSE,
        "hf_source_url": SOURCE_URL,
        "hf_total_images": len(hf_images),
        "hf_exact_filename_overlap_with_existing_exam": len(matched_exam),
        "hf_unique_additional_images": len(hf_unique),
        "hf_fish_class_id": fish_class,
        "hf_class_names": names,
        "exam_groups": len(exam_groups),
        "exam_group_split_counts": dict(Counter(group_split.values())),
        "images_per_split_including_negative_oversampling": dict(split_image_counts),
        "positive_images_per_split": dict(split_positive_images),
        "negative_images_per_split": dict(split_negative_images),
        "target_boxes_per_split_source": {f"{s}:{src}": n for (s, src), n in label_counts.items()},
        "source_images_per_split": {f"{s}:{src}": n for (s, src), n in source_counts.items()},
        "malformed_or_invalid_hf_label_files": bad_labels,
        "split_policy": "existing v2 splits preserved; 454 aquarium exam images re-split by normalized MOV frame group after v2 baseline; unique HF images added without exact filename duplicates; only train negatives oversampled",
        "warning": "V3 validation/test use only group-held-out subsets of the former 454-image exam after its v2 baseline. Do not report the full 454-image exam as an independent v3 test after any of its groups entered training.",
    }
    (out / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True))
    print(json.dumps(report, indent=2))
    print("DATASET_READY", out)
    print("SYMLINKED_IMAGES_ONLY; ORIGINAL_V2_INPUTS_UNCHANGED")


if __name__ == "__main__":
    main()
