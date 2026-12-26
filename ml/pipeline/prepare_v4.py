#!/usr/bin/env python3
"""Build a deduplicated, single-class fish dataset from one or more YOLO exports.

Each source must provide train/val/test splits and paired YOLO label files.
Fish species classes are collapsed into class 0 ("fish"). Non-fish objects are
left unlabelled as hard-negative context. Source-supplied split boundaries are
preserved, and exact duplicate image bytes are assigned to only one split.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import yaml

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
SPLITS = ("train", "val", "test")
SPLIT_PRIORITY = {"train": 0, "val": 1, "test": 2}

FISH_ALIASES = {
    "fish", "goldfish", "gold fish", "betta", "koi", "guppy", "gourami",
    "corydoras", "tetra", "neon tetra", "glofish tetra", "platy", "pleco",
    "zebrafish", "zebra danio", "tiger barb", "angelfish", "angel fish",
    "clownfish", "clown fish", "blue tang", "yellow tang", "butterflyfish",
    "butterfly fish", "morish idol", "moorish idol", "damselfish",
    "three striped damselfish", "yellow cichlid", "ribboned sweetlips",
    "arowana", "catfish", "tilapia", "carp", "salmon", "trout", "herring",
    "sardine", "mackerel", "tuna", "snapper", "grouper", "cod", "bass",
    "perch", "pufferfish", "puffer fish", "surgeonfish", "wrasse",
    "parrotfish", "parrot fish", "triggerfish", "trigger fish", "swordtail",
    "molly", "rasbora", "danio", "barb", "loach", "oscar", "discus",
    "chichlid", "cichlid", "freshwater fish", "marine fish", "small fish",
}

def norm_name(value: Any) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[_-]+", " ", str(value).strip().lower()))

def is_fish_class(value: Any) -> bool:
    name = norm_name(value)
    compact = re.sub(r"[^a-z0-9]", "", name)
    if name in FISH_ALIASES or compact in {re.sub(r"[^a-z0-9]", "", x) for x in FISH_ALIASES}:
        return True
    # Common species suffix/prefix spellings from community exports.
    if "fish" in compact and not any(x in compact for x in ("jellyfish", "starfish", "cuttlefish")):
        return True
    if compact.startswith("goldfish") or compact.endswith("goldfish"):
        return True
    return False

def names_map(value: Any) -> dict[int, str]:
    if isinstance(value, dict):
        return {int(k): str(v) for k, v in value.items()}
    if isinstance(value, list):
        return {i: str(v) for i, v in enumerate(value)}
    raise ValueError(f"Unsupported class-name mapping: {type(value).__name__}")

def resolve_data_yaml(source_path: Path) -> Path:
    if source_path.is_file() and source_path.name.lower().endswith((".yaml", ".yml")):
        return source_path.resolve()
    candidates = [source_path / "data.yaml", source_path / "dataset.yaml"]
    candidates.extend(sorted(source_path.glob("**/data.yaml")))
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    raise FileNotFoundError(f"No data.yaml/dataset.yaml found under {source_path}")

def resolve_images(data_cfg: dict[str, Any], yaml_path: Path, split: str) -> list[Path]:
    # Roboflow exports conventionally call validation split "valid"; accept
    # all common aliases while normalizing the output to val.
    aliases = {
        "train": ("train", "training"),
        "val": ("val", "valid", "validation"),
        "test": ("test", "testing"),
    }
    entry = next((data_cfg.get(key) for key in aliases[split] if data_cfg.get(key)), None)
    if not entry:
        raise ValueError(f"Source {yaml_path} has no {split!r} split (accepted: {aliases[split]})")
    root = Path(data_cfg.get("path", yaml_path.parent))
    if not root.is_absolute():
        root = (yaml_path.parent / root).resolve()
    entries = entry if isinstance(entry, list) else [entry]
    images: list[Path] = []
    for raw in entries:
        path = Path(raw)
        if not path.is_absolute():
            path = root / path
        if path.is_file() and path.suffix.lower() == ".txt":
            listed = [line.strip() for line in path.read_text().splitlines() if line.strip()]
            for item in listed:
                image_path = Path(item)
                if not image_path.is_absolute():
                    image_path = (path.parent / image_path).resolve()
                if image_path.suffix.lower() in IMAGE_SUFFIXES:
                    images.append(image_path)
        elif path.is_dir():
            images.extend(p.resolve() for p in path.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES)
        elif path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES:
            images.append(path.resolve())
        else:
            raise FileNotFoundError(f"Cannot resolve {split} image entry: {path}")
    # Deterministic unique list.
    return sorted(set(images))

def label_path_for(image_path: Path) -> Path:
    parts = list(image_path.parts)
    candidates = []
    for i in range(len(parts) - 1, -1, -1):
        if parts[i].lower() == "images":
            replaced = parts.copy()
            replaced[i] = "labels"
            candidate = Path(*replaced).with_suffix(".txt")
            candidates.append(candidate)
    candidates.append(image_path.with_suffix(".txt"))
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"Missing YOLO label for image: {image_path}")

def parse_yolo_label(path: Path, names: dict[int, str]) -> tuple[list[tuple[float, float, float, float]], int]:
    kept: list[tuple[float, float, float, float]] = []
    dropped = 0
    for line_no, raw in enumerate(path.read_text(errors="replace").splitlines(), start=1):
        parts = raw.strip().split()
        if not parts:
            continue
        try:
            class_id = int(float(parts[0]))
            values = [float(x) for x in parts[1:]]
        except ValueError as exc:
            raise ValueError(f"Non-numeric label at {path}:{line_no}") from exc
        if class_id not in names:
            raise ValueError(f"Unknown class id {class_id} at {path}:{line_no}")
        if not is_fish_class(names[class_id]):
            dropped += 1
            continue
        if len(values) == 4:
            xc, yc, width, height = values
            if not all(math.isfinite(x) for x in values) or width <= 0 or height <= 0:
                raise ValueError(f"Invalid box at {path}:{line_no}")
            x1, y1 = xc - width / 2, yc - height / 2
            x2, y2 = xc + width / 2, yc + height / 2
        elif len(values) >= 6 and len(values) % 2 == 0:
            # YOLO segmentation polygon: convert visible polygon extent to a box.
            xs, ys = values[0::2], values[1::2]
            if not all(math.isfinite(x) for x in values):
                raise ValueError(f"Invalid polygon at {path}:{line_no}")
            x1, y1, x2, y2 = min(xs), min(ys), max(xs), max(ys)
        else:
            raise ValueError(f"Unsupported YOLO row at {path}:{line_no}: {raw}")
        if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
            raise ValueError(f"Box outside normalized image bounds at {path}:{line_no}")
        kept.append((x1, y1, x2, y2))
    return kept, dropped

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

def parse_source(value: str) -> tuple[str, Path, str]:
    # name=path|license-description; use a neutral source id if provenance omitted.
    if "=" not in value:
        raise argparse.ArgumentTypeError("Source must be name=path or name=path|license")
    name, rest = value.split("=", 1)
    path_text, sep, license_text = rest.partition("|")
    if not name.strip() or not path_text.strip():
        raise argparse.ArgumentTypeError("Source name and path must be non-empty")
    return name.strip(), Path(path_text).expanduser(), license_text.strip() if sep else "UNRECORDED - verify before release"

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", action="append", type=parse_source, required=True,
                        help="Repeat: name=/kaggle/input/dataset|license/source note")
    parser.add_argument("--out", type=Path, default=Path("/kaggle/temp/sundu_v4_dataset"))
    parser.add_argument("--seed", type=int, default=20261226)
    args = parser.parse_args()

    if args.out.exists():
        shutil.rmtree(args.out)
    for split in SPLITS:
        (args.out / "images" / split).mkdir(parents=True, exist_ok=True)
        (args.out / "labels" / split).mkdir(parents=True, exist_ok=True)

    entries: list[dict[str, Any]] = []
    sources_report = []
    for source_name, source_root, source_license in args.source:
        yaml_path = resolve_data_yaml(source_root)
        cfg = yaml.safe_load(yaml_path.read_text())
        names = names_map(cfg.get("names"))
        fish_ids = sorted(class_id for class_id, name in names.items() if is_fish_class(name))
        if not fish_ids:
            raise ValueError(f"Source {source_name!r} has no recognized fish classes. Class names: {names}")
        source_counts = Counter()
        dropped_nonfish = 0
        for split in SPLITS:
            images = resolve_images(cfg, yaml_path, split)
            if not images:
                raise ValueError(f"Source {source_name!r} has an empty {split} split")
            for image_path in images:
                if not image_path.is_file() or image_path.stat().st_size == 0:
                    raise FileNotFoundError(f"Missing or empty image: {image_path}")
                label_path = label_path_for(image_path)
                boxes, dropped = parse_yolo_label(label_path, names)
                dropped_nonfish += dropped
                entries.append({
                    "source": source_name,
                    "license": source_license,
                    "source_yaml": str(yaml_path),
                    "source_split": split,
                    "split": split,
                    "image": image_path,
                    "boxes": boxes,
                    "sha256": sha256_file(image_path),
                })
                source_counts[split] += 1
        sources_report.append({
            "name": source_name,
            "yaml": str(yaml_path),
            "license_note": source_license,
            "class_names": names,
            "fish_class_ids": fish_ids,
            "images_by_source_split": dict(source_counts),
            "non_fish_annotations_removed": dropped_nonfish,
        })

    # Exact duplicate images must not cross train/validation/test. Prefer the
    # most isolated split (test > val > train) and merge any fish annotations.
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for entry in entries:
        grouped[entry["sha256"]].append(entry)
    unique_entries = []
    duplicate_groups = 0
    for digest, group in grouped.items():
        splits_present = {e["split"] for e in group}
        if len(splits_present) > 1:
            duplicate_groups += 1
        chosen_split = max(splits_present, key=lambda s: SPLIT_PRIORITY[s])
        chosen = dict(max(group, key=lambda e: (SPLIT_PRIORITY[e["split"]], e["source"])))
        chosen["split"] = chosen_split
        merged_boxes = []
        for e in group:
            merged_boxes.extend(e["boxes"])
        # Remove effectively identical duplicate annotations using IoU.
        deduped = []
        for box in merged_boxes:
            x1, y1, x2, y2 = box
            duplicate = False
            for prior in deduped:
                px1, py1, px2, py2 = prior
                ix = max(0.0, min(x2, px2) - max(x1, px1))
                iy = max(0.0, min(y2, py2) - max(y1, py1))
                inter = ix * iy
                area_a = (x2 - x1) * (y2 - y1)
                area_b = (px2 - px1) * (py2 - py1)
                union = area_a + area_b - inter
                if union > 0 and inter / union >= 0.98:
                    duplicate = True
                    break
            if not duplicate:
                deduped.append(box)
        chosen["boxes"] = deduped
        unique_entries.append(chosen)

    counts = {split: Counter() for split in SPLITS}
    manifest_path = args.out / "manifest.csv"
    with manifest_path.open("w", newline="", encoding="utf-8") as output:
        fields = ["image", "label", "split", "source", "license_note", "sha256", "fish_boxes", "fish_present"]
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        for index, entry in enumerate(sorted(unique_entries, key=lambda e: (e["split"], e["sha256"]))):
            split = entry["split"]
            source_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", entry["source"])
            filename = f"{source_name}_{entry['sha256'][:16]}{entry['image'].suffix.lower()}"
            image_dest = args.out / "images" / split / filename
            label_dest = args.out / "labels" / split / (Path(filename).stem + ".txt")
            image_dest.symlink_to(entry["image"].resolve())
            lines = [
                "0 " + " ".join(f"{v:.7f}" for v in (
                    (b[0] + b[2]) / 2, (b[1] + b[3]) / 2, b[2] - b[0], b[3] - b[1]
                ))
                for b in entry["boxes"]
            ]
            label_dest.write_text("\n".join(lines) + ("\n" if lines else ""))
            counts[split]["images"] += 1
            counts[split]["positive_images"] += int(bool(entry["boxes"]))
            counts[split]["negative_images"] += int(not entry["boxes"])
            counts[split]["boxes"] += len(entry["boxes"])
            writer.writerow({
                "image": str(image_dest),
                "label": str(label_dest),
                "split": split,
                "source": entry["source"],
                "license_note": entry["license"],
                "sha256": entry["sha256"],
                "fish_boxes": len(entry["boxes"]),
                "fish_present": bool(entry["boxes"]),
            })

    for split in SPLITS:
        list_path = args.out / f"{split}.txt"
        files = sorted((args.out / "images" / split).glob("*"))
        list_path.write_text("\n".join(str(p.resolve()) for p in files) + ("\n" if files else ""))
        if not files:
            raise ValueError(f"Output split {split} is empty")

    data_yaml = {
        "path": str(args.out),
        "train": str(args.out / "train.txt"),
        "val": str(args.out / "val.txt"),
        "test": str(args.out / "test.txt"),
        "names": {0: "fish"},
    }
    (args.out / "data.yaml").write_text(yaml.safe_dump(data_yaml, sort_keys=False))
    report = {
        "dataset": "Sundu V4 single-class fish detector",
        "seed": args.seed,
        "sources": sources_report,
        "exact_duplicate_image_groups": duplicate_groups,
        "total_input_images": len(entries),
        "unique_output_images": len(unique_entries),
        "splits": {s: dict(counts[s]) for s in SPLITS},
        "negative_images_are_retained": True,
        "non_fish_annotations_are_not_fish_targets": True,
        "warnings": [
            "Exact-byte duplicates are removed across splits; near-duplicates/video-sequence leakage need source-level review.",
            "A negative image is valid only when every fish in that image is annotated or the image is truly fish-free.",
            "Inspect class mapping and random label overlays before training; unknown fish class names must be added explicitly.",
            "Do not include final demonstration videos in training or validation if they are reserved as held-out release tests.",
        ],
    }
    (args.out / "report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    print(f"V4_DATASET_READY {args.out}")

if __name__ == "__main__":
    main()
