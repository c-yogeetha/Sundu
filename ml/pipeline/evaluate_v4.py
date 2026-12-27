#!/usr/bin/env python3
"""Evaluate Sundu V4 candidates with validation-only threshold selection."""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import time
from pathlib import Path

import yaml
from ultralytics import YOLO
from ultralytics.data.utils import img2label_paths


def read_image_list(data_yaml: Path, split: str) -> list[str]:
    cfg = yaml.safe_load(data_yaml.read_text())
    entry = cfg.get(split)
    if not entry:
        raise ValueError(f"Missing {split} split in {data_yaml}")
    path = Path(entry)
    if not path.is_absolute():
        path = Path(cfg.get("path", data_yaml.parent)) / path
    if path.is_file():
        paths = [line.strip() for line in path.read_text().splitlines() if line.strip()]
    elif path.is_dir():
        paths = [str(p) for p in sorted(path.rglob("*")) if p.is_file()]
    else:
        raise FileNotFoundError(path)
    if not paths:
        raise ValueError(f"Empty split: {split}")
    return paths


def ground_truth_presence(paths: list[str]) -> list[bool]:
    labels = img2label_paths(paths)
    result = []
    for image, label in zip(paths, labels):
        path = Path(label)
        if not path.is_file():
            raise FileNotFoundError(f"Missing label for {image}: {path}")
        rows = [x.strip() for x in path.read_text(errors="replace").splitlines() if x.strip()]
        result.append(bool(rows))
    return result


def predict_max_conf(model: YOLO, paths: list[str], imgsz: int, batch: int, device: str, workers: int) -> list[float]:
    scores = []
    results = model.predict(source=paths, imgsz=imgsz, batch=batch, device=device,
                            workers=workers, conf=0.001, iou=0.60, max_det=300,
                            stream=True, save=False, verbose=False)
    for result in results:
        if result.boxes is None or len(result.boxes) == 0:
            scores.append(0.0)
        else:
            scores.append(float(result.boxes.conf.max().item()))
    if len(scores) != len(paths):
        raise RuntimeError(f"Prediction count mismatch: {len(scores)} != {len(paths)}")
    return scores


def image_metrics(positive: list[bool], scores: list[float], threshold: float) -> dict:
    tp = fp = tn = fn = 0
    for is_positive, score in zip(positive, scores):
        predicted = score >= threshold
        if is_positive and predicted:
            tp += 1
        elif is_positive:
            fn += 1
        elif predicted:
            fp += 1
        else:
            tn += 1
    pos_total, neg_total = tp + fn, fp + tn
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / pos_total if pos_total else 0.0
    fpr = fp / neg_total if neg_total else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "threshold": round(threshold, 4),
        "positive_images": pos_total,
        "negative_images": neg_total,
        "detected_positive_images": tp,
        "missed_positive_images": fn,
        "false_positive_negative_images": fp,
        "correctly_rejected_negative_images": tn,
        "positive_image_recall": recall,
        "negative_image_false_alarm_rate": fpr,
        "image_precision": precision,
        "image_f1": f1,
    }


def box_metrics(model: YOLO, data_yaml: Path, split: str, imgsz: int, batch: int,
                device: str, workers: int) -> dict:
    metrics = model.val(data=str(data_yaml), split=split, imgsz=imgsz, batch=batch,
                        device=device, workers=workers, conf=0.001, iou=0.60,
                        plots=False, save_json=False, verbose=False)
    box = metrics.box
    return {
        "precision": float(box.mp),
        "recall": float(box.mr),
        "map50": float(box.map50),
        "map50_95": float(box.map),
    }


