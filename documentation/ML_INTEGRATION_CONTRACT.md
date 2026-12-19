# Sundu ML Integration Contract

**Status:** Backend-side integration contract for the local-first SIP implementation, 12 December 2026.

This document separates the interface that already exists from the inference work that has not been implemented. The current workers return MOCK_NO_MODEL; they do not detect fish, calculate behaviour scores, create crops, or generate annotated video.

## 1. End-to-end data path

1. The signed-in user uploads an MP4, MOV or WebM clip against an owned tank.
2. The Spring API validates metadata, size and duration, then creates an analysis record.
3. The worker processes the analysis asynchronously.
4. The worker stores one JSON result against the analysis and updates its status/progress.
5. The frontend reads status from GET /api/analyses/{analysisId}, then reads the result from GET /api/analyses/{analysisId}/result.
6. Track rows, behaviour-event rows and notifications are exposed through their own API resources.

The local Codespaces setup and the future R2 deployment run the same PostgreSQL-polling Python daemon with different storage adapters. Local mode reads from the shared Docker volume; R2 mode checks the immutable object in Cloudflare R2. Both currently use a clearly labelled mock result.

## 2. Local Codespaces worker adapter (currently running)

The local Spring API validates the multipart upload, writes the video to the shared /storage volume, and commits an analyses row with status QUEUED. It does not send a transient HTTP job request. The local daemon polls PostgreSQL, claims one queued row with FOR UPDATE SKIP LOCKED, increments attempt_count, and changes status to RUNNING. It resolves stored_filename under LOCAL_STORAGE_ROOT=/storage, rejects path traversal or symlink escape, checks that the file exists and is non-empty, and writes the MOCK_NO_MODEL result and terminal DONE status back to PostgreSQL.

The frontend reads status and result directly from the Spring API, which reads the persisted analysis row. The queue and job state survive worker restarts. A job interrupted while RUNNING can be reclaimed after the stale-job timeout while its persisted attempt budget remains. Local recycle-bin media is removed by the same daemon after its seven-day retention.

## 3. Production worker adapter (implemented, but not deployed)

The same backend/worker/worker_daemon.py process, configured with STORAGE_MODE=r2, runs in the future cloud deployment. It:
- polls PostgreSQL for QUEUED analyses and claims work using FOR UPDATE SKIP LOCKED;
- reads the immutable original object key from the analysis row and checks its presence/size in R2;
- persists status, progress, result JSON and relational records to PostgreSQL;
- applies a persisted retry budget and stale-job recovery;
- handles expired upload intents and seven-day recycle-bin cleanup.

In local mode, process_local_mock() checks the file on the shared Docker volume. In R2 mode, process_mock() checks the object with head_object(). Both return MOCK_NO_MODEL. Neither mode currently downloads/decodes video frames or runs inference. The model integration point is the worker processing function, followed by the existing result-persistence path. Cloud credentials, R2, and the deployed daemon have not been configured or verified.

## 4. Result JSON consumed by the API and frontend

The frontend's current TypeScript shape is AnalysisResult in src/lib/api.ts:

    {
      "mode": "MOCK_NO_MODEL",
      "durationSec": 12.0,
      "fps": null,
      "viewType": "side",
      "fish": [],
      "warnings": [
        "No fish detection or stress analysis was performed."
      ],
      "generatedAt": "2026-12-12T00:00:00Z"
    }

The example above is illustrative. Current mock warning text is defined in backend/worker/result_contract.py for daemon processing; backend/worker/main.py remains a standalone legacy FastAPI test adapter.

### Top-level fields

| Field | Current contract | Meaning |
| --- | --- | --- |
| mode | string | MOCK_NO_MODEL while mock mode is active. The architecture document uses ONNX_RULES as the target real-model mode label. |
| durationSec | number or null | Measured clip duration in seconds. |
| fps | number or null | Source/processing frame rate when measured. |
| viewType | side or top | User-selected camera view. |
| fish | array | Fish/track observations. Empty array is correct when no validated detection exists. |
| warnings | string array | Quality, coverage and model limitations to show the user. |
| generatedAt | ISO-8601 timestamp | UTC result generation time. |
| annotatedVideoKey | optional string | Object key for an annotated output stored under this analysis. |

