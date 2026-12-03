from __future__ import annotations

import json
import logging
import os
import signal
import time
from typing import Any

import boto3
from botocore.config import Config
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from result_contract import mock_result

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger("sundu-worker")

DATABASE_URL = os.environ["DATABASE_URL"]
R2_ENDPOINT = os.environ["R2_ENDPOINT"]
R2_ACCESS_KEY_ID = os.environ["R2_ACCESS_KEY_ID"]
R2_SECRET_ACCESS_KEY = os.environ["R2_SECRET_ACCESS_KEY"]
R2_BUCKET = os.environ["R2_BUCKET"]
R2_REGION = os.getenv("R2_REGION", "auto")
POLL_SECONDS = max(1, int(os.getenv("WORKER_POLL_SECONDS", "3")))
MAX_ATTEMPTS = max(1, int(os.getenv("WORKER_MAX_ATTEMPTS", "2")))
DB_POOL_MIN = max(1, int(os.getenv("WORKER_DB_POOL_MIN", "1")))
DB_POOL_MAX = max(DB_POOL_MIN, int(os.getenv("WORKER_DB_POOL_MAX", "2")))

s3 = boto3.client(
    "s3",
    endpoint_url=R2_ENDPOINT,
    region_name=R2_REGION,
    aws_access_key_id=R2_ACCESS_KEY_ID,
    aws_secret_access_key=R2_SECRET_ACCESS_KEY,
    config=Config(signature_version="s3v4", retries={"max_attempts": 3}),
)

running = True


def stop(_signum: int, _frame: Any) -> None:
    global running
    running = False
    log.info("Shutdown requested; no new jobs will be claimed")


signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)


_database_pool: ConnectionPool | None = None


def connect():
    """Reuse a small pool instead of creating a new PostgreSQL session every poll."""
    global _database_pool
    if _database_pool is None:
        _database_pool = ConnectionPool(
            conninfo=DATABASE_URL,
            min_size=DB_POOL_MIN,
            max_size=DB_POOL_MAX,
            timeout=10,
            kwargs={"row_factory": dict_row, "connect_timeout": 10},
            open=True,
            name="sundu-analysis-worker",
        )
    return _database_pool.connection()


