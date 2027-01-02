from __future__ import annotations

import ctypes
import gc
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

if TYPE_CHECKING:
    from onnx_detector import OnnxFishDetector

_CV2 = None


def _get_cv2():
    """Import OpenCV only when a job reaches frame decoding, not while the worker idles."""
    global _CV2
    if _CV2 is None:
        import cv2
        # Keep OpenCV from creating an oversized native worker pool on the 0.1-CPU service.
        cv2.setNumThreads(1)
        _CV2 = cv2
    return _CV2

MODEL_VERSION = os.getenv("SUNDU_MODEL_VERSION", "sundu-yolo11n-v3")
try:
    ONNX_THREADS = max(1, min(4, int(os.getenv("SUNDU_ONNX_THREADS", "1"))))
except ValueError:
    ONNX_THREADS = 1
DEFAULT_SAMPLE_FPS = 8.0
DEFAULT_CONFIDENCE = 0.50
DEFAULT_IOU = 0.60
DEFAULT_MAX_DETECTIONS_PER_FRAME = 50
_CACHED_DETECTOR: OnnxFishDetector | None = None
_CACHED_DETECTOR_KEY: tuple[str, float, float] | None = None


def _get_detector(model_path: str | Path, confidence: float, iou: float) -> OnnxFishDetector:
    global _CACHED_DETECTOR, _CACHED_DETECTOR_KEY
    key = (str(Path(model_path).resolve()), float(confidence), float(iou))
    if _CACHED_DETECTOR is None or _CACHED_DETECTOR_KEY != key:
        # ONNX Runtime, NumPy and OpenCV are loaded only after the FFmpeg
        # downscale subprocess has exited, reducing the transcode memory peak.
        from onnx_detector import OnnxFishDetector
        _CACHED_DETECTOR = OnnxFishDetector(key[0], conf=confidence, iou=iou, max_det=DEFAULT_MAX_DETECTIONS_PER_FRAME, threads=ONNX_THREADS)
        _CACHED_DETECTOR_KEY = key
    return _CACHED_DETECTOR


def _trim_process_memory() -> None:
    """Return free glibc arenas to the OS when this Linux worker is memory constrained."""
    try:
        trim = ctypes.CDLL("libc.so.6").malloc_trim
        trim.argtypes = [ctypes.c_size_t]
        trim.restype = ctypes.c_int
        trim(0)
    except (AttributeError, OSError):
        # Non-glibc runtimes simply rely on normal allocator reclamation.
        pass


def release_cached_detector() -> None:
    """Drop ONNX Runtime's native session and return freed memory after each video."""
    global _CACHED_DETECTOR, _CACHED_DETECTOR_KEY
    _CACHED_DETECTOR = None
    _CACHED_DETECTOR_KEY = None
    gc.collect()
    _trim_process_memory()


def _open_video_capture(path: Path):
    """Limit FFmpeg decoder threads to avoid per-thread 4K frame buffers."""
    cv2 = _get_cv2()
    thread_property = getattr(cv2, "CAP_PROP_N_THREADS", None)
    if thread_property is not None:
        try:
            capture = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [thread_property, 1])
            if capture.isOpened():
                return capture
            capture.release()
        except (TypeError, cv2.error):
            # Older OpenCV builds and test doubles may not support open-time parameters.
            pass
    return cv2.VideoCapture(str(path))


