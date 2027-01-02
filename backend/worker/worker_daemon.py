from __future__ import annotations

import json
import logging
import os
import signal
import subprocess
import threading
import time
import uuid
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import boto3
from botocore.config import Config
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from video_inference import analyse_video_detections, release_cached_detector

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger("sundu-worker")

DATABASE_URL = os.environ["DATABASE_URL"]
STORAGE_MODE = os.getenv("STORAGE_MODE", "r2").strip().lower()
LOCAL_STORAGE_ROOT = os.getenv("LOCAL_STORAGE_ROOT", "/storage")
R2_ENDPOINT = os.getenv("R2_ENDPOINT", "")
R2_ACCESS_KEY_ID = os.getenv("R2_ACCESS_KEY_ID", "")
R2_SECRET_ACCESS_KEY = os.getenv("R2_SECRET_ACCESS_KEY", "")
R2_BUCKET = os.getenv("R2_BUCKET", "")
R2_REGION = os.getenv("R2_REGION", "auto")
POLL_SECONDS = max(1, int(os.getenv("WORKER_POLL_SECONDS", "3")))
CLEANUP_INTERVAL_SECONDS = max(60, int(os.getenv("WORKER_CLEANUP_INTERVAL_SECONDS", "60")))
MAX_ATTEMPTS = max(1, int(os.getenv("WORKER_MAX_ATTEMPTS", "2")))
DB_POOL_MIN = max(1, int(os.getenv("WORKER_DB_POOL_MIN", "1")))
DB_POOL_MAX = max(DB_POOL_MIN, int(os.getenv("WORKER_DB_POOL_MAX", "2")))
ONNX_MODEL_PATH = Path(os.getenv(
    "SUNDU_ONNX_MODEL_PATH",
    str(Path(__file__).resolve().parent / "models" / "best.onnx"),
))
DETECTION_CONFIDENCE = float(os.getenv("SUNDU_DETECTION_CONFIDENCE", "0.50"))
DETECTION_IOU = float(os.getenv("SUNDU_DETECTION_IOU", "0.60"))
DETECTION_SAMPLE_FPS = float(os.getenv("SUNDU_DETECTION_SAMPLE_FPS", "8"))
DETECTION_MAX_SIDE = max(320, min(1280, int(os.getenv("SUNDU_DETECTION_MAX_SIDE", "640"))))
MAX_VIDEO_PIXELS = 3840 * 2160
MAX_VIDEO_DIMENSION = 4096

if STORAGE_MODE not in {"local", "r2"}:
    raise ValueError("STORAGE_MODE must be either local or r2")

s3 = None
if STORAGE_MODE == "r2":
    missing_r2 = [
        name for name, value in {
            "R2_ENDPOINT": R2_ENDPOINT,
            "R2_ACCESS_KEY_ID": R2_ACCESS_KEY_ID,
            "R2_SECRET_ACCESS_KEY": R2_SECRET_ACCESS_KEY,
            "R2_BUCKET": R2_BUCKET,
        }.items() if not value
    ]
    if missing_r2:
        raise RuntimeError("Missing required R2 worker settings: " + ", ".join(missing_r2))
    s3 = boto3.client(
        "s3",
        endpoint_url=R2_ENDPOINT,
        region_name=R2_REGION,
        aws_access_key_id=R2_ACCESS_KEY_ID,
        aws_secret_access_key=R2_SECRET_ACCESS_KEY,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}, retries={"max_attempts": 3}),
    )

running = True
wake_event = threading.Event()


def wake(_signum: int, _frame: Any) -> None:
    """Wake an idle worker after the API commits a new queue item."""
    wake_event.set()


def stop(_signum: int, _frame: Any) -> None:
    global running
    running = False
    log.info("Shutdown requested; no new jobs will be claimed")


signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)
if hasattr(signal, "SIGUSR1"):
    signal.signal(signal.SIGUSR1, wake)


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


