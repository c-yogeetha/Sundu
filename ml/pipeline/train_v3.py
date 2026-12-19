#!/usr/bin/env python3
"""Reproducible Sundu YOLO11n v3 fine-tuning entry point.

Run in the prepared Kaggle session:
python ml/pipeline/train_v3.py \
  --data /kaggle/temp/sundu_v3_dataset/data.yaml \
  --weights /kaggle/temp/sundu-v2-best.pt \
  --run-dir /kaggle/working/sundu_v3_runs \
  --recovery-dir /kaggle/working/sundu_v3_recovery

This script never edits v2 inputs or artifacts.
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
from ultralytics import YOLO


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, required=True, help="Single-class YOLO data.yaml")
    parser.add_argument("--weights", type=Path, required=True, help="Verified starting best.pt")
    parser.add_argument("--run-dir", type=Path, default=Path("/kaggle/working/sundu_v3_runs"))
    parser.add_argument("--recovery-dir", type=Path, default=Path("/kaggle/working/sundu_v3_recovery"))
    parser.add_argument("--name", default="yolo11n_aquarium_hardneg_40e")
    parser.add_argument("--epochs", type=int, default=40)
    parser.add_argument("--patience", type=int, default=10)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--device", default="0")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--save-period", type=int, default=5)
    parser.add_argument("--seed", type=int, default=20261219)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not args.data.is_file() or not args.weights.is_file():
        raise FileNotFoundError(f"Missing data or weights: {args.data} / {args.weights}")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is not available; use the configured Kaggle GPU session.")
    args.run_dir.mkdir(parents=True, exist_ok=True)
    args.recovery_dir.mkdir(parents=True, exist_ok=True)
    status_path = args.recovery_dir / "run_status.json"
    started = time.time()

    def write_status(**updates):
        state = {}
        if status_path.exists():
            try:
                state = json.loads(status_path.read_text())
            except Exception:
                pass
        state.update(updates)
        status_path.write_text(json.dumps(state, indent=2))

    write_status(
        phase="training",
        model="YOLO11n fine-tuned from supplied v2 checkpoint",
        data=str(args.data),
        weights=str(args.weights),
        weights_sha256=sha256(args.weights),
        epochs=args.epochs,
        patience=args.patience,
        imgsz=args.imgsz,
        batch=args.batch,
        device=torch.cuda.get_device_name(0),
        started_unix=started,
    )

    def save_recovery(trainer):
        epoch = int(getattr(trainer, "epoch", -1)) + 1
        if epoch < 1 or (epoch != 1 and epoch % 5 != 0):
            return
        copies = []
        for attr, prefix in (("last", "last"), ("best", "best")):
            try:
                source = Path(getattr(trainer, attr))
                if source.is_file():
                    target = args.recovery_dir / f"{prefix}_epoch_{epoch:03d}.pt"
                    shutil.copy2(source, target)
                    copies.append({"path": str(target), "bytes": target.stat().st_size})
            except Exception as exc:
                print("RECOVERY_COPY_WARNING", epoch, attr, repr(exc), flush=True)
        write_status(last_checkpoint_epoch=epoch, recovery_copies=copies, updated_unix=time.time())
        print("RECOVERY_CHECKPOINT", epoch, copies, flush=True)

    model = YOLO(str(args.weights), task="detect")
    model.add_callback("on_model_save", save_recovery)
    try:
        model.train(
            data=str(args.data),
            epochs=args.epochs,
            patience=args.patience,
            imgsz=args.imgsz,
            batch=args.batch,
            device=args.device,
            workers=args.workers,
            project=str(args.run_dir),
            name=args.name,
            exist_ok=True,
            pretrained=True,
            amp=True,
            cache=False,
            plots=True,
            val=True,
            save=True,
            save_period=args.save_period,
            seed=args.seed,
            deterministic=False,
            close_mosaic=8,
            fliplr=0.5,
            flipud=0.1,
            degrees=5.0,
            translate=0.1,
            scale=0.5,
            hsv_h=0.015,
            hsv_s=0.5,
            hsv_v=0.35,
            mosaic=0.7,
            mixup=0.0,
            optimizer="AdamW",
            lr0=0.001,
            lrf=0.01,
            warmup_epochs=2,
            cos_lr=True,
            plots=False,
            verbose=True,
        )
        run_dir = Path(model.trainer.save_dir)
        best = run_dir / "weights" / "best.pt"
        last = run_dir / "weights" / "last.pt"
        for source, name in ((best, "best_final.pt"), (last, "last_final.pt")):
            if source.is_file():
                shutil.copy2(source, args.recovery_dir / name)
        write_status(
            phase="training_complete",
            elapsed_minutes=round((time.time() - started) / 60, 2),
            run_dir=str(run_dir),
            best=str(best),
            last=str(last),
            best_sha256=sha256(best) if best.is_file() else None,
            completed_unix=time.time(),
        )
        print("TRAINING_COMPLETE", run_dir, flush=True)
    except Exception as exc:
        write_status(
            phase="training_failed",
            error=repr(exc),
            traceback=traceback.format_exc(),
            elapsed_minutes=round((time.time() - started) / 60, 2),
        )
        raise


if __name__ == "__main__":
    main()
