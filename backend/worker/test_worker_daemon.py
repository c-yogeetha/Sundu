import os
from pathlib import Path
from uuid import uuid4

import pytest

os.environ.setdefault("DATABASE_URL", "postgresql://sundu:sundu@localhost:5432/sundu")
os.environ.setdefault("R2_ENDPOINT", "https://example.r2.cloudflarestorage.com")
os.environ.setdefault("R2_ACCESS_KEY_ID", "test-access")
os.environ.setdefault("R2_SECRET_ACCESS_KEY", "test-secret")
os.environ.setdefault("R2_BUCKET", "sundu-test")

import worker_daemon


class FakeCursor:
    def __init__(self, connection):
        self.connection = connection
        self.rowcount = 0

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def execute(self, statement, params=None):
        self.connection.statements.append((statement, params))
        self.rowcount = 1 if (
            "DELETE FROM analyses" in statement
            or "SET status = 'RUNNING'" in statement
        ) else 0

    def fetchone(self):
        return self.connection.one

    def fetchall(self):
        return self.connection.rows


class FakeConnection:
    def __init__(self, rows, statements):
        self.rows = rows
        self.statements = statements
        self.one = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def cursor(self):
        return FakeCursor(self)

    def execute(self, statement, params=None):
        self.statements.append((statement, params))
        return self

    def fetchone(self):
        return {"status": getattr(self, "status", "RUNNING")}


class FakeS3:
    def __init__(self, fail_keys=()):
        self.fail_keys = set(fail_keys)
        self.deleted = []

    def delete_object(self, *, Bucket, Key):
        self.deleted.append((Bucket, Key))
        if Key in self.fail_keys:
            raise RuntimeError("simulated R2 delete failure")


def test_processing_fps_caps_high_frame_rate_without_upsampling():
    assert worker_daemon._get_processing_fps(30.0) == 8.0
    assert worker_daemon._get_processing_fps(29.97) == 8.0
    assert worker_daemon._get_processing_fps(5.0) == 5.0
    assert worker_daemon._get_processing_fps(0.0) == worker_daemon.DETECTION_SAMPLE_FPS


def test_prepare_video_decimates_before_scaling_and_returns_source_fps(monkeypatch, tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"source-video")
    probes = iter([(1920, 1080, 30.0), (512, 288, 8.0)])
    monkeypatch.setattr(worker_daemon, "_probe_video_info", lambda _path: next(probes))
    monkeypatch.setattr(worker_daemon, "release_cached_detector", lambda: None)
    commands = []

    def fake_run(command, **_kwargs):
        commands.append(command)
        Path(command[-1]).write_bytes(b"prepared-video")

    monkeypatch.setattr(worker_daemon.subprocess, "run", fake_run)

    prepared, scale_x, scale_y, source_fps = worker_daemon.prepare_video_for_detection(
        source, tmp_path
    )

    ffmpeg = commands[0]
    filter_arg = ffmpeg[ffmpeg.index("-vf") + 1]
    assert filter_arg.startswith("fps=8,scale=")
    assert filter_arg.index("fps=") < filter_arg.index("scale=")
    assert prepared.read_bytes() == b"prepared-video"
    assert scale_x == pytest.approx(1920 / 512)
    assert scale_y == pytest.approx(1080 / 288)
    assert source_fps == 30.0


def test_parse_stream_fps_handles_rational_and_missing_values():
    assert worker_daemon._parse_stream_fps("30000/1001") == pytest.approx(29.97002997)
    assert worker_daemon._parse_stream_fps("25/1") == 25.0
    assert worker_daemon._parse_stream_fps("0/0") == 0.0
    assert worker_daemon._parse_stream_fps(None) == 0.0


def test_expired_upload_cleanup_releases_bytes_only_after_successful_delete(monkeypatch):
    first_id = uuid4()
    second_id = uuid4()
    rows = [
        {"id": first_id, "stored_filename": "removed.mp4"},
        {"id": second_id, "stored_filename": "retry.mov"},
    ]
    statements = []
    s3 = FakeS3(fail_keys={"retry.mov"})

    monkeypatch.setattr(worker_daemon, "connect", lambda: FakeConnection(rows, statements))
    monkeypatch.setattr(worker_daemon, "s3", s3)

    worker_daemon.cleanup_expired_uploads()

    releases = [
        params for statement, params in statements
        if "SET file_size_bytes = 0" in statement
    ]
    assert releases == [(first_id, "removed.mp4")]
    assert s3.deleted == [
        ("sundu-test", "removed.mp4"),
        ("sundu-test", "retry.mov"),
    ]