def persist_result(job: dict[str, Any], result: dict[str, Any]) -> None:
    """Persist model-independent result records atomically; empty mock results create no fake events."""
    job_id = str(job["id"])
    duration = float(result.get("durationSec") or job.get("duration_seconds") or 0)
    with connect() as conn:
        current = conn.execute(
            "SELECT status FROM analyses WHERE id = %s FOR UPDATE",
            (job_id,),
        ).fetchone()
        if not current or current["status"] != "RUNNING":
            log.info("Skipping result persistence for analysis %s because it is no longer RUNNING", job_id)
            return

        # A crashed attempt cannot leave stale partial child rows if the job is retried.
        conn.execute("DELETE FROM notifications WHERE analysis_id = %s", (job_id,))
        conn.execute("DELETE FROM stress_events WHERE analysis_id = %s", (job_id,))
        conn.execute("DELETE FROM tracks WHERE analysis_id = %s", (job_id,))

        for index, fish in enumerate(result.get("fish") or [], start=1):
            label = str(fish.get("id") or fish.get("trackLabel") or ("Fish_" + str(index)))[:80]
            metrics = fish.get("metrics") or {}
            track_id = uuid.uuid4()
            start_seconds = float(fish.get("startSec") or 0)
            end_seconds = float(fish.get("endSec") if fish.get("endSec") is not None else duration)
            end_seconds = max(start_seconds, end_seconds)
            conn.execute("""
                INSERT INTO tracks (id, analysis_id, fish_id, track_label, start_seconds, end_seconds,
                    mean_speed_ratio, direction_changes_per_sec, isolation_seconds, surface_time_pct,
                    bottom_time_pct, created_at)
                VALUES (%s, %s, NULL, %s, %s, %s, %s, %s, %s, %s, %s, now())
                ON CONFLICT (analysis_id, track_label) DO NOTHING
            """, (track_id, job_id, label, start_seconds, end_seconds,
                  metrics.get("meanSpeedRatio"), metrics.get("directionChangesPerSec"),
                  metrics.get("isolationSec"), metrics.get("surfaceTimePct"), metrics.get("bottomTimePct")))
            for event in fish.get("events") or []:
                event_id = uuid.uuid4()
                event_start = float(event.get("startSec") or 0)
                event_end = max(event_start, float(event.get("endSec") or event_start))
                behaviour = str(event.get("behaviour") or "Behaviour observation")[:160]
                cause = event.get("cause") or event.get("possibleCause")
                suggestion = event.get("suggestion")
                severity = str(event.get("severity") or "LOW").upper()
                if severity not in {"LOW", "MEDIUM", "HIGH"}:
                    severity = "LOW"
                conn.execute("""
                    INSERT INTO stress_events (id, user_id, tank_id, analysis_id, track_id, track_label,
                        start_seconds, end_seconds, behaviour, possible_cause, suggestion, severity,
                        resolved, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, FALSE, now())
                """, (event_id, job["user_id"], job["tank_id"], job_id, track_id, label,
                      event_start, event_end, behaviour, cause, suggestion, severity))
                message_parts = [behaviour]
                if cause:
                    message_parts.append("Possible cause: " + str(cause))
                if suggestion:
                    message_parts.append("Suggested action: " + str(suggestion))
                conn.execute("""
                    INSERT INTO notifications (id, user_id, analysis_id, event_id, notification_type,
                        title, message, created_at)
                    VALUES (%s, %s, %s, %s, 'BEHAVIOUR_EVENT', %s, %s, now())
                """, (uuid.uuid4(), job["user_id"], job_id, event_id,
                      "Observation recorded: " + behaviour[:120], " ".join(message_parts)))
        annotated_key = result.get("annotatedVideoKey")
        if annotated_key is not None and not str(annotated_key).startswith(f"analyses/{job_id}/"):
            raise ValueError("Annotated output key must remain inside this analysis object prefix")
        conn.execute("""
            UPDATE analyses
               SET status = 'DONE', progress = 100, result_json = %s,
                   annotated_object_key = %s, error_message = NULL, updated_at = now()
             WHERE id = %s AND status = 'RUNNING'
        """, (json.dumps(result), annotated_key, job_id))


def _parse_stream_fps(value: Any) -> float:
    """Parse FFprobe's rational frame-rate strings, returning zero when unavailable."""
    try:
        fps = float(Fraction(str(value)))
    except (ValueError, ZeroDivisionError, TypeError):
        return 0.0
    return fps if 0.5 <= fps <= 240.0 else 0.0


def _probe_video_info(video_path: Path) -> tuple[int, int, float]:
    """Read source dimensions and frame rate without decoding video frames."""
    completed = subprocess.run(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height,avg_frame_rate,r_frame_rate",
            "-of", "json", str(video_path),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=20,
    )
    streams = json.loads(completed.stdout).get("streams") or []
    if not streams:
        raise ValueError("Uploaded video has no readable video stream")
    stream = streams[0]
    width = int(stream.get("width") or 0)
    height = int(stream.get("height") or 0)
    if width <= 0 or height <= 0:
        raise ValueError("Uploaded video has invalid frame dimensions")
    if width > MAX_VIDEO_DIMENSION or height > MAX_VIDEO_DIMENSION or width * height > MAX_VIDEO_PIXELS:
        raise ValueError("Uploaded video exceeds the supported 4K resolution limit")

    source_fps = _parse_stream_fps(stream.get("avg_frame_rate"))
    if not source_fps:
        source_fps = _parse_stream_fps(stream.get("r_frame_rate"))
    return width, height, source_fps


def _probe_video_dimensions(video_path: Path) -> tuple[int, int]:
    """Backward-compatible dimensions-only wrapper around the richer FFprobe probe."""
    width, height, _source_fps = _probe_video_info(video_path)
    return width, height


