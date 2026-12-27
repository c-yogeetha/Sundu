#!/usr/bin/env python3
"""Extract verified fish-free video frames as YOLO background-only images.

Only pass videos that have been manually verified to contain no fish anywhere.
Video-level splits prevent neighbouring frames from leaking across train/val/test.
Every generated label is intentionally empty (no class-0 boxes).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
from pathlib import Path

import cv2
import yaml

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".avi"}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--video-dir", type=Path, required=True)
    p.add_argument("--out", type=Path, default=Path("/kaggle/temp/sundu_verified_negatives"))
    p.add_argument("--sample-fps", type=float, default=1.0)
    p.add_argument("--max-frames-per-video", type=int, default=120)
    p.add_argument("--seed", type=int, default=20261226)
    p.add_argument("--train", type=float, default=0.70)
    p.add_argument("--val", type=float, default=0.15)
    args = p.parse_args()

    if args.sample_fps <= 0 or args.max_frames_per_video < 1:
        raise ValueError("sample-fps and max-frames-per-video must be positive")
    if args.train <= 0 or args.val <= 0 or args.train + args.val >= 1:
        raise ValueError("train/val ratios must be positive and leave a positive test ratio")
    videos = sorted(x for x in args.video_dir.rglob("*") if x.is_file() and x.suffix.lower() in VIDEO_EXTS)
    if len(videos) < 3:
        raise ValueError(f"Need at least 3 distinct verified no-fish videos for video-level splits; found {len(videos)}")

    rng = random.Random(args.seed)
    rng.shuffle(videos)
    n = len(videos)
    n_train = max(1, int(round(n * args.train)))
    n_val = max(1, int(round(n * args.val)))
    if n_train + n_val >= n:
        n_train, n_val = n - 2, 1
    assignments = {}
    for i, video in enumerate(videos):
        assignments[video] = "train" if i < n_train else ("val" if i < n_train + n_val else "test")

    for split in ("train", "val", "test"):
        (args.out / "images" / split).mkdir(parents=True, exist_ok=True)
        (args.out / "labels" / split).mkdir(parents=True, exist_ok=True)

    seen = set()
    rows = []
    split_counts = {s: {"videos": 0, "frames": 0} for s in ("train", "val", "test")}
    for video in sorted(videos):
        split = assignments[video]
        cap = cv2.VideoCapture(str(video))
        if not cap.isOpened():
            raise ValueError(f"Cannot open verified negative video: {video}")
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        duration = frame_count / fps if frame_count > 0 else 0.0
        frame_step = max(1, int(round(fps / args.sample_fps)))
        frame_index = 0
        saved = 0
        split_counts[split]["videos"] += 1

        while saved < args.max_frames_per_video:
            ok, frame = cap.read()
            if not ok:
                break
            if frame_index % frame_step == 0:
                ok_encode, encoded = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
                if not ok_encode:
                    raise RuntimeError(f"Could not encode {video} frame {frame_index}")
                image_bytes = encoded.tobytes()
                digest = sha256(image_bytes)
                if digest not in seen:
                    seen.add(digest)
                    filename = f"{video.stem[:50]}_{frame_index:08d}_{digest[:10]}.jpg"
                    image_path = args.out / "images" / split / filename
                    label_path = args.out / "labels" / split / f"{Path(filename).stem}.txt"
                    image_path.write_bytes(image_bytes)
                    label_path.write_text("")
                    rows.append({
                        "image": str(image_path), "label": str(label_path), "split": split,
                        "video": str(video), "frame_index": frame_index,
                        "sha256": digest, "fish_boxes": 0, "fish_present": False,
                        "label_policy": "verified fish-free source video",
                    })
                    saved += 1
                    split_counts[split]["frames"] += 1
            frame_index += 1
        cap.release()
        print(f"NEGATIVE_VIDEO {video.name}: split={split}, sampled={saved}, duration={duration:.2f}s", flush=True)
        if saved == 0:
            raise ValueError(f"No frames sampled from {video}")

    for split in ("train", "val", "test"):
        images = sorted((args.out / "images" / split).glob("*.jpg"))
        if not images:
            raise ValueError(f"Video-level assignment produced an empty {split} split")
        (args.out / f"{split}.txt").write_text("\n".join(str(x.resolve()) for x in images) + "\n")

    cfg = {"path": str(args.out), "train": str(args.out / "train.txt"),
           "val": str(args.out / "val.txt"), "test": str(args.out / "test.txt"),
           "names": {0: "fish"}}
    (args.out / "data.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    with (args.out / "manifest.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    report = {
        "source_folder": str(args.video_dir),
        "verified_fish_free_by_user": True,
        "split_policy": "whole video files assigned to one split before frame sampling",
        "sample_fps": args.sample_fps,
        "max_frames_per_video": args.max_frames_per_video,
        "seed": args.seed,
        "videos_total": n,
        "frames_total": len(rows),
        "splits": split_counts,
        "warning": "Do not use this generator on unverified or fish-containing video. Empty labels for a frame containing any fish would create a false-negative training annotation.",
    }
    (args.out / "report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    print(f"VERIFIED_NEGATIVES_READY {args.out}", flush=True)


if __name__ == "__main__":
    main()
