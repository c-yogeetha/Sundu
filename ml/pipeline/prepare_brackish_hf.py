#!/usr/bin/env python3
"""Convert moondream/brackish_underwater HF dataset into YOLO fish-only labels.

Published data schema: image + objects[{name, boxes:[[x1,y1,x2,y2], ...]}].
Fish and small_fish are target class 0. Crab, jellyfish, shrimp and starfish
boxes are removed but their images remain, providing explicitly labelled hard
negative context. Source train/valid/test split names are preserved.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

from datasets import load_dataset

REPO_ID = "moondream/brackish_underwater"
LICENSE = "CC BY 4.0"
SPLIT_MAP = {"train": "train", "valid": "val", "validation": "val", "test": "test"}
TARGET_NAMES = {"fish", "small_fish", "small fish"}


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def get_boxes(objects):
    """Support the documented list form and common dict-of-arrays variants."""
    if objects is None:
        return []
    normalized = []
    if isinstance(objects, dict):
        names = objects.get("name") or objects.get("names") or objects.get("category")
        boxes = objects.get("boxes") or objects.get("bbox") or objects.get("bboxes")
        if names is None or boxes is None:
            raise ValueError(f"Unknown objects dictionary schema: {list(objects.keys())}")
        if isinstance(names, str):
            names = [names]
        if boxes and len(boxes) == 4 and all(isinstance(x, (int, float)) for x in boxes):
            boxes = [boxes]
        for name, item_boxes in zip(names, boxes):
            if len(item_boxes) == 4 and isinstance(item_boxes[0], (int, float)):
                item_boxes = [item_boxes]
            for box in item_boxes:
                normalized.append((str(name), box))
        return normalized
    if isinstance(objects, list):
        for item in objects:
            if not isinstance(item, dict):
                raise ValueError(f"Unsupported object item: {type(item).__name__}")
            name = item.get("name", item.get("category", item.get("label")))
            boxes = item.get("boxes", item.get("bbox", item.get("box")))
            if name is None or boxes is None:
                raise ValueError(f"Object is missing name/boxes: {item.keys()}")
            if len(boxes) == 4 and isinstance(boxes[0], (int, float)):
                boxes = [boxes]
            for box in boxes:
                normalized.append((str(name), box))
        return normalized
    raise ValueError(f"Unknown objects feature: {type(objects).__name__}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("/kaggle/temp/brackish_yolo"))
    parser.add_argument("--max-per-split", type=int, default=0,
                        help="0 uses every row; set only for a quick smoke run.")
    parser.add_argument("--seed", type=int, default=20261226)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    print(f"Loading {REPO_ID}", flush=True)
    dataset = load_dataset(REPO_ID)
    report = {"dataset": REPO_ID, "license": LICENSE, "splits": {}, "target_classes": sorted(TARGET_NAMES)}
    seen_hashes = {}
    manifest = []

    for source_split, rows in dataset.items():
        if source_split not in SPLIT_MAP:
            print(f"Skipping unsupported split {source_split}", flush=True)
            continue
        split = SPLIT_MAP[source_split]
        image_dir = args.out / "images" / split
        label_dir = args.out / "labels" / split
        image_dir.mkdir(parents=True, exist_ok=True)
        label_dir.mkdir(parents=True, exist_ok=True)
        limit = min(len(rows), args.max_per_split) if args.max_per_split > 0 else len(rows)
        positive = negative = fish_boxes = nonfish_boxes = duplicates = 0

        for index in range(limit):
            item = rows[index]
            image = item["image"]
            if image is None:
                raise ValueError(f"Missing image at {source_split}[{index}]")
            if hasattr(image, "save"):
                from io import BytesIO
                buf = BytesIO()
                image.save(buf, format="JPEG", quality=95)
                image_bytes = buf.getvalue()
                image_copy = image.copy()
            else:
                raise ValueError(f"Unexpected image type: {type(image).__name__}; expected decoded PIL image")
            digest = sha256_bytes(image_bytes)
            if digest in seen_hashes:
                duplicates += 1
                continue
            seen_hashes[digest] = split

            width, height = image_copy.size
            label_rows = []
            for name, box in get_boxes(item.get("objects")):
                if name.strip().lower() not in TARGET_NAMES:
                    nonfish_boxes += 1
                    continue
                if len(box) != 4:
                    raise ValueError(f"Invalid box at {source_split}[{index}]: {box}")
                x1, y1, x2, y2 = [float(x) for x in box]
                # Dataset card documents normalized XYXY coordinates.
                if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
                    raise ValueError(f"Out-of-range normalized box at {source_split}[{index}]: {box}")
                xc, yc = (x1 + x2) / 2, (y1 + y2) / 2
                bw, bh = x2 - x1, y2 - y1
                label_rows.append(f"0 {xc:.7f} {yc:.7f} {bw:.7f} {bh:.7f}")

            filename = f"brackish_{index:06d}_{digest[:12]}.jpg"
            image_path = image_dir / filename
            label_path = label_dir / f"{Path(filename).stem}.txt"
            image_path.write_bytes(image_bytes)
            label_path.write_text("\n".join(label_rows) + ("\n" if label_rows else ""))
            positive += int(bool(label_rows))
            negative += int(not label_rows)
            fish_boxes += len(label_rows)
            manifest.append({
                "image": str(image_path), "label": str(label_path), "split": split,
                "source": REPO_ID, "license": LICENSE, "sha256": digest,
                "fish_boxes": len(label_rows), "fish_present": bool(label_rows),
            })

        report["splits"][split] = {
            "input_rows": limit, "unique_images_written": positive + negative,
            "positive_images": positive, "negative_images": negative,
            "fish_boxes": fish_boxes, "nonfish_annotations_removed": nonfish_boxes,
            "exact_duplicates_skipped": duplicates,
        }
        print(f"BRACKISH_SPLIT {split}: {report['splits'][split]}", flush=True)

    for split in ("train", "val", "test"):
        image_paths = sorted((args.out / "images" / split).glob("*.jpg"))
        if not image_paths:
            raise ValueError(f"Empty split: {split}")
        (args.out / f"{split}.txt").write_text("\n".join(str(p.resolve()) for p in image_paths) + "\n")
    cfg = {
        "path": str(args.out),
        "train": str(args.out / "train.txt"),
        "val": str(args.out / "val.txt"),
        "test": str(args.out / "test.txt"),
        "names": {0: "fish"},
    }
    import yaml
    (args.out / "data.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    with (args.out / "manifest.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(manifest[0].keys()))
        writer.writeheader()
        writer.writerows(manifest)
    report["total_unique_images"] = len(manifest)
    (args.out / "report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    print(f"BRACKISH_YOLO_READY {args.out}", flush=True)


if __name__ == "__main__":
    main()