### Fish entry

Each fish[] entry is consumed using this structure:

    {
      "id": "Fish_1",
      "stressScore": 0.0,
      "verdict": "REVIEW",
      "metrics": {
        "meanSpeedRatio": 0.14,
        "directionChangesPerSec": 1.2,
        "isolationSec": 3.5,
        "surfaceTimePct": 12.0,
        "bottomTimePct": 5.0
      },
      "startSec": 0.0,
      "endSec": 12.0,
      "events": [
        {
          "startSec": 2.0,
          "endSec": 5.0,
          "behaviour": "Repeated rapid direction changes",
          "cause": "Possible environmental disturbance",
          "suggestion": "Review water conditions",
          "severity": "MEDIUM"
        }
      ],
      "faceCrop": "Fish_1.jpg"
    }

The numbers above are structural examples only; they are not calibrated outputs or recommended thresholds.

| Field | Consumer / persistence behaviour |
| --- | --- |
| id | Stable human-readable track label within the clip, e.g. Fish_1. It becomes the track label. |
| stressScore | Optional numeric value kept in result JSON and displayed as a “Behaviour score”. The scale, interpretation, calibration and threshold must be supplied and documented by the ML/rules work; the backend does not define them. |
| verdict | Optional string displayed by the frontend. Its allowed values and user-facing meaning must be documented with the model/rules version. |
| metrics | Optional numeric/null values. The daemon maps the exact keys shown above to the track table columns. |
| startSec, endSec | Optional track interval in seconds; the daemon defaults missing start to zero and missing end to clip duration. |
| events | Optional list of observations associated with this fish track. |
| faceCrop | Optional crop object name or path ending with the object filename. The frontend extracts the filename and requests it from the analysis-scoped crop endpoint. |

The backend currently maps metrics as follows:

| JSON key | PostgreSQL column |
| --- | --- |
| meanSpeedRatio | tracks.mean_speed_ratio |
| directionChangesPerSec | tracks.direction_changes_per_sec |
| isolationSec | tracks.isolation_seconds |
| surfaceTimePct | tracks.surface_time_pct |
| bottomTimePct | tracks.bottom_time_pct |

The names are part of the current implementation. Document the actual computation, unit, camera-view applicability and missing-value behaviour before treating any metric as scientifically meaningful.

### Event entry

Each fish[].events[] item is persisted as a stress_events row and produces a notification:

| JSON key | Rule |
| --- | --- |
| startSec / endSec | Seconds from the start of the uploaded clip. Start must be non-negative; end must not precede start. |
| behaviour | Short descriptive label, max 160 characters in the event table. |
| cause | Optional explanatory text; possibleCause is also accepted by the current daemon for compatibility. |
| suggestion | Optional suggested observation/action, not a veterinary diagnosis. |
| severity | LOW, MEDIUM or HIGH; invalid/missing values currently fall back to LOW. |

The result JSON is retained as supplied, while event values are separately stored for filtering and review. The frontend reads these records from GET /api/events?analysisId={analysisId}. The events UI must remain phrased as observations, not veterinary diagnosis.

## 5. Generated object keys

All generated objects must be scoped beneath the analysis-specific object prefix.

- Annotated video: annotatedVideoKey must begin with analyses/{analysisId}/. The worker rejects a key outside this prefix.
- Fish crop: store the object beneath analyses/{analysisId}/crops/{filename}. The result's faceCrop should end with that exact filename. The authenticated API signs a short-lived read URL for the analysis-scoped crop path.
- Original video: its immutable final R2 key is recorded in analyses.stored_filename after the upload-intent completion step.

Never return a public permanent URL or a local filesystem path for generated production assets. Return the relative object key; the authenticated API supplies the short-lived URL after checking analysis ownership.

## 6. Important current limitations

