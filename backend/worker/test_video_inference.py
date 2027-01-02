from __future__ import annotations

import cv2
import numpy as np
import pytest

import video_inference


class FakeCapture:
    def __init__(self, _path, fps=30.0, frame_count=60):
        self.fps = fps
        self.frame_count = frame_count
        self.read_count = 0
        self.released = False

    def isOpened(self):
        return True

    def get(self, prop):
        if prop == cv2.CAP_PROP_FPS:
            return self.fps
        if prop == cv2.CAP_PROP_FRAME_COUNT:
            return self.frame_count
        return 0

    def read(self):
        if self.read_count >= self.frame_count:
            return False, None
        self.read_count += 1
        return True, np.zeros((32, 32, 3), dtype=np.uint8)

    def release(self):
        self.released = True


class FakeDetector:
    def __init__(self):
        self.calls = 0

    def detect(self, frame):
        self.calls += 1
        if self.calls % 2:
            return np.asarray([[2.0, 3.0, 18.0, 19.0, 0.82]], dtype=np.float32)
        return np.zeros((0, 5), dtype=np.float32)


def test_detector_uses_configured_onnx_thread_count(monkeypatch, tmp_path):
    import sys
    from types import ModuleType

    captured = {}

    class FakeOnnxFishDetector:
        def __init__(self, model_path, **kwargs):
            captured["model_path"] = model_path
            captured.update(kwargs)

    fake_module = ModuleType("onnx_detector")
    fake_module.OnnxFishDetector = FakeOnnxFishDetector
    monkeypatch.setitem(sys.modules, "onnx_detector", fake_module)
    monkeypatch.setattr(video_inference, "ONNX_THREADS", 2)
    monkeypatch.setattr(video_inference, "_CACHED_DETECTOR", None)
    monkeypatch.setattr(video_inference, "_CACHED_DETECTOR_KEY", None)

    detector = video_inference._get_detector(tmp_path / "best.onnx", 0.5, 0.6)

    assert isinstance(detector, FakeOnnxFishDetector)
    assert captured["threads"] == 2
    assert captured["max_det"] == video_inference.DEFAULT_MAX_DETECTIONS_PER_FRAME


def test_video_inference_samples_frames_and_returns_detection_only_result(monkeypatch, tmp_path):
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"fake-container")
    capture = FakeCapture(clip)
    monkeypatch.setattr(cv2, "VideoCapture", lambda _: capture)
    detector = FakeDetector()

    result = video_inference.analyse_video_detections(
        clip,
        view_type="side",
        duration_hint=2.0,
        sample_fps=10.0,
        detector=detector,
    )

    assert result["mode"] == "DETECTOR_ONLY"
    assert result["fish"] == []
    assert result["fps"] == 30.0
    assert result["durationSec"] == 2.0
    assert result["detectionSummary"]["sampledFrames"] == 20
    assert result["detectionSummary"]["framesWithDetections"] == 10
    assert result["detectionSummary"]["totalBoxes"] == 10
    assert result["detectionSummary"]["peakBoxesPerFrame"] == 1
    assert len(result["detectionFrames"]) == 10
    assert result["detectionFrames"][0]["boxes"][0]["confidence"] == 0.82
    assert "generatedAt" in result
    assert any("not linked to stable fish identities" in warning for warning in result["warnings"])
    assert capture.released



def test_video_inference_keeps_original_fps_and_source_frame_indices(monkeypatch, tmp_path):
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"fake-container")
    # FFmpeg has already reduced this copy from 30 FPS to the 8 FPS detector rate.
    capture = FakeCapture(clip, fps=8.0, frame_count=8)
    monkeypatch.setattr(cv2, "VideoCapture", lambda _: capture)

    result = video_inference.analyse_video_detections(
        clip,
        view_type="side",
        duration_hint=1.0,
        sample_fps=8.0,
        original_fps=30.0,
        detector=FakeDetector(),
    )

    assert result["fps"] == 30.0
    assert result["detectionSummary"]["sourceFpsAvailable"] is True
    assert result["detectionSummary"]["sampleFps"] == 8.0
    assert [frame["frameIndex"] for frame in result["detectionFrames"]] == [0, 8, 15, 23]
    assert [frame["timeSec"] for frame in result["detectionFrames"]] == [0.0, 0.25, 0.5, 0.75]


def test_video_inference_marks_missing_original_fps_as_unavailable(monkeypatch, tmp_path):
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"fake-container")
    capture = FakeCapture(clip, fps=8.0, frame_count=8)
    monkeypatch.setattr(cv2, "VideoCapture", lambda _: capture)

    result = video_inference.analyse_video_detections(
        clip,
        view_type="side",
        sample_fps=8.0,
        original_fps=0.0,
        detector=FakeDetector(),
    )

    assert result["fps"] is None
    assert result["detectionSummary"]["sourceFpsAvailable"] is False
    assert any("FPS metadata was unavailable" in warning for warning in result["warnings"])


def test_video_inference_scales_boxes_back_to_original_video_coordinates(monkeypatch, tmp_path):
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"fake-container")
    capture = FakeCapture(clip, fps=30.0, frame_count=2)
    monkeypatch.setattr(cv2, "VideoCapture", lambda *_args: capture)

    result = video_inference.analyse_video_detections(
        clip,
        view_type="side",
        sample_fps=30.0,
        detector=FakeDetector(),
        coordinate_scale_x=2.0,
        coordinate_scale_y=3.0,
    )

    box = result["detectionFrames"][0]["boxes"][0]
    assert (box["x1"], box["y1"], box["x2"], box["y2"]) == (4.0, 9.0, 36.0, 57.0)
    assert capture.released


def test_video_inference_rejects_missing_video(tmp_path):
    with pytest.raises(FileNotFoundError):
        video_inference.analyse_video_detections(
            tmp_path / "missing.mp4",
            view_type="top",
            detector=FakeDetector(),
        )


def test_video_inference_rejects_unreadable_video(monkeypatch, tmp_path):
    clip = tmp_path / "broken.mp4"
    clip.write_bytes(b"not a video")
    capture = FakeCapture(clip, frame_count=0)
    monkeypatch.setattr(cv2, "VideoCapture", lambda _: capture)
    with pytest.raises(ValueError, match="no decodable frames"):
        video_inference.analyse_video_detections(
            clip,
            view_type="top",
            detector=FakeDetector(),
        )
    assert capture.released



def test_release_cached_detector_drops_session_and_trims_allocator(monkeypatch):
    trimmed = []
    monkeypatch.setattr(video_inference, "_CACHED_DETECTOR", object())
    monkeypatch.setattr(video_inference, "_CACHED_DETECTOR_KEY", ("model.onnx", 0.5, 0.6))
    monkeypatch.setattr(video_inference.gc, "collect", lambda: 1)
    monkeypatch.setattr(video_inference, "_trim_process_memory", lambda: trimmed.append(True))

    video_inference.release_cached_detector()

    assert video_inference._CACHED_DETECTOR is None
    assert video_inference._CACHED_DETECTOR_KEY is None
    assert trimmed == [True]



def test_video_inference_import_does_not_load_native_ml_libraries():
    import os
    import subprocess
    import sys
    from pathlib import Path

    code = (
        "import sys; import video_inference; "
        "blocked = {'cv2', 'numpy', 'onnxruntime', 'onnx_detector'} & set(sys.modules); "
        "assert not blocked, f'heavy modules imported at idle: {blocked}'"
    )
    subprocess.run(
        [sys.executable, "-c", code],
        check=True,
        capture_output=True,
        text=True,
        cwd=Path(__file__).resolve().parent,
        env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parent)},
    )
