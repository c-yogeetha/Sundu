#!/usr/bin/env python3
"""Train comparable Sundu V4 fish-detector candidates on a Kaggle GPU.

Examples:
  python train_v4.py --data /kaggle/temp/sundu_v4_dataset/data.yaml \
    --candidate v3=/kaggle/input/sundu-v3-best/best.pt \
    --candidate yolo11s=yolo11s.pt \
    --run-dir /kaggle/working/sundu_v4_runs \
    --recovery-dir /kaggle/working/sundu_v4_recovery

The script never replaces the deployed model. It produces separately named
candidate checkpoints and ONNX exports for independent evaluation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import time
import traceback
from pathlib import Path

import torch
import yaml
from ultralytics import YOLO


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_candidate(value: str) -> tuple[str, str]:
    if "=" not in value:
        raise argparse.ArgumentTypeError("Candidate must be name=weights.pt")
    name, weights = value.split("=", 1)
    if not name.strip() or not weights.strip():
        raise argparse.ArgumentTypeError("Candidate name and weights must be non-empty")
    return name.strip(), weights.strip()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--candidate", type=parse_candidate, action="append", required=True)
    parser.add_argument("--run-dir", type=Path, default=Path("/kaggle/working/sundu_v4_runs"))
    parser.add_argument("--recovery-dir", type=Path, default=Path("/kaggle/working/sundu_v4_recovery"))
    parser.add_argument("--epochs", type=int, default=80)
    parser.add_argument("--patience", type=int, default=15)
    parser.add_argument("--imgsz", type=int, default=896)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--device", default="0")
    parser.add_argument("--save-period", type=int, default=5)
    parser.add_argument("--seed", type=int, default=20261226)
    parser.add_argument("--resume-last", action="store_true",
                        help="Resume each candidate from recovery/<name>/last.pt when present.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not args.data.is_file():
        raise FileNotFoundError(f"Missing data YAML: {args.data}")
    cfg = yaml.safe_load(args.data.read_text())
    if cfg.get("names") not in ({0: "fish"}, ["fish"]):
        raise ValueError(f"Expected one target class named fish, got {cfg.get('names')}")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is not available; enable a Kaggle GPU accelerator before training.")

    args.run_dir.mkdir(parents=True, exist_ok=True)
    args.recovery_dir.mkdir(parents=True, exist_ok=True)
    device_name = torch.cuda.get_device_name(0)
    overall_start = time.time()
    results = []

    for candidate_name, weights_value in args.candidate:
        candidate_recovery = args.recovery_dir / candidate_name
        candidate_recovery.mkdir(parents=True, exist_ok=True)
        candidate_run = args.run_dir / candidate_name
        last_checkpoint = candidate_recovery / "last.pt"
        weights_path = Path(weights_value)
        if weights_path.is_file():
            weights_source = str(weights_path.resolve())
        else:
            # Ultralytics pretrained model aliases (for example yolo11s.pt).
            if "/" in weights_value or "\\" in weights_value:
                raise FileNotFoundError(f"Candidate weights not found: {weights_value}")
            weights_source = weights_value

        resume_existing = args.resume_last and last_checkpoint.is_file()
        if resume_existing:
            weights_source = str(last_checkpoint)
            print(f"RESUMING {candidate_name} FROM {last_checkpoint}", flush=True)

        status_path = candidate_recovery / "run_status.json"
        started = time.time()

        def write_status(**updates):
            status = {}
            if status_path.exists():
                try:
                    status = json.loads(status_path.read_text())
                except Exception:
                    pass
            status.update(updates)
            status_path.write_text(json.dumps(status, indent=2))

        write_status(
            phase="training",
            candidate=candidate_name,
            initial_weights=weights_source,
            initial_weights_sha256=sha256(Path(weights_source)) if Path(weights_source).is_file() else None,
            epochs=args.epochs,
            patience=args.patience,
            imgsz=args.imgsz,
            batch=args.batch,
            device=device_name,
            started_unix=started,
        )

        model = YOLO(weights_source, task="detect")

        def save_recovery(trainer):
            epoch = int(getattr(trainer, "epoch", -1)) + 1
            if epoch < 1:
                return
            # Keep a rolling latest recovery checkpoint every epoch. The model's
            # own periodic checkpoints remain available in its run directory.
            try:
                for attr, filename in (("last", "last.pt"), ("best", "best.pt")):
                    source = Path(getattr(trainer, attr))
                    if source.is_file():
                        target = candidate_recovery / filename
                        temporary = target.with_suffix(".tmp")
                        shutil.copy2(source, temporary)
                        temporary.replace(target)
                write_status(last_completed_epoch=epoch, updated_unix=time.time())
            except Exception as exc:
                print(f"RECOVERY_COPY_WARNING {candidate_name} epoch={epoch}: {exc!r}", flush=True)

        model.add_callback("on_model_save", save_recovery)
        try:
            if resume_existing:
                model.train(resume=True)
            else:
                model.train(
                    data=str(args.data),
                    epochs=args.epochs,
                    patience=args.patience,
                    imgsz=args.imgsz,
                    batch=args.batch,
                    device=args.device,
                    workers=args.workers,
                    project=str(args.run_dir),
                    name=candidate_name,
                    exist_ok=True,
                    pretrained=True,
                    amp=True,
                    cache=False,
                    val=True,
                    save=True,
                    save_period=args.save_period,
                    seed=args.seed,
                    deterministic=False,
                    close_mosaic=12,
                    fliplr=0.5,
                    flipud=0.10,
                    degrees=5.0,
                    translate=0.10,
                    scale=0.45,
                    shear=1.0,
                    hsv_h=0.015,
                    hsv_s=0.55,
                    hsv_v=0.35,
                    mosaic=0.70,
                    mixup=0.05,
                    copy_paste=0.05,
                    multi_scale=0.20,
                    optimizer="AdamW",
                    lr0=0.001,
                    lrf=0.01,
                    warmup_epochs=3,
                    cos_lr=True,
                    plots=True,
                    verbose=True,
                )
            run_dir = Path(model.trainer.save_dir)
            best = run_dir / "weights" / "best.pt"
            last = run_dir / "weights" / "last.pt"
            if not best.is_file():
                raise FileNotFoundError(f"Training completed without best checkpoint: {best}")
            for source, filename in ((best, "best_final.pt"), (last, "last_final.pt")):
                if source.is_file():
                    shutil.copy2(source, candidate_recovery / filename)

            # Export on the Kaggle GPU, but keep the .pt checkpoints authoritative.
            export_path = model.export(format="onnx", imgsz=args.imgsz, opset=17,
                                       simplify=True, dynamic=False, half=False)
            exported = Path(export_path)
            final_onnx = candidate_recovery / "best.onnx"
            shutil.copy2(exported, final_onnx)
            summary = {
                "candidate": candidate_name,
                "run_dir": str(run_dir),
                "best_pt": str(candidate_recovery / "best_final.pt"),
                "last_pt": str(candidate_recovery / "last_final.pt"),
                "best_onnx": str(final_onnx),
                "best_pt_sha256": sha256(candidate_recovery / "best_final.pt"),
                "best_onnx_sha256": sha256(final_onnx),
                "elapsed_minutes": round((time.time() - started) / 60, 2),
                "phase": "training_and_export_complete",
            }
            write_status(**summary, completed_unix=time.time())
            results.append(summary)
            print("CANDIDATE_COMPLETE", json.dumps(summary), flush=True)
        except Exception as exc:
            write_status(
                phase="training_failed",
                error=repr(exc),
                traceback=traceback.format_exc(),
                elapsed_minutes=round((time.time() - started) / 60, 2),
            )
            raise
        finally:
            del model
            if torch.cuda.is_available():
                torch.cuda.empty_cache()

    overall = {
        "phase": "all_candidates_complete",
        "device": device_name,
        "total_elapsed_minutes": round((time.time() - overall_start) / 60, 2),
        "candidates": results,
    }
    (args.recovery_dir / "training_summary.json").write_text(json.dumps(overall, indent=2))
    print("V4_TRAINING_COMPLETE", json.dumps(overall, indent=2), flush=True)


if __name__ == "__main__":
    main()