def test_expired_upload_cleanup_does_not_release_bytes_when_r2_is_unavailable(monkeypatch):
    row = {"id": uuid4(), "stored_filename": "keep-reserved.mp4"}
    statements = []
    s3 = FakeS3(fail_keys={"keep-reserved.mp4"})

    monkeypatch.setattr(worker_daemon, "connect", lambda: FakeConnection([row], statements))
    monkeypatch.setattr(worker_daemon, "s3", s3)

    worker_daemon.cleanup_expired_uploads()

    assert not any("SET file_size_bytes = 0" in statement for statement, _ in statements)


def test_recycle_bin_purge_deletes_original_and_annotated_objects_before_row(monkeypatch):
    analysis_id = uuid4()
    row = {
        "id": analysis_id,
        "stored_filename": "analyses/a/original.mp4",
        "annotated_object_key": "analyses/a/annotated.mp4",
    }
    statements = []
    s3 = FakeS3()
    monkeypatch.setattr(worker_daemon, "connect", lambda: FakeConnection([row], statements))
    monkeypatch.setattr(worker_daemon, "s3", s3)

    worker_daemon.cleanup_recycle_bin()

    assert s3.deleted == [
        ("sundu-test", "analyses/a/original.mp4"),
        ("sundu-test", "analyses/a/annotated.mp4"),
    ]
    assert len([sql for sql, _ in statements if "DELETE FROM analyses" in sql]) == 1


def test_recycle_bin_purge_keeps_database_row_when_object_delete_fails(monkeypatch):
    row = {
        "id": uuid4(),
        "stored_filename": "analyses/b/original.mp4",
        "annotated_object_key": "analyses/b/annotated.mp4",
    }
    statements = []
    s3 = FakeS3(fail_keys={"analyses/b/annotated.mp4"})
    monkeypatch.setattr(worker_daemon, "connect", lambda: FakeConnection([row], statements))
    monkeypatch.setattr(worker_daemon, "s3", s3)

    worker_daemon.cleanup_recycle_bin()

    assert not any("DELETE FROM analyses" in sql for sql, _ in statements)


def test_worker_retry_is_persisted_in_queue_for_first_failed_attempt(monkeypatch):
    statements = []
    connection = FakeConnection([], statements)
    monkeypatch.setattr(
        worker_daemon, "process_r2_detector",
        lambda job: (_ for _ in ()).throw(RuntimeError("simulated failure"))
    )
    monkeypatch.setattr(worker_daemon, "connect", lambda: connection)
    failed = []
    released = []
    monkeypatch.setattr(worker_daemon, "mark_failed", lambda *args: failed.append(args))
    monkeypatch.setattr(worker_daemon, "release_cached_detector", lambda: released.append(True))

    worker_daemon.process({"id": uuid4(), "attempt_count": 1})

    assert any("SET status = 'QUEUED'" in sql for sql, _ in statements)
    assert failed == []
    assert released == [True]


def test_worker_marks_job_failed_after_retry_budget_is_used(monkeypatch):
    statements = []
    connection = FakeConnection([], statements)
    monkeypatch.setattr(
        worker_daemon, "process_r2_detector",
        lambda job: (_ for _ in ()).throw(RuntimeError("simulated failure"))
    )
    monkeypatch.setattr(worker_daemon, "connect", lambda: connection)
    failed = []
    released = []
    monkeypatch.setattr(worker_daemon, "mark_failed", lambda *args: failed.append(args))
    monkeypatch.setattr(worker_daemon, "release_cached_detector", lambda: released.append(True))

    worker_daemon.process({"id": uuid4(), "attempt_count": worker_daemon.MAX_ATTEMPTS})

    assert failed and "allowed attempts" in failed[0][1]
    assert statements == []
    assert released == [True]