def cpu_benchmark(model: YOLO, paths: list[str], imgsz: int, limit: int) -> dict:
    sample = paths[:max(1, limit)]
    if not sample:
        return {"images": 0, "error": "No images supplied"}
    start = time.perf_counter()
    processed = 0
    for _ in model.predict(source=sample, imgsz=imgsz, device="cpu", conf=0.25,
                           iou=0.60, stream=True, save=False, verbose=False):
        processed += 1
    elapsed = time.perf_counter() - start
    return {
        "images": processed,
        "elapsed_seconds": round(elapsed, 3),
        "milliseconds_per_image": round(elapsed * 1000 / max(1, processed), 2),
        "images_per_second": round(processed / elapsed, 3) if elapsed > 0 else None,
        "note": "Includes CPU model loading/warm-up; use as a comparative, not absolute, benchmark.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--candidate", action="append", required=True,
                        help="Repeat: candidate-name=/path/to/best.pt")
    parser.add_argument("--output", type=Path, default=Path("/kaggle/working/sundu_v4_evaluation"))
    parser.add_argument("--imgsz", type=int, default=896)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--device", default="0")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-negative-fpr", type=float, default=0.05)
    parser.add_argument("--cpu-benchmark-images", type=int, default=40)
    args = parser.parse_args()

    if not args.data.is_file():
        raise FileNotFoundError(args.data)
    args.output.mkdir(parents=True, exist_ok=True)
    val_paths, test_paths = read_image_list(args.data, "val"), read_image_list(args.data, "test")
    val_positive, test_positive = ground_truth_presence(val_paths), ground_truth_presence(test_paths)
    all_results = []

    for item in args.candidate:
        if "=" not in item:
            raise ValueError(f"Candidate must be name=weights: {item}")
        name, raw_weights = item.split("=", 1)
        weights = Path(raw_weights)
        if not weights.is_file():
            raise FileNotFoundError(weights)
        print(f"EVALUATING {name}: {weights}", flush=True)
        model = YOLO(str(weights), task="detect")
        if model.names != {0: "fish"}:
            raise ValueError(f"{name} is not the required single-class fish detector: {model.names}")

        val_scores = predict_max_conf(model, val_paths, args.imgsz, args.batch, args.device, args.workers)
        thresholds = [round(x / 100, 2) for x in range(10, 96, 5)]
        sweep = [image_metrics(val_positive, val_scores, t) for t in thresholds]
        eligible = [m for m in sweep if m["negative_image_false_alarm_rate"] <= args.max_negative_fpr]
        selected = dict(
            max(eligible, key=lambda m: (m["image_f1"], m["positive_image_recall"], m["threshold"]))
            if eligible else
            max(sweep, key=lambda m: (m["image_f1"], -m["negative_image_false_alarm_rate"]))
        )
        selected["meets_negative_fpr_target"] = bool(eligible)
        selected["max_negative_fpr_target"] = args.max_negative_fpr

        val_boxes = box_metrics(model, args.data, "val", args.imgsz, args.batch, args.device, args.workers)
        test_scores = predict_max_conf(model, test_paths, args.imgsz, args.batch, args.device, args.workers)
        test_image = image_metrics(test_positive, test_scores, selected["threshold"])
        test_boxes = box_metrics(model, args.data, "test", args.imgsz, args.batch, args.device, args.workers)
        cpu_speed = cpu_benchmark(model, test_paths, args.imgsz, args.cpu_benchmark_images)

        validation_score = (
            val_boxes["map50_95"]
            + 0.25 * selected["positive_image_recall"]
            - 0.50 * selected["negative_image_false_alarm_rate"]
        )
        result = {
            "candidate": name,
            "weights": str(weights),
            "validation": {
                "box_metrics": val_boxes,
                "image_threshold_sweep": sweep,
                "selected_operating_point": selected,
            },
            "test": {
                "box_metrics": test_boxes,
                "image_metrics_at_validation_threshold": test_image,
            },
            "cpu_benchmark": cpu_speed,
            "validation_selection_score": validation_score,
            "selection_policy": "Candidates and confidence are ranked using validation only. Test metrics are measured once and never used to tune confidence or select the model.",
        }
        all_results.append(result)
        (args.output / f"{name}_metrics.json").write_text(json.dumps(result, indent=2))
        print("CANDIDATE_EVALUATED", json.dumps(result), flush=True)
        del model

    ranked = sorted(all_results, key=lambda x: x["validation_selection_score"], reverse=True)
    summary = {
        "model_selected_on_validation_only": ranked[0]["candidate"] if ranked else None,
        "candidates": ranked,
    }
    (args.output / "sundu_v4_candidate_comparison.json").write_text(json.dumps(summary, indent=2))
    print("V4_EVALUATION_COMPLETE", json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