def analyse_video_detections(
    video_path: str | Path,
    *,
    view_type: str,
    duration_hint: float | None = None,
    original_fps: float | None = None,
    model_path: str | Path | None = None,
    confidence: float = DEFAULT_CONFIDENCE,
    iou: float = DEFAULT_IOU,
    sample_fps: float = DEFAULT_SAMPLE_FPS,
    detector: OnnxFishDetector | None = None,
    coordinate_scale_x: float = 1.0,
    coordinate_scale_y: float = 1.0,
    on_progress: Callable[[int], None] | None = None,
) -> dict[str, Any]:
    """Run the Sundu ONNX detector on sampled video frames without inventing tracks.

    The result intentionally contains fish=[] and frame-scoped detections. A
    stable fish identity only becomes available after ByteTrack is integrated.
    """
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must be between 0 and 1")
    if not 0.0 < iou < 1.0:
        raise ValueError("iou must be between 0 and 1")
    if sample_fps <= 0:
        raise ValueError("sample_fps must be positive")
    if coordinate_scale_x <= 0 or coordinate_scale_y <= 0:
        raise ValueError("coordinate scales must be positive")

    path = Path(video_path)
    if not path.is_file() or path.stat().st_size <= 0:
        raise FileNotFoundError(f"Video file is missing or empty: {path}")

    # Decode and infer only after the caller has finished memory-heavy preprocessing.
    cv2 = _get_cv2()
    model = detector
    if model is None:
        if model_path is None:
            raise ValueError("model_path is required when no detector instance is supplied")
        model = _get_detector(model_path, confidence, iou)

    cap = _open_video_capture(path)
    if not cap.isOpened():
        cap.release()
        raise ValueError("Uploaded video could not be decoded by OpenCV")

    prepared_fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    frame_count_hint = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    if prepared_fps <= 0 or prepared_fps > 240:
        prepared_fps = 0.0

    # Frame decoding and timestamp calculations use the prepared clip's actual FPS.
    effective_fps = prepared_fps
    if effective_fps == 0 and frame_count_hint > 0 and duration_hint and duration_hint > 0:
        estimated_fps = frame_count_hint / float(duration_hint)
        effective_fps = estimated_fps if 0.5 <= estimated_fps <= 240 else 30.0
    if effective_fps == 0:
        effective_fps = 30.0

    # Report original media metadata, not the downsampled FFmpeg copy's FPS.
    reported_source_fps = prepared_fps if original_fps is None else float(original_fps)
    if reported_source_fps < 0.5 or reported_source_fps > 240:
        reported_source_fps = 0.0

    stride = max(1, round(effective_fps / sample_fps))
    actual_sample_fps = effective_fps / stride
    sampled_frames = 0
    frames_with_detections = 0
    total_detections = 0
    peak_boxes_per_frame = 0
    confidence_sum = 0.0
    detection_frames: list[dict[str, Any]] = []
    frame_index = 0
    duration = (
        frame_count_hint / prepared_fps
        if frame_count_hint > 0 and prepared_fps > 0
        else float(duration_hint or 0.0)
    )

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break

            if frame_index % stride == 0:
                boxes = model.detect(frame)
                if len(boxes) and (coordinate_scale_x != 1.0 or coordinate_scale_y != 1.0):
                    # Restore original-video pixel coordinates for the browser SVG overlay.
                    boxes = boxes.copy()
                    boxes[:, [0, 2]] *= coordinate_scale_x
                    boxes[:, [1, 3]] *= coordinate_scale_y
                sampled_frames += 1
                count = int(len(boxes))
                if count:
                    frames_with_detections += 1
                    total_detections += count
                    peak_boxes_per_frame = max(peak_boxes_per_frame, count)
                    confidence_sum += float(boxes[:, 4].sum())
                    time_sec = frame_index / effective_fps
                    source_frame_index = (
                        int(math.floor(time_sec * reported_source_fps + 0.5))
                        if reported_source_fps > 0
                        else frame_index
                    )
                    detection_frames.append({
                        "frameIndex": source_frame_index,
                        "timeSec": round(time_sec, 3),
                        "detectionCount": count,
                        "boxes": [
                            {
                                "x1": round(float(row[0]), 2),
                                "y1": round(float(row[1]), 2),
                                "x2": round(float(row[2]), 2),
                                "y2": round(float(row[3]), 2),
                                "confidence": round(float(row[4]), 4),
                            }
                            for row in boxes
                        ],
                    })

            frame_index += 1
            if on_progress and frame_index % max(1, stride * 30) == 0:
                if frame_count_hint > 0:
                    progress = min(90, 45 + int(45 * frame_index / frame_count_hint))
                    on_progress(progress)
    finally:
        cap.release()

    if frame_index == 0 or sampled_frames == 0:
        raise ValueError("Uploaded video contains no decodable frames")

    if duration <= 0:
        duration = frame_index / effective_fps

    average_confidence = confidence_sum / total_detections if total_detections else None
    mean_boxes_per_frame = total_detections / sampled_frames if sampled_frames else 0.0
    warnings = [
        "Object detection only: detections are frame-scoped and are not linked to stable fish identities.",
        "ByteTrack, behaviour metrics and care suggestions are not enabled in this result.",
        "Detection confidence is not a stress score or a veterinary assessment.",
    ]
    if not reported_source_fps:
        warnings.append("Source FPS metadata was unavailable; reported frame timestamps use an estimated sampling rate.")
    if not total_detections:
        warnings.append("No target-fish detections were produced at the configured confidence threshold.")

    return {
        "mode": "DETECTOR_ONLY",
        "modelVersion": MODEL_VERSION,
        "durationSec": round(float(duration), 3) if duration > 0 else None,
        "fps": round(reported_source_fps, 3) if reported_source_fps > 0 else None,
        "viewType": str(view_type),
        "fish": [],
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "detectionSummary": {
            "sampledFrames": sampled_frames,
            "framesWithDetections": frames_with_detections,
            "totalBoxes": total_detections,
            "peakBoxesPerFrame": peak_boxes_per_frame,
            "meanBoxesPerSampledFrame": round(mean_boxes_per_frame, 4),
            "meanDetectionConfidence": round(average_confidence, 4) if average_confidence is not None else None,
            "sampleFps": round(actual_sample_fps, 3) if actual_sample_fps else None,
            "sourceFpsAvailable": bool(reported_source_fps > 0),
            "confidenceThreshold": confidence,
            "iouThreshold": iou,
            "maxDetectionsPerFrame": DEFAULT_MAX_DETECTIONS_PER_FRAME,
        },
        "detectionFrames": detection_frames,
        "warnings": warnings,
    }