def test_persist_result_writes_track_event_and_notification_for_model_result(monkeypatch):
    statements = []
    connection = FakeConnection([], statements)
    monkeypatch.setattr(worker_daemon, "connect", lambda: connection)
    job = {
        "id": uuid4(),
        "user_id": uuid4(),
        "tank_id": uuid4(),
        "duration_seconds": 12.0,
    }
    result = {
        "durationSec": 12.0,
        "annotatedVideoKey": "analyses/" + str(job["id"]) + "/annotated.mp4",
        "fish": [{
            "id": "Fish_1",
            "metrics": {
                "meanSpeedRatio": 0.14,
                "directionChangesPerSec": 1.2,
                "isolationSec": 3.5,
                "surfaceTimePct": 12.0,
                "bottomTimePct": 5.0,
            },
            "events": [{
                "startSec": 2.0,
                "endSec": 5.0,
                "behaviour": "Repeated rapid direction changes",
                "cause": "Possible environmental disturbance",
                "suggestion": "Review water conditions",
                "severity": "MEDIUM",
            }],
        }],
    }

    worker_daemon.persist_result(job, result)

    sql = [statement for statement, _ in statements]
    assert any("INSERT INTO tracks" in statement for statement in sql)
    assert any("INSERT INTO stress_events" in statement for statement in sql)
    assert any("INSERT INTO notifications" in statement for statement in sql)
    completion = next(params for statement, params in statements if "SET status = 'DONE'" in statement)
    assert completion[1] == "analyses/" + str(job["id"]) + "/annotated.mp4"
    import json
    assert json.loads(completion[0])['durationSec'] == 12.0


def test_persist_result_does_not_create_fabricated_records_for_empty_mock_result(monkeypatch):
    statements = []
    connection = FakeConnection([], statements)
    monkeypatch.setattr(worker_daemon, "connect", lambda: connection)
    job = {
        "id": uuid4(),
        "user_id": uuid4(),
        "tank_id": uuid4(),
        "duration_seconds": 10.0,
    }

    worker_daemon.persist_result(job, {
        "mode": "MOCK_NO_MODEL",
        "durationSec": 10.0,
        "viewType": "side",
        "fish": [],
        "warnings": ["No detection performed"],
    })

    sql = [statement for statement, _ in statements]
    assert not any("INSERT INTO tracks" in statement for statement in sql)
    assert not any("INSERT INTO stress_events" in statement for statement in sql)
    assert not any("INSERT INTO notifications" in statement for statement in sql)
    assert any("SET status = 'DONE'" in statement for statement in sql)
    assert [statement for statement in sql if statement.startswith("DELETE FROM")] == [
        "DELETE FROM notifications WHERE analysis_id = %s",
        "DELETE FROM stress_events WHERE analysis_id = %s",
        "DELETE FROM tracks WHERE analysis_id = %s",
    ]


def test_local_worker_processes_video_from_shared_volume_without_r2(monkeypatch, tmp_path):
    video = tmp_path / "video-1.webm"
    video.write_bytes(b"sample video bytes")
    captured = {}
    monkeypatch.setattr(worker_daemon, "STORAGE_MODE", "local")
    monkeypatch.setattr(worker_daemon, "LOCAL_STORAGE_ROOT", str(tmp_path))
    monkeypatch.setattr(worker_daemon, "mark_progress", lambda job_id, value: captured.update(progress=value))
    monkeypatch.setattr(worker_daemon, "persist_result", lambda job, result: captured.update(result=result))
    monkeypatch.setattr(worker_daemon, "prepare_video_for_detection", lambda path, _temp: (path, 1.0, 1.0, 30.0))
    monkeypatch.setattr(worker_daemon, "analyse_video_detections", lambda *args, **kwargs: {
        "mode": "DETECTOR_ONLY",
        "durationSec": 8.5,
        "fps": 30.0,
        "viewType": "side",
        "fish": [],
        "generatedAt": "2026-12-19T00:00:00Z",
        "detectionSummary": {
            "sampledFrames": 68,
            "framesWithDetections": 52,
            "totalBoxes": 79,
            "peakBoxesPerFrame": 3,
            "confidenceThreshold": 0.5,
        },
        "detectionFrames": [],
        "warnings": ["Detection only; no tracking or behaviour analysis."],
    })
    job = {
        "id": uuid4(),
        "stored_filename": video.name,
        "duration_seconds": 8.5,
        "view_type": "side",
    }

    worker_daemon.process_local_detector(job)

    assert captured["progress"] == 95
    assert captured["result"]["mode"] == "DETECTOR_ONLY"
    assert captured["result"]["durationSec"] == 8.5
    assert captured["result"]["fish"] == []
    assert captured["result"]["detectionSummary"]["totalBoxes"] == 79