def claim_one() -> dict[str, Any] | None:
    """Claim one queued analysis and enforce a persisted retry budget."""
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE analyses
                   SET status = 'FAILED',
                       error_message = 'The analysis worker stopped repeatedly. Please retry this video.',
                       updated_at = now()
                 WHERE status = 'RUNNING'
                   AND updated_at < now() - interval '15 minutes'
                   AND attempt_count >= %s
                """,
                (MAX_ATTEMPTS,),
            )
            cur.execute(
                """
                SELECT a.id, a.user_id, a.tank_id, a.stored_filename, a.view_type,
                       a.duration_seconds, a.fish_name, a.seen_before, a.attempt_count,
                       t.name AS tank_name, t.fish_count
                  FROM analyses a
                  JOIN tanks t ON t.id = a.tank_id
                 WHERE (a.status = 'QUEUED' AND a.attempt_count < %s)
                    OR (a.status = 'RUNNING'
                        AND a.updated_at < now() - interval '15 minutes'
                        AND a.attempt_count < %s)
                 ORDER BY a.created_at ASC
                 FOR UPDATE OF a SKIP LOCKED
                 LIMIT 1
                """,
                (MAX_ATTEMPTS, MAX_ATTEMPTS),
            )
            job = cur.fetchone()
            if not job:
                return None
            cur.execute(
                """
                UPDATE analyses
                   SET status = 'RUNNING', progress = GREATEST(progress, 5),
                       attempt_count = attempt_count + 1,
                       error_message = NULL, updated_at = now()
                 WHERE id = %s
                   AND attempt_count = %s
                   AND (status = 'QUEUED' OR
                       (status = 'RUNNING' AND updated_at < now() - interval '15 minutes'))
                """,
                (job["id"], job["attempt_count"]),
            )
            if cur.rowcount != 1:
                return None
            job["attempt_count"] = int(job["attempt_count"]) + 1
            return job

def mark_progress(job_id: str, progress: int) -> None:
    with connect() as conn:
        conn.execute(
            """UPDATE analyses
                  SET progress = GREATEST(progress, %s), updated_at = now()
                WHERE id = %s AND status = 'RUNNING'""",
            (progress, job_id),
        )


def process_mock(job: dict[str, Any]) -> None:
    job_id = str(job["id"])
    object_key = str(job["stored_filename"])
    head = s3.head_object(Bucket=R2_BUCKET, Key=object_key)
    actual_size = int(head["ContentLength"])
    if actual_size <= 0:
        raise ValueError("Uploaded video object is empty")
    mark_progress(job_id, 40)

    # This is intentionally not an AI result. Replace this function when best.onnx
    # and its model card are ready; do not invent detections or stress scores.
    result = mock_result(
        float(job["duration_seconds"]) if job["duration_seconds"] is not None else None,
        str(job["view_type"]),
    )
    with connect() as conn:
        conn.execute(
            """
            UPDATE analyses
               SET status = 'DONE', progress = 100, result_json = %s, error_message = NULL,
                   updated_at = now()
             WHERE id = %s AND status = 'RUNNING'
            """,
            (json.dumps(result), job_id),
        )
    log.info("Analysis %s completed in MOCK_NO_MODEL mode (%s bytes)", job_id, actual_size)


def mark_failed(job_id: str, message: str) -> None:
    with connect() as conn:
        conn.execute(
            """
            UPDATE analyses
               SET status = 'FAILED', error_message = %s, updated_at = now()
             WHERE id = %s AND status IN ('RUNNING', 'QUEUED')
            """,
            (message[:500], job_id),
        )


def process(job: dict[str, Any]) -> None:
    job_id = str(job["id"])
    attempt = int(job["attempt_count"])
    try:
        process_mock(job)
    except Exception:
        log.exception("Job %s failed on persisted attempt %s/%s", job_id, attempt, MAX_ATTEMPTS)
        if attempt < MAX_ATTEMPTS:
            with connect() as conn:
                conn.execute(
                    """
                    UPDATE analyses
                       SET status = 'QUEUED', progress = 0,
                           error_message = 'A temporary analysis error occurred. The job will be retried.',
                           updated_at = now()
                     WHERE id = %s AND status = 'RUNNING'
                    """,
                    (job_id,),
                )
            return
        mark_failed(job_id, "The analysis worker could not process this video after the allowed attempts.")



def cleanup_expired_uploads() -> None:
    """
    Mark abandoned upload intents failed, remove their R2 object, and only then
    release the reserved quota bytes. FAILED rows whose object deletion failed
    remain eligible for a later cleanup retry.
    """
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, stored_filename
                  FROM analyses
                 WHERE status IN ('UPLOADING', 'FAILED')
                   AND upload_expires_at IS NOT NULL
                   AND upload_expires_at < now()
                   AND file_size_bytes > 0
                 ORDER BY upload_expires_at ASC
                 FOR UPDATE SKIP LOCKED
                """
            )
            expired_rows = cur.fetchall()
            for row in expired_rows:
                cur.execute(
                    """
                    UPDATE analyses
                       SET status = 'FAILED',
                           error_message = 'The upload link expired before the video was confirmed.',
                           updated_at = now()
                     WHERE id = %s AND status = 'UPLOADING'
                    """,
                    (row["id"],),
                )

    for row in expired_rows:
        analysis_id = row["id"]
        key = row["stored_filename"]
        try:
            s3.delete_object(Bucket=R2_BUCKET, Key=key)
        except Exception:
            log.exception("Could not remove expired upload object %s", key)
            continue

        with connect() as conn:
            conn.execute(
                """
                UPDATE analyses
                   SET file_size_bytes = 0,
                       upload_expires_at = NULL,
                       updated_at = now()
                 WHERE id = %s
                   AND status = 'FAILED'
                   AND stored_filename = %s
                """,
                (analysis_id, key),
            )

    if expired_rows:
        log.info("Processed %s expired upload intent(s)", len(expired_rows))



def cleanup_recycle_bin() -> None:
    """Permanently delete expired recycle-bin media and then its database row."""
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, stored_filename, annotated_object_key
                  FROM analyses
                 WHERE status = 'DELETED'
                   AND purge_at IS NOT NULL
                   AND purge_at <= now()
                 ORDER BY purge_at ASC
                 FOR UPDATE SKIP LOCKED
                 LIMIT 10
                """
            )
            expired_rows = cur.fetchall()

            for row in expired_rows:
                keys = [row["stored_filename"]]
                if row["annotated_object_key"]:
                    keys.append(row["annotated_object_key"])

                try:
                    for key in keys:
                        s3.delete_object(Bucket=R2_BUCKET, Key=key)
                except Exception:
                    # Keep the DB row and retry on the next cleanup cycle.
                    log.exception("Could not purge expired recycle-bin media for %s", row["id"])
                    continue

                cur.execute(
                    """
                    DELETE FROM analyses
                     WHERE id = %s
                       AND status = 'DELETED'
                       AND purge_at <= now()
                    """,
                    (row["id"],),
                )
                if cur.rowcount == 1:
                    log.info("Permanently purged expired video analysis %s", row["id"])


def main() -> None:
    global _database_pool
    log.info("Sundu inference daemon started; model mode is MOCK_NO_MODEL")
    last_cleanup = 0.0
    try:
        while running:
            try:
                now = time.monotonic()
                if now - last_cleanup >= 60:
                    cleanup_expired_uploads()
                    cleanup_recycle_bin()
                    last_cleanup = now
                job = claim_one()
                if job is None:
                    time.sleep(POLL_SECONDS)
                    continue
                process(job)
            except Exception:
                log.exception("Worker polling cycle failed")
                time.sleep(POLL_SECONDS)
    finally:
        if _database_pool is not None:
            _database_pool.close()
            _database_pool = None
        log.info("Sundu inference daemon stopped")


if __name__ == "__main__":
    main()
