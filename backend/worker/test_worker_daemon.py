import os
from uuid import uuid4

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
        self.rowcount = 1 if "DELETE FROM analyses" in statement else 0

    def fetchall(self):
        return self.connection.rows


class FakeConnection:
    def __init__(self, rows, statements):
        self.rows = rows
        self.statements = statements

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def cursor(self):
        return FakeCursor(self)

    def execute(self, statement, params=None):
        self.statements.append((statement, params))


class FakeS3:
    def __init__(self, fail_keys=()):
        self.fail_keys = set(fail_keys)
        self.deleted = []

    def delete_object(self, *, Bucket, Key):
        self.deleted.append((Bucket, Key))
        if Key in self.fail_keys:
            raise RuntimeError("simulated R2 delete failure")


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
        worker_daemon, "process_mock",
        lambda job: (_ for _ in ()).throw(RuntimeError("simulated failure"))
    )
    monkeypatch.setattr(worker_daemon, "connect", lambda: connection)
    failed = []
    monkeypatch.setattr(worker_daemon, "mark_failed", lambda *args: failed.append(args))

    worker_daemon.process({"id": uuid4(), "attempt_count": 1})

    assert any("SET status = 'QUEUED'" in sql for sql, _ in statements)
    assert failed == []


def test_worker_marks_job_failed_after_retry_budget_is_used(monkeypatch):
    statements = []
    connection = FakeConnection([], statements)
    monkeypatch.setattr(
        worker_daemon, "process_mock",
        lambda job: (_ for _ in ()).throw(RuntimeError("simulated failure"))
    )
    monkeypatch.setattr(worker_daemon, "connect", lambda: connection)
    failed = []
    monkeypatch.setattr(worker_daemon, "mark_failed", lambda *args: failed.append(args))

    worker_daemon.process({"id": uuid4(), "attempt_count": worker_daemon.MAX_ATTEMPTS})

    assert failed and "allowed attempts" in failed[0][1]
    assert statements == []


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