def test_local_object_path_rejects_path_traversal_and_symlink_escape(monkeypatch, tmp_path):
    root = tmp_path / "storage"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (root / "escape").symlink_to(outside, target_is_directory=True)
    monkeypatch.setattr(worker_daemon, "LOCAL_STORAGE_ROOT", str(root))

    import pytest
    with pytest.raises(ValueError):
        worker_daemon.local_object_path("../outside/secret.mp4")
    with pytest.raises(ValueError):
        worker_daemon.local_object_path("escape/secret.mp4")


def test_local_recycle_bin_cleanup_removes_local_object_before_database_row(monkeypatch, tmp_path):
    analysis_id = uuid4()
    (tmp_path / "original.mp4").write_bytes(b"video")
    rows = [{
        "id": analysis_id,
        "stored_filename": "original.mp4",
        "annotated_object_key": None,
    }]
    statements = []
    monkeypatch.setattr(worker_daemon, "STORAGE_MODE", "local")
    monkeypatch.setattr(worker_daemon, "LOCAL_STORAGE_ROOT", str(tmp_path))
    monkeypatch.setattr(worker_daemon, "connect", lambda: FakeConnection(rows, statements))

    worker_daemon.cleanup_recycle_bin()

    assert not (tmp_path / "original.mp4").exists()
    assert any("DELETE FROM analyses" in statement for statement, _ in statements)


def test_result_is_not_persisted_after_analysis_moves_to_recycle_bin(monkeypatch):
    statements = []
    connection = FakeConnection([], statements)
    connection.status = "DELETED"
    monkeypatch.setattr(worker_daemon, "connect", lambda: connection)
    job = {
        "id": uuid4(),
        "user_id": uuid4(),
        "tank_id": uuid4(),
        "duration_seconds": 10.0,
    }

    worker_daemon.persist_result(job, {
        "mode": "MOCK_NO_MODEL",
        "durationSec": 10.0,
        "viewType": "side",
        "fish": [],
        "warnings": ["No detection performed"],
    })

    assert len(statements) == 1
    assert "SELECT status FROM analyses" in statements[0][0]


def test_claim_one_uses_postgres_row_lock_and_persists_attempt_increment(monkeypatch):
    analysis_id = uuid4()
    queued = {
        "id": analysis_id,
        "user_id": uuid4(),
        "tank_id": uuid4(),
        "stored_filename": "clip-1.webm",
        "view_type": "side",
        "duration_seconds": 12.0,
        "attempt_count": 0,
        "tank_name": "Main tank",
        "fish_count": 2,
    }
    statements = []
    connection = FakeConnection([], statements)
    connection.one = queued
    monkeypatch.setattr(worker_daemon, "connect", lambda: connection)

    claimed = worker_daemon.claim_one()

    assert claimed["id"] == analysis_id
    assert claimed["attempt_count"] == 1
    sql = [statement for statement, _ in statements]
    assert any("FOR UPDATE OF a SKIP LOCKED" in statement for statement in sql)
    assert any("attempt_count = attempt_count + 1" in statement for statement in sql)


def test_local_recycle_bin_cleanup_retains_database_record_when_path_is_unsafe(monkeypatch, tmp_path):
    analysis_id = uuid4()
    outside = tmp_path.parent / "do-not-delete.mp4"
    outside.write_bytes(b"keep")
    rows = [{
        "id": analysis_id,
        "stored_filename": "../do-not-delete.mp4",
        "annotated_object_key": None,
    }]
    statements = []
    monkeypatch.setattr(worker_daemon, "STORAGE_MODE", "local")
    monkeypatch.setattr(worker_daemon, "LOCAL_STORAGE_ROOT", str(tmp_path))
    monkeypatch.setattr(worker_daemon, "connect", lambda: FakeConnection(rows, statements))

    worker_daemon.cleanup_recycle_bin()

    assert outside.is_file()
    assert not any("DELETE FROM analyses" in statement for statement, _ in statements)


