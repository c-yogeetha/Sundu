#!/usr/bin/env python3
"""Minimal CPU smoke test for the packaged Sundu ONNX detector."""
from __future__ import annotations
import argparse
from pathlib import Path
import numpy as np
from onnx_detector import OnnxFishDetector

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, default=Path(__file__).resolve().parents[1] / "best.onnx")
    parser.add_argument("--conf", type=float, default=0.30)
    args = parser.parse_args()
    detector = OnnxFishDetector(args.model, conf=args.conf, iou=0.60)
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    detections = detector.detect(frame)
    if detections.ndim != 2 or detections.shape[1] != 5:
        raise RuntimeError(f"Unexpected detector output shape: {detections.shape}")
    print(f"ONNX CPU session loaded; input={detector.size}x{detector.size}; detections={detections.shape}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
