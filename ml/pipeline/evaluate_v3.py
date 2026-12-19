#!/usr/bin/env python3
"""Evaluate a trained Sundu single-class fish detector.

Threshold selection is performed on validation images only. The group-held-out
test split is evaluated once at the chosen threshold and is never used to tune it.
The script reports both object-level mAP and image-level false alarms on
negative-only aquarium images.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import yaml
from ultralytics import YOLO
from ultralytics.data.utils import img2label_paths


def read_image_list(data_yaml: Path, split: str) -> list[str]:
    cfg = yaml.safe_load(data_yaml.read_text())
    entry = cfg.get(split)
    if not entry:
        raise ValueError(f"No {split!r} split in {data_yaml}")
    p = Path(entry)
    if not p.is_absolute():
        p = Path(cfg.get("path", data_yaml.parent)) / p
    if p.is_file() and p.suffix.lower() == ".txt":
        paths = [line.strip() for line in p.read_text().splitlines() if line.strip()]
    elif p.is_dir():
        paths = [str(x) for x in sorted(p.glob("*")) if x.is_file()]
    else:
        raise FileNotFoundError(f"Cannot resolve {split} data entry: {p}")
    if not paths:
        raise ValueError(f"Split {split} is empty")
    return paths


def get_labels(paths: list[str]) -> tuple[list[bool], list[int]]:
    label_paths = img2label_paths(paths)
    positive, box_counts = [], []
    missing = []
    for image_path, label_path in zip(paths, label_paths):
        p = Path(label_path)
        if not p.is_file():
            missing.append((image_path, str(p)))
            continue
        lines = [line.strip() for line in p.read_text(errors="replace").splitlines() if line.strip()]
        for line in lines:
            parts = line.split()
            if len(parts) != 5 or parts[0] != "0":
                raise ValueError(f"Invalid Sundu single-class label in {p}: {line}")
        box_counts.append(len(lines))
        positive.append(bool(lines))
    if missing:
        raise FileNotFoundError(f"{len(missing)} label files are missing; sample: {missing[:3]}")
    return positive, box_counts


def predict_max_conf(model: YOLO, paths: list[str], imgsz: int, batch: int,
                     device: str, workers: int) -> list[float]:
    scores = []
    results = model.predict(
        source=paths,
        imgsz=imgsz,
        batch=batch,
        device=device,
        workers=workers,
        conf=0.001,
        iou=0.60,
        max_det=300,
        stream=True,
        save=False,
        verbose=False,
    )
    for result in results:
        if result.boxes is None or len(result.boxes) == 0:
            scores.append(0.0)
        else:
            scores.append(float(result.boxes.conf.max().item()))
    if len(scores) != len(paths):
        raise RuntimeError(f"Prediction count mismatch: {len(scores)} != {len(paths)}")
    return scores


def image_metrics(positive: list[bool], max_conf: list[float], threshold: float) -> dict:
    tp = fp = tn = fn = 0
    for is_positive, score in zip(positive, max_conf):
        predicted_positive = score >= threshold
        if is_positive and predicted_positive:
            tp += 1
        elif is_positive:
            fn += 1
        elif predicted_positive:
            fp += 1
        else:
            tn += 1
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    negative_total = fp + tn
    return {
        "threshold": round(float(threshold), 4),
        "positive_images": tp + fn,
        "negative_only_images": negative_total,
        "true_positive_images": tp,
        "false_negative_images": fn,
        "false_positive_images": fp,
        "true_negative_images": tn,
        "positive_image_detection_rate": recall,
        "negative_only_image_false_alarm_rate": fp / negative_total if negative_total else 0.0,
        "image_precision": precision,
        "image_f1": f1,
    }


def validate_box_metrics(model: YOLO, data: Path, split: str, imgsz: int,
                         batch: int, device: str, workers: int) -> dict:
    metrics = model.val(
        data=str(data),
        split=split,
        imgsz=imgsz,
        batch=batch,
        device=device,
        workers=workers,
        conf=0.001,
        iou=0.60,
        plots=False,
        save_json=False,
        verbose=False,
    )
    box = metrics.box
    return {
        "precision": float(box.mp),
        "recall": float(box.mr),
        "map50": float(box.map50),
        "map50_95": float(box.map),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("evaluation_v3"))
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--device", default="0")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-negative-fpr", type=float, default=0.05)
    args = parser.parse_args()

    if not args.weights.is_file() or not args.data.is_file():
        raise FileNotFoundError(f"Missing weights/data: {args.weights} / {args.data}")
    args.output.mkdir(parents=True, exist_ok=True)

    model = YOLO(str(args.weights), task="detect")
    if model.names != {0: "fish"}:
        raise ValueError(f"Expected one class {{0: 'fish'}}, got {model.names}")

    val_paths = read_image_list(args.data, "val")
    val_positive, val_box_counts = get_labels(val_paths)
    val_scores = predict_max_conf(model, val_paths, args.imgsz, args.batch, args.device, args.workers)
    thresholds = [round(x / 100, 2) for x in range(5, 96, 5)]
    sweep = [image_metrics(val_positive, val_scores, t) for t in thresholds]
    eligible = [m for m in sweep if m["negative_only_image_false_alarm_rate"] <= args.max_negative_fpr]
    selected = dict(
        max(eligible, key=lambda x: (x["image_f1"], x["positive_image_detection_rate"], x["threshold"]))
        if eligible else
        max(sweep, key=lambda x: (x["image_f1"], -x["negative_only_image_false_alarm_rate"], x["positive_image_detection_rate"]))
    )
    selected["meets_max_negative_fpr_target"] = bool(eligible)
    selected["max_negative_fpr_target"] = args.max_negative_fpr

    test_paths = read_image_list(args.data, "test")
    test_positive, test_box_counts = get_labels(test_paths)
    test_scores = predict_max_conf(model, test_paths, args.imgsz, args.batch, args.device, args.workers)
    test_image_metrics = image_metrics(test_positive, test_scores, selected["threshold"])

    # Object-level metrics are computed separately and are not used to choose
    # the image-level operating threshold.
    val_box_metrics = validate_box_metrics(model, args.data, "val", args.imgsz, args.batch, args.device, args.workers)
    test_box_metrics = validate_box_metrics(model, args.data, "test", args.imgsz, args.batch, args.device, args.workers)

    report = {
        "weights": str(args.weights),
        "data": str(args.data),
        "class_names": model.names,
        "validation": {
            "images": len(val_paths),
            "positive_images": sum(val_positive),
            "negative_only_images": len(val_positive) - sum(val_positive),
            "boxes": sum(val_box_counts),
            "box_metrics": val_box_metrics,
            "image_threshold_sweep": sweep,
            "selected_operating_point": selected,
        },
        "test": {
            "images": len(test_paths),
            "positive_images": sum(test_positive),
            "negative_only_images": len(test_positive) - sum(test_positive),
            "boxes": sum(test_box_counts),
            "box_metrics": test_box_metrics,
            "image_metrics_at_validation_selected_threshold": test_image_metrics,
        },
        "selection_policy": "Threshold chosen using validation image-level F1 subject to the configured maximum negative-only image false-alarm rate when feasible. Test set is evaluated once at that threshold and is not used for tuning.",
    }
    (args.output / "metrics_v3.json").write_text(json.dumps(report, indent=2, sort_keys=True))
    with (args.output / "validation_threshold_sweep.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(sweep[0].keys()))
        writer.writeheader()
        writer.writerows(sweep)
    print(json.dumps(report, indent=2))
    print("EVALUATION_SAVED", args.output)


if __name__ == "__main__":
    main()