def test_worker_wakeup_signal_sets_the_idle_event():
    worker_daemon.wake_event.clear()

    worker_daemon.wake(getattr(__import__("signal"), "SIGUSR1", 10), None)

    assert worker_daemon.wake_event.is_set()
    worker_daemon.wake_event.clear()


def test_r2_worker_downloads_video_and_runs_detector_only(monkeypatch, tmp_path):
    import worker_daemon

    downloaded = {}
    captured = {}

    class FakeR2:
        def head_object(self, *, Bucket, Key):
            downloaded["head"] = (Bucket, Key)
            return {"ContentLength": 5}

        def download_file(self, bucket, key, target):
            downloaded["download"] = (bucket, key)
            Path(target).write_bytes(b"video")
            downloaded["target"] = Path(target)

    monkeypatch.setattr(worker_daemon, "s3", FakeR2())
    monkeypatch.setattr(worker_daemon, "R2_BUCKET", "sundu-test")
    monkeypatch.setattr(worker_daemon, "ONNX_MODEL_PATH", tmp_path / "best.onnx")
    monkeypatch.setattr(worker_daemon, "DETECTION_CONFIDENCE", 0.5)
    monkeypatch.setattr(worker_daemon, "DETECTION_IOU", 0.6)
    monkeypatch.setattr(worker_daemon, "DETECTION_SAMPLE_FPS", 8.0)
    monkeypatch.setattr(worker_daemon, "mark_progress", lambda job_id, value: captured.setdefault("progress", []).append(value))
    def fake_analyse(path, **kwargs):
        assert Path(path).is_file()
        captured["model_path"] = kwargs["model_path"]
        captured["original_fps"] = kwargs["original_fps"]
        captured["coordinate_scale"] = (kwargs["coordinate_scale_x"], kwargs["coordinate_scale_y"])
        return {
            "mode": "DETECTOR_ONLY",
            "durationSec": 2.0,
            "viewType": "side",
            "fish": [],
            "generatedAt": "2026-12-19T00:00:00Z",
            "detectionSummary": {"sampledFrames": 15, "totalBoxes": 3},
            "detectionFrames": [],
            "warnings": ["No tracks or behaviour metrics are generated."],
        }
    monkeypatch.setattr(worker_daemon, "analyse_video_detections", fake_analyse)
    monkeypatch.setattr(worker_daemon, "prepare_video_for_detection", lambda path, _temp: (path, 6.0, 6.0, 30.0))
    monkeypatch.setattr(worker_daemon, "persist_result", lambda job, result: captured.update(result=result))

    job = {
        "id": uuid4(),
        "stored_filename": "analyses/test/original.mp4",
        "duration_seconds": 2.0,
        "view_type": "side",
    }
    worker_daemon.process_r2_detector(job)

    assert downloaded["head"] == ("sundu-test", job["stored_filename"])
    assert downloaded["download"] == ("sundu-test", job["stored_filename"])
    assert captured["model_path"] == tmp_path / "best.onnx"
    assert captured["coordinate_scale"] == (6.0, 6.0)
    assert captured["original_fps"] == 30.0
    assert captured["result"]["mode"] == "DETECTOR_ONLY"
    assert captured["result"]["detectionSummary"]["totalBoxes"] == 3
    assert captured["progress"][0] == 40 and captured["progress"][-1] == 95
    assert not downloaded["target"].exists(), "temporary video should be deleted after inference"



def test_worker_dimension_probe_accepts_4k_and_rejects_oversized_inputs(monkeypatch, tmp_path):
    import json
    from types import SimpleNamespace

    monkeypatch.setattr(
        worker_daemon.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(stdout=json.dumps({"streams": [{"width": 3840, "height": 2160}]})),
    )
    assert worker_daemon._probe_video_dimensions(tmp_path / "4k.mp4") == (3840, 2160)

    monkeypatch.setattr(
        worker_daemon.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(stdout=json.dumps({"streams": [{"width": 8192, "height": 8192}]})),
    )
    with pytest.raises(ValueError, match="4K resolution limit"):
        worker_daemon._probe_video_dimensions(tmp_path / "oversized.mp4")
