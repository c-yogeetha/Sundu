#!/usr/bin/env python3
"""Run a real-video detection + optional ByteTrack benchmark and render MP4 overlays.

Expected layout:
  --video-dir /path/to/videos
    positive/*.mp4  # fish present
    negative/*.mp4  # verified fish-free
    *.mp4            # unknown label

This is a clip-level diagnostic, not a substitute for box-level labelled metrics.
"""
from __future__ import annotations

import argparse
import csv
import json
import time
from pathlib import Path

import cv2
from ultralytics import YOLO

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm"}


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--weights", type=Path, required=True)
    p.add_argument("--video-dir", type=Path, required=True)
    p.add_argument("--output", type=Path, default=Path("/kaggle/working/sundu_v4_video_benchmark"))
    p.add_argument("--imgsz", type=int, default=896)
    p.add_argument("--conf", type=float, default=0.35)
    p.add_argument("--iou", type=float, default=0.60)
    p.add_argument("--device", default="0")
    p.add_argument("--tracker", default="bytetrack.yaml",
                   help="Ultralytics tracker config; pass 'none' for detector-only.")
    p.add_argument("--vid-stride", type=int, default=1)
    p.add_argument("--max-det", type=int, default=300)
    return p.parse_args()


def main():
    args = parse_args()
    if not args.weights.is_file():
        raise FileNotFoundError(args.weights)
    if not args.video_dir.is_dir():
        raise FileNotFoundError(args.video_dir)
    videos = sorted(p for p in args.video_dir.rglob("*") if p.is_file() and p.suffix.lower() in VIDEO_EXTS)
    if not videos:
        raise ValueError(f"No videos found under {args.video_dir}")

    args.output.mkdir(parents=True, exist_ok=True)
    model = YOLO(str(args.weights), task="detect")
    rows = []

    for video in videos:
        rel = video.relative_to(args.video_dir)
        parent = rel.parts[0].lower() if len(rel.parts) > 1 else ""
        ground_truth = "positive" if parent in {"positive", "fish", "fish-positive"} else (
            "negative" if parent in {"negative", "no-fish", "no_fish"} else "unknown")
        cap = cv2.VideoCapture(str(video))
        if not cap.isOpened():
            raise ValueError(f"Cannot open video: {video}")
        source_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        width, height = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        cap.release()

        writer = None
        frame_count = frames_with = total_boxes = total_tracks = 0
        confidence_values = []
        unique_track_ids = set()
        start = time.perf_counter()
        track = args.tracker.strip().lower() != "none"
        predictor = (
            model.track(source=str(video), stream=True, persist=True, tracker=args.tracker,
                        imgsz=args.imgsz, conf=args.conf, iou=args.iou, max_det=args.max_det,
                        device=args.device, vid_stride=args.vid_stride, verbose=False)
            if track else
            model.predict(source=str(video), stream=True, imgsz=args.imgsz, conf=args.conf,
                          iou=args.iou, max_det=args.max_det, device=args.device,
                          vid_stride=args.vid_stride, verbose=False)
        )
        output_path = args.output / f"{video.stem}_{'bytetrack' if track else 'detect'}.mp4"

        for result in predictor:
            frame_count += 1
            boxes = result.boxes
            n = len(boxes) if boxes is not None else 0
            if n:
                frames_with += 1
                total_boxes += n
                confidence_values.extend(float(x) for x in boxes.conf.cpu().tolist())
                if track and boxes.id is not None:
                    unique_track_ids.update(int(x) for x in boxes.id.cpu().tolist())
            annotated = result.plot()
            if writer is None:
                h, w = annotated.shape[:2]
                writer = cv2.VideoWriter(str(output_path), cv2.VideoWriter_fourcc(*"mp4v"),
                                         max(1.0, source_fps / max(1, args.vid_stride)), (w, h))
            writer.write(annotated)
        if writer is not None:
            writer.release()

        elapsed = time.perf_counter() - start
        rows.append({
            "video": str(rel),
            "ground_truth": ground_truth,
            "frames_processed": frame_count,
            "frames_with_detections": frames_with,
            "frame_detection_rate": frames_with / frame_count if frame_count else 0.0,
            "total_boxes": total_boxes,
            "unique_track_ids": len(unique_track_ids),
            "mean_confidence": sum(confidence_values) / len(confidence_values) if confidence_values else None,
            "elapsed_seconds": elapsed,
            "processed_fps": frame_count / elapsed if elapsed else None,
            "output_video": str(output_path),
            "tracker": args.tracker if track else "none",
        })
        print("VIDEO_BENCHMARK", json.dumps(rows[-1]), flush=True)

    if rows:
        with (args.output / "video_benchmark.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        (args.output / "video_benchmark.json").write_text(json.dumps(rows, indent=2))
    print(f"VIDEO_BENCHMARK_COMPLETE {args.output}", flush=True)


if __name__ == "__main__":
    main()