- The local and R2 workers both use a durable PostgreSQL queue and mock-only results.
- The R2 storage mode and deployed daemon have not been configured or verified.
- The production daemon currently checks R2 object metadata; it does not yet download frames or execute an ONNX model.
- tracks.fish_id is currently persisted as NULL. Track labels are not automatically linked to the user's fish records.
- stressScore, verdict, metrics, and faceCrop remain in result JSON; the relational mapping currently writes track metrics, tracks, events and notifications. It does not persist a separate calibrated score column.
- No model, weights, detector class map, tracker configuration, behaviour thresholds or validated score interpretation are supplied by this backend branch.
- The backend does not claim veterinary diagnosis.

## 7. Handoff sequence when the model is ready

1. Agree the model output fields, score scale, verdict vocabulary, metrics and warning policy with an example generated by the trained model.
2. Add video download/decode and ONNX inference to the production worker processing function. Keep inference separate from PostgreSQL/R2 orchestration so it can also be called from a local test adapter.
3. Map detector outputs to stable fish track IDs; calculate only metrics whose definitions and limitations are documented.
4. Produce the result object described above, plus annotated video/crop objects within the analysis prefix where available.
5. Run the existing worker persistence tests and add fixtures from the actual model output. Verify tracks, events and notifications in PostgreSQL.
6. Run an end-to-end test with a known video and compare the returned JSON, crops and annotated video against the model's offline evaluation.

The backend is prepared to accept model results in this shape, but real inference and scientific validation remain separate work.

## 8. Trained detector candidate v2 (18 December 2026)

A first candidate artifact is now stored at ml-artifacts/v2/. Both YOLO26n and YOLO11n were trained for 100 epochs; YOLO11n was selected because its held-out aquarium exam mAP was slightly higher. The package contains best.onnx, best.pt, the NumPy/OpenCV/ONNX Runtime decoder, the model contract, dataset manifest, metrics and SHA-256 checksums.

This is an artifact handoff only. The worker still returns MOCK_NO_MODEL; the detector is not yet wired into local or production processing. The model detects the single class fish only. It does not track fish across frames, calculate behaviour metrics, classify stress, or diagnose disease.

QUALITY WARNING: the ordinary test split looked much stronger than the separate 454-image hand-labelled aquarium exam. The selected YOLO11n achieved exam mAP50 0.2285 and mAP50–95 0.1103. At confidence 0.30, the exam threshold sweep had precision 0.3296, recall 0.2465 and a false-alarm rate of 0.7467 across 304 negative images. This is not adequate for a production aquarium detector. Treat it as an integration candidate for controlled experiments only, and do not display stress scores or behavioural conclusions from detections without a separate, validated tracking/rules pipeline.

The Kaggle run reported 40/40 identical detection counts between ONNX and PyTorch and 40/40 identical counts between the worker decoder and Ultralytics (mean IoU 1.000). A local CPU smoke test also confirmed ONNX session loading and the expected (N, 5) output shape. These checks establish runtime/decoder consistency, not domain-level detection accuracy.

Before enabling this model in the worker, run the integration sequence in section 7 and add fixtures from representative aquarium videos. The model confidence threshold is not a stress threshold.

## 9. Updated Claude Stage 1 / Stage 2 acceptance gap

The v2 candidate does not satisfy the updated Claude Stage 1 judge-set requirement. The exact sources goldfish-e66xa, goldfish-aivvq, and the public Aquarium judge set do not appear by those identifiers in ml-artifacts/v2/dataset_manifest.csv. The existing 454-image hf_aquarium_qlnqy exam source must not be assumed equivalent without provenance proof. The v2 manifest shows Kaggle Fish 13 Species, Kaggle DeepFish and HF Peixos for train/val/test, with hf_aquarium_qlnqy in exam only.

The optional Fraunhofer HHI clips were not evaluated; check licensing and attribution before use. Stage 2 final retraining with the three judge datasets moved into teaching has not been performed. See ml-artifacts/v2/CLAUDE_STAGE1_GAP.md for the dataset counts and exact requested corrections. Do not claim the updated Claude Stage 1/Stage 2 plan is complete.