def _get_processing_fps(source_fps: float) -> float:
    """Never create frames faster than the source; cap high-FPS clips at detector FPS."""
    if not 0.5 <= source_fps <= 240.0:
        return DETECTION_SAMPLE_FPS
    return min(source_fps, DETECTION_SAMPLE_FPS)


def prepare_video_for_detection(video_path: Path, temp_dir: Path) -> tuple[Path, float, float, float]:
    """Prepare only the frames the detector will inspect, retaining source-time mapping.

    The original upload remains untouched in object storage. FFmpeg uses one thread,
    drops excess frames before scaling, and creates a compact temporary inference copy.
    This avoids resizing and encoding every source frame when YOLO only samples 8 FPS.
    """
    # Do not hold ONNX Runtime's session while FFmpeg allocates decoder buffers.
    release_cached_detector()
    original_width, original_height, original_fps = _probe_video_info(video_path)
    prepared_path = temp_dir / "inference.mp4"
    scale_filter = (
        f"scale={DETECTION_MAX_SIDE}:{DETECTION_MAX_SIDE}:"
        "force_original_aspect_ratio=decrease:flags=bilinear"
    )
    # If source FPS is unknown, do not risk synthesizing duplicate frames.
    filter_arg = (
        f"fps={_get_processing_fps(original_fps):g},{scale_filter}"
        if original_fps > 0
        else scale_filter
    )
    try:
        subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
                "-threads", "1", "-i", str(video_path),
                "-vf", filter_arg,
                "-an", "-sn", "-dn",
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
                "-threads", "1", "-filter_threads", "1", "-fps_mode", "passthrough",
                str(prepared_path),
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=180,
        )
    except FileNotFoundError as error:
        raise RuntimeError("FFmpeg is required for memory-safe video analysis") from error
    except subprocess.CalledProcessError as error:
        message = (error.stderr or "FFmpeg could not prepare the video")[-500:]
        raise ValueError(f"Video preprocessing failed: {message}") from error

    if not prepared_path.is_file() or prepared_path.stat().st_size <= 0:
        raise ValueError("FFmpeg produced an empty detector input")
    prepared_width, prepared_height, prepared_fps = _probe_video_info(prepared_path)
    scale_x = original_width / prepared_width
    scale_y = original_height / prepared_height
    log.info(
        "Prepared detector input for %s: %sx%s @ %.3f FPS -> %sx%s @ %.3f FPS "
        "(coordinate scales %.4f x %.4f)",
        video_path.name, original_width, original_height, original_fps,
        prepared_width, prepared_height, prepared_fps, scale_x, scale_y,
    )
    return prepared_path, scale_x, scale_y, original_fps


def process_r2_detector(job: dict[str, Any]) -> None:
    """Download the immutable object-store upload and run ONNX detection."""
    total_started = time.perf_counter()
    job_id = str(job["id"])
    object_key = str(job["stored_filename"])
    head = s3.head_object(Bucket=R2_BUCKET, Key=object_key)
    actual_size = int(head["ContentLength"])
    if actual_size <= 0:
        raise ValueError("Uploaded video object is empty")

    mark_progress(job_id, 40)
    suffix = Path(object_key).suffix or ".video"
    with TemporaryDirectory(prefix="sundu-analysis-") as temp_dir:
        video_path = Path(temp_dir) / ("original" + suffix)
        download_started = time.perf_counter()
        s3.download_file(R2_BUCKET, object_key, str(video_path))
        download_seconds = time.perf_counter() - download_started
        if not video_path.is_file() or video_path.stat().st_size <= 0:
            raise ValueError("Uploaded video object download was empty")

        preprocess_started = time.perf_counter()
        detector_path, scale_x, scale_y, original_fps = prepare_video_for_detection(video_path, Path(temp_dir))
        preprocess_seconds = time.perf_counter() - preprocess_started

        inference_started = time.perf_counter()
        result = analyse_video_detections(
            detector_path,
            view_type=str(job["view_type"]),
            duration_hint=float(job["duration_seconds"]) if job["duration_seconds"] is not None else None,
            model_path=ONNX_MODEL_PATH,
            confidence=DETECTION_CONFIDENCE,
            iou=DETECTION_IOU,
            sample_fps=DETECTION_SAMPLE_FPS,
            original_fps=original_fps,
            coordinate_scale_x=scale_x,
            coordinate_scale_y=scale_y,
            on_progress=lambda value: mark_progress(job_id, value),
        )
        inference_seconds = time.perf_counter() - inference_started
        mark_progress(job_id, 95)

        persist_started = time.perf_counter()
        persist_result(job, result)
        persist_seconds = time.perf_counter() - persist_started

    log.info(
        "Analysis %s completed: bytes=%s download=%.2fs preprocess=%.2fs "
        "inference=%.2fs persist=%.2fs total=%.2fs",
        job_id, actual_size, download_seconds, preprocess_seconds, inference_seconds,
        persist_seconds, time.perf_counter() - total_started,
    )


