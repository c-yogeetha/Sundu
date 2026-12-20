from __future__ import annotations

import hmac
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any
from uuid import UUID

from fastapi import BackgroundTasks, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Sundu Mock Inference Worker", version="0.2.0")
JOBS: dict[str, dict[str, Any]] = {}
LOCK = Lock()
STORAGE_ROOT = Path(os.getenv("LOCAL_STORAGE_ROOT", "/storage")).resolve()
WORKER_API_TOKEN = os.getenv("WORKER_API_TOKEN", "")
MAX_RETAINED_JOBS = 1000


class JobRequest(BaseModel):
    jobId: UUID
    videoPath: str = Field(min_length=1, max_length=4096)
    viewType: str = Field(pattern="^(side|top)$")
    tankInfo: dict[str, Any] = Field(default_factory=dict)


def require_worker_token(x_worker_token: str | None = Header(default=None)) -> None:
    if not WORKER_API_TOKEN:
        raise HTTPException(status_code=503, detail="Worker API token is not configured")
    if not x_worker_token or not hmac.compare_digest(x_worker_token, WORKER_API_TOKEN):
        raise HTTPException(status_code=401, detail="Unauthorized")


def resolve_video_path(raw_path: str) -> Path:
    candidate = Path(raw_path).resolve()
    if candidate == STORAGE_ROOT or not candidate.is_relative_to(STORAGE_ROOT):
        raise HTTPException(status_code=400, detail="Video path is outside the shared storage root")
    if not candidate.is_file():
        raise HTTPException(status_code=404, detail="Uploaded video file not found in shared storage")
    return candidate


def run_mock(job_id: str, request: JobRequest) -> None:
    # Deliberately returns no invented fish detections. This remains a test-only mock.
    result = {
        "mode": "MOCK_NO_MODEL",
        "durationSec": None,
        "fps": None,
        "viewType": request.viewType,
        "fish": [],
        "warnings": [
            "Mock worker only: no fish detection or stress analysis was performed.",
            "Connect a validated ONNX model to enable real video analysis.",
        ],
        "generatedAt": datetime.now(timezone.utc).isoformat(),
    }
    folder = (STORAGE_ROOT / "jobs" / job_id).resolve()
    if not folder.is_relative_to(STORAGE_ROOT):
        raise ValueError("Invalid job output path")
    folder.mkdir(parents=True, exist_ok=True)
    result_path = folder / "result.json"
    result_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    with LOCK:
        JOBS[job_id] = {"status": "DONE", "progress": 100, "result": result, "resultPath": str(result_path)}


@app.get("/health")
def health():
    return {"status": "ok", "service": "mock-worker", "modelLoaded": False}


@app.post("/jobs", status_code=202)
def create_job(
    request: JobRequest,
    background: BackgroundTasks,
    x_worker_token: str | None = Header(default=None),
):
    require_worker_token(x_worker_token)
    video_path = resolve_video_path(request.videoPath)
    job_id = str(request.jobId)
    with LOCK:
        if job_id in JOBS:
            return {"jobId": job_id, **JOBS[job_id]}
        if len(JOBS) >= MAX_RETAINED_JOBS:
            evictable = next((key for key, value in JOBS.items() if value.get("status") in {"DONE", "FAILED"}), None)
            if evictable is None:
                raise HTTPException(status_code=503, detail="Worker job capacity is full")
            JOBS.pop(evictable, None)
        JOBS[job_id] = {"status": "QUEUED", "progress": 0}
    background.add_task(run_mock, job_id, request)
    return {"jobId": job_id, "status": "QUEUED", "progress": 0}


@app.get("/jobs/{job_id}")
def get_job(job_id: UUID, x_worker_token: str | None = Header(default=None)):
    require_worker_token(x_worker_token)
    key = str(job_id)
    with LOCK:
        job = JOBS.get(key)
    if job is None:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    return {"jobId": key, **job}
