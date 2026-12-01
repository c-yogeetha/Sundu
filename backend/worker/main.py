from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any
from fastapi import BackgroundTasks, FastAPI, HTTPException
from pydantic import BaseModel, Field
import json

app = FastAPI(title="Sundu Mock Inference Worker", version="0.1.0")
JOBS: dict[str, dict[str, Any]] = {}
LOCK = Lock()

class JobRequest(BaseModel):
    jobId: str
    videoPath: str
    viewType: str = Field(pattern="^(side|top)$")
    tankInfo: dict[str, Any] = {}

def run_mock(job_id: str, request: JobRequest) -> None:
    # Deliberately returns no invented fish detections. This keeps the web/API
    # integration testable until the user's real ONNX model is supplied.
    result = {
        "mode": "MOCK_NO_MODEL",
        "durationSec": None,
        "fps": None,
        "viewType": request.viewType,
        "fish": [],
        "warnings": [
            "Mock worker only: no fish detection or stress analysis was performed.",
            "Connect a validated ONNX model to enable real video analysis."
        ],
        "generatedAt": datetime.now(timezone.utc).isoformat(),
    }
    folder = Path(request.videoPath).parent / "jobs" / job_id
    folder.mkdir(parents=True, exist_ok=True)
    result_path = folder / "result.json"
    result_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    with LOCK:
        JOBS[job_id] = {"status": "DONE", "progress": 100, "result": result, "resultPath": str(result_path)}

@app.get("/health")
def health():
    return {"status": "ok", "service": "mock-worker", "modelLoaded": False}

@app.post("/jobs", status_code=202)
def create_job(request: JobRequest, background: BackgroundTasks):
    if not Path(request.videoPath).is_file():
        raise HTTPException(status_code=404, detail="Uploaded video file not found in shared storage")
    with LOCK:
        if request.jobId in JOBS:
            return {"jobId": request.jobId, **JOBS[request.jobId]}
        JOBS[request.jobId] = {"status": "QUEUED", "progress": 0}
    background.add_task(run_mock, request.jobId, request)
    return {"jobId": request.jobId, "status": "QUEUED", "progress": 0}

@app.get("/jobs/{job_id}")
def get_job(job_id: str):
    with LOCK:
        job = JOBS.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    return {"jobId": job_id, **job}