def local_object_path(object_key: str) -> Any:
    # Resolve local object keys without traversal or symlink escape.
    from pathlib import Path

    root = Path(LOCAL_STORAGE_ROOT).resolve()
    candidate = (root / object_key).resolve()
    if candidate == root or not candidate.is_relative_to(root):
        raise ValueError("Invalid local storage object key")
    return candidate


def process_local_detector(job: dict[str, Any]) -> None:
    """Run the ONNX detector against an uploaded clip in the shared volume."""
    total_started = time.perf_counter()
    job_id = str(job["id"])
    path = local_object_path(str(job["stored_filename"]))
    if not path.is_file():
        raise FileNotFoundError("Uploaded video file is missing from local storage")
    actual_size = path.stat().st_size
    if actual_size <= 0:
        raise ValueError("Uploaded video object is empty")
    mark_progress(job_id, 40)

    with TemporaryDirectory(prefix="sundu-analysis-") as temp_dir:
        preprocess_started = time.perf_counter()
        detector_path, scale_x, scale_y, original_fps = prepare_video_for_detection(path, Path(temp_dir))
        preprocess_seconds = time.perf_counter() - preprocess_started

        inference_started = time.perf_counter()
        result = analyse_video_detections(
            detector_path,
            view_type=str(job["view_type"]),
            duration_hint=float(job["duration_seconds"]) if job["duration_seconds"] is not None else None,
            model_path=ONNX_MODEL_PATH,
            confidence=DETECTION_CONFIDENCE,
            iou=DETECTION_IOU,
            sample_fps=DETECTION_SAMPLE_FPS,
            original_fps=original_fps,
            coordinate_scale_x=scale_x,
            coordinate_scale_y=scale_y,
            on_progress=lambda value: mark_progress(job_id, value),
        )
        inference_seconds = time.perf_counter() - inference_started
    mark_progress(job_id, 95)

    persist_started = time.perf_counter()
    persist_result(job, result)
    persist_seconds = time.perf_counter() - persist_started
    log.info(
        "Analysis %s completed: bytes=%s preprocess=%.2fs inference=%.2fs "
        "persist=%.2fs total=%.2fs",
        job_id, actual_size, preprocess_seconds, inference_seconds, persist_seconds,
        time.perf_counter() - total_started,
    )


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
        if STORAGE_MODE == "local":
            process_local_detector(job)
        else:
            process_r2_detector(job)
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
    finally:
        # ONNX Runtime retains a sizable native arena after inference. Do not leave
        # that memory resident while the API handles unrelated uploads and requests.
        release_cached_detector()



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
    # Delete local media under the row lock so concurrent restores cannot race a purge.
    if STORAGE_MODE == "local":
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
                for row in cur.fetchall():
                    keys = [row["stored_filename"]]
                    if row["annotated_object_key"]:
                        keys.append(row["annotated_object_key"])
                    try:
                        for key in keys:
                            local_object_path(str(key)).unlink(missing_ok=True)
                    except Exception:
                        log.exception("Could not purge local recycle-bin media for %s", row["id"])
                        continue
                    cur.execute(
                        """
                        DELETE FROM analyses
                         WHERE id = %s AND status = 'DELETED' AND purge_at <= now()
                        """,
                        (row["id"],),
                    )
                    if cur.rowcount == 1:
                        log.info("Permanently purged local video analysis %s", row["id"])
        return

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
    log.info("Sundu inference daemon started (storage=%s, model=ONNX:%s, mode=DETECTOR_ONLY)", STORAGE_MODE, ONNX_MODEL_PATH)
    if not ONNX_MODEL_PATH.is_file():
        raise FileNotFoundError(f"Sundu ONNX model file is missing: {ONNX_MODEL_PATH}")
    last_cleanup = 0.0
    try:
        while running:
            try:
                now = time.monotonic()
                if now - last_cleanup >= CLEANUP_INTERVAL_SECONDS:
                    if STORAGE_MODE == "r2":
                        cleanup_expired_uploads()
                    cleanup_recycle_bin()
                    last_cleanup = now
                job = claim_one()
                if job is None:
                    wake_event.wait(POLL_SECONDS)
                    wake_event.clear()
                    continue
                process(job)
            except Exception:
                log.exception("Worker polling cycle failed")
                wake_event.wait(POLL_SECONDS)
                wake_event.clear()
    finally:
        if _database_pool is not None:
            _database_pool.close()
            _database_pool = None
        log.info("Sundu inference daemon stopped")


if __name__ == "__main__":
    main()
