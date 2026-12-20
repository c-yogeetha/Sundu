"""
Sundu reference ONNX fish detector (the code the website worker should use).

Depends ONLY on: numpy, opencv-python-headless, onnxruntime  (no torch, no ultralytics).

    det = OnnxFishDetector("best.onnx", conf=0.30, iou=0.6)
    boxes = det.detect(bgr_frame)          # numpy array (N, 5): x1, y1, x2, y2, score  in ORIGINAL pixel coordinates

Handles the two export layouts the Ultralytics single-class models produce:
  * (1, 5, N)   : cx, cy, w, h, score per anchor  -> confidence filter + NMS done here
  * (1, N, 6)   : x1, y1, x2, y2, score, class    -> already NMS-free ("end-to-end"); only the confidence filter is applied
Pre-processing matches Ultralytics' "letterbox": resize keeping aspect ratio, pad with grey 114 (centred), BGR->RGB, /255.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort


def letterbox(img: np.ndarray, size: int, color: int = 114):
    h, w = img.shape[:2]
    r = min(size / h, size / w)
    new_w, new_h = int(round(w * r)), int(round(h * r))
    if (new_w, new_h) != (w, h):
        img = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
    dw, dh = (size - new_w) / 2, (size - new_h) / 2
    top, bottom = int(round(dh - 0.1)), int(round(dh + 0.1))
    left, right = int(round(dw - 0.1)), int(round(dw + 0.1))
    img = cv2.copyMakeBorder(img, top, bottom, left, right, cv2.BORDER_CONSTANT, value=(color, color, color))
    return img, r, left, top


def nms(boxes: np.ndarray, scores: np.ndarray, iou_thr: float) -> np.ndarray:
    """Plain greedy NMS. boxes: (N,4) x1,y1,x2,y2. Returns kept indices, best score first."""
    if len(boxes) == 0:
        return np.zeros((0,), dtype=int)
    x1, y1, x2, y2 = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
    areas = np.maximum(0.0, x2 - x1) * np.maximum(0.0, y2 - y1)
    order = scores.argsort()[::-1]
    keep = []
    while order.size:
        i = order[0]
        keep.append(i)
        if order.size == 1:
            break
        rest = order[1:]
        xx1 = np.maximum(x1[i], x1[rest]); yy1 = np.maximum(y1[i], y1[rest])
        xx2 = np.minimum(x2[i], x2[rest]); yy2 = np.minimum(y2[i], y2[rest])
        inter = np.maximum(0.0, xx2 - xx1) * np.maximum(0.0, yy2 - yy1)
        iou = inter / (areas[i] + areas[rest] - inter + 1e-9)
        order = rest[iou <= iou_thr]
    return np.array(keep, dtype=int)


class OnnxFishDetector:
    def __init__(self, model_path: str | Path, conf: float = 0.30, iou: float = 0.6, max_det: int = 300,
                 threads: int | None = None):
        self.conf, self.iou, self.max_det = float(conf), float(iou), int(max_det)
        so = ort.SessionOptions()
        if threads:
            so.intra_op_num_threads = int(threads)
            so.inter_op_num_threads = int(threads)
        so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        self.session = ort.InferenceSession(str(model_path), sess_options=so, providers=["CPUExecutionProvider"])
        inp = self.session.get_inputs()[0]
        self.input_name = inp.name
        shape = inp.shape
        if len(shape) != 4 or not all(isinstance(d, int) for d in shape[1:]) or shape[2] != shape[3]:
            raise ValueError(f"Unsupported ONNX input shape {shape}; expected a static (1,3,S,S) model")
        self.size = int(shape[2])
        self.output_name = self.session.get_outputs()[0].name

    def detect(self, bgr: np.ndarray) -> np.ndarray:
        if bgr is None or bgr.ndim != 3 or bgr.shape[2] != 3:
            raise ValueError("detect() needs a BGR image of shape (H, W, 3)")
        h0, w0 = bgr.shape[:2]
        img, r, left, top = letterbox(bgr, self.size)
        x = img[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255.0
        out = self.session.run([self.output_name], {self.input_name: np.ascontiguousarray(x)})[0]
        pred = np.asarray(out)[0]
        if pred.ndim != 2:
            raise ValueError(f"Unexpected ONNX output shape {out.shape}")
        if pred.shape[0] in (5, 6) and pred.shape[1] > 6:          # (5, N) raw layout
            p = pred.T
            boxes = np.stack([p[:, 0] - p[:, 2] / 2, p[:, 1] - p[:, 3] / 2, p[:, 0] + p[:, 2] / 2, p[:, 1] + p[:, 3] / 2], 1)
            scores = p[:, 4]
            m = scores >= self.conf
            boxes, scores = boxes[m], scores[m]
            keep = nms(boxes, scores, self.iou)[: self.max_det]
        elif pred.shape[1] == 6:                                      # (N, 6) end-to-end layout
            scores = pred[:, 4]
            m = scores >= self.conf
            boxes, scores = pred[m, :4], scores[m]
            keep = np.argsort(-scores)[: self.max_det]
        else:
            raise ValueError(f"Unexpected ONNX output shape {out.shape}")
        boxes, scores = boxes[keep], scores[keep]
        if len(boxes) == 0:
            return np.zeros((0, 5), dtype=np.float32)
        boxes = boxes.astype(np.float64)
        boxes[:, [0, 2]] = (boxes[:, [0, 2]] - left) / r
        boxes[:, [1, 3]] = (boxes[:, [1, 3]] - top) / r
        boxes[:, [0, 2]] = boxes[:, [0, 2]].clip(0, w0)
        boxes[:, [1, 3]] = boxes[:, [1, 3]].clip(0, h0)
        return np.concatenate([boxes, scores[:, None]], 1).astype(np.float32)
