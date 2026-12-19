# Sundu ML Integration Contract

**Status:** Updated 19 December 2026. The PostgreSQL worker now runs the V3 CPU ONNX detector in `DETECTOR_ONLY` mode for local and R2 storage adapters. ByteTrack, stable identities, behaviour scoring, suggestions, crops and annotated video remain unimplemented. The standalone FastAPI test adapter still returns MOCK_NO_MODEL.

## 1. End-to-end data path

1. The signed-in user uploads an MP4, MOV or WebM clip against an owned tank.
2. The Spring API validates metadata, size and duration, then creates an analysis record.
3. The worker processes the analysis asynchronously.
4. The worker stores one JSON result against the analysis and updates its status/progress.
5. The frontend reads status from GET /api/analyses/{analysisId}, then reads the result from GET /api/analyses/{analysisId}/result.
6. Track rows, behaviour-event rows and notifications are exposed through their own API resources.

The local setup and R2 adapter use the same PostgreSQL-polling Python daemon. Local mode reads the shared Docker volume; R2 mode downloads the immutable object to temporary storage. Both call the V3 ONNX detector and persist a clearly labelled DETECTOR_ONLY result.

## 2. Local Codespaces worker adapter (currently running)

The local Spring API validates the multipart upload, writes the video to the shared /storage volume, and commits an analyses row with status QUEUED. It does not send a transient HTTP job request. The local daemon polls PostgreSQL, claims one queued row with FOR UPDATE SKIP LOCKED, increments attempt_count, and changes status to RUNNING. It resolves stored_filename under LOCAL_STORAGE_ROOT=/storage, rejects path traversal or symlink escape, checks that the file exists and is non-empty, runs sampled-frame ONNX inference and writes the DETECTOR_ONLY result and terminal DONE status back to PostgreSQL.

The frontend reads status and result directly from the Spring API, which reads the persisted analysis row. The queue and job state survive worker restarts. A job interrupted while RUNNING can be reclaimed after the stale-job timeout while its persisted attempt budget remains. Local recycle-bin media is removed by the same daemon after its seven-day retention.

## 3. Production worker adapter (implemented, but not deployed)

The same backend/worker/worker_daemon.py process, configured with STORAGE_MODE=r2, runs in the future cloud deployment. It:
- polls PostgreSQL for QUEUED analyses and claims work using FOR UPDATE SKIP LOCKED;
- reads the immutable original object key from the analysis row and checks its presence/size in R2;
- persists status, progress, result JSON and relational records to PostgreSQL;
- applies a persisted retry budget and stale-job recovery;
- handles expired upload intents and seven-day recycle-bin cleanup.

In local mode, `process_local_detector()` reads the video from the shared Docker volume. In R2 mode, `process_r2_detector()` checks and downloads the object to a temporary directory, runs inference, then removes the temporary file. Both run `video_inference.analyse_video_detections()` with the packaged V3 ONNX model. The R2 credentials and deployed daemon have not been configured or verified.

## 4. Result JSON consumed by the API and frontend

The frontend's current TypeScript shape is AnalysisResult in src/lib/api.ts:

    {
      "mode": "DETECTOR_ONLY",
      "durationSec": 12.0,
      "fps": 30.0,
      "viewType": "side",
      "fish": [],
      "detectionSummary": {
        "sampledFrames": 96,
        "framesWithDetections": 42,
        "totalBoxes": 57,
        "peakBoxesPerFrame": 2,
        "meanBoxesPerSampledFrame": 0.5938,
        "meanDetectionConfidence": 0.78,
        "sampleFps": 8.0,
        "confidenceThreshold": 0.5,
        "iouThreshold": 0.6
      },
      "detectionFrames": [],
      "warnings": [
        "Object detection only; stable fish identities and behaviour analysis are not enabled."
      ],
      "generatedAt": "2026-12-19T00:00:00Z"
    }

The example above is illustrative. Current mock warning text is defined in backend/worker/result_contract.py for daemon processing; backend/worker/main.py remains a standalone legacy FastAPI test adapter.

### Top-level fields

| Field | Current contract | Meaning |
| --- | --- | --- |
| mode | string | `DETECTOR_ONLY` for the active object-detection stage; the legacy standalone test adapter still uses `MOCK_NO_MODEL`. |
| durationSec | number or null | Measured clip duration in seconds. |
| fps | number or null | Source/processing frame rate when measured. |
| viewType | side or top | User-selected camera view. |
| fish | array | Stable fish/track observations. It remains empty in DETECTOR_ONLY mode until ByteTrack links frame detections. |
| warnings | string array | Quality, coverage and model limitations to show the user. |
| generatedAt | ISO-8601 timestamp | UTC result generation time. |
| detectionSummary | optional object | Sampled frame count, frames with at least one detection, total boxes, peak boxes per frame, mean confidence, sample rate and configured thresholds. |
| detectionFrames | optional array | Per-frame target-fish boxes in original-frame pixel coordinates; each entry has frameIndex, timeSec, detectionCount and boxes. At most 50 boxes per sampled frame are returned to bound result size. |
| modelVersion | optional string | Detector artifact version identifier (`sundu-yolo11n-v3`). |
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

- The active local and R2 worker code paths use a durable PostgreSQL queue and V3 ONNX `DETECTOR_ONLY` results.
- The R2 storage mode and deployed daemon have not been configured or verified; code exists, but the production deployment is not yet proven.
- The active worker samples video frames and executes ONNX inference. Stable tracking, behaviour metrics, care suggestions, crops and annotated video are not implemented.
- tracks.fish_id is currently persisted as NULL. Track labels are not automatically linked to the user's fish records.
- stressScore, verdict, metrics, and faceCrop remain in result JSON; the relational mapping currently writes track metrics, tracks, events and notifications. It does not persist a separate calibrated score column.
- No model, weights, detector class map, tracker configuration, behaviour thresholds or validated score interpretation are supplied by this backend branch.
- The backend does not claim veterinary diagnosis.

## 7. Handoff sequence when the model is ready

1. Integrate ByteTrack to map per-frame detections to stable fish track IDs and validate ID switches/track fragmentation on real aquarium clips.
2. Calculate only behaviour metrics whose definitions, camera-view applicability and limitations are documented; do not infer stress from raw detections.
3. Define conservative behaviour rules and user suggestions using separately validated evidence. Keep scores/verdicts out until calibrated and tested.
4. Add optional annotated video/crop generation under the analysis-specific object prefix, then add owner-checked media retrieval tests.
5. Run a real uploaded-video end-to-end test through the actual local worker and, separately, the configured R2/Vercel deployment. Verify persisted results and frontend rendering.

The backend is prepared to accept model results in this shape, but real inference and scientific validation remain separate work.

## 8. Previous detector candidate v2 (18 December 2026)

A first candidate artifact is now stored at ml-artifacts/v2/. Both YOLO26n and YOLO11n were trained for 100 epochs; YOLO11n was selected because its held-out aquarium exam mAP was slightly higher. The package contains best.onnx, best.pt, the NumPy/OpenCV/ONNX Runtime decoder, the model contract, dataset manifest, metrics and SHA-256 checksums.

This was the first artifact-only handoff. Its worker placeholder was later replaced by the V3 detector-only path described in section 10. The model detects the single class fish only. It does not track fish across frames, calculate behaviour metrics, classify stress, or diagnose disease.

QUALITY WARNING: the ordinary test split looked much stronger than the separate 454-image hand-labelled aquarium exam. The selected YOLO11n achieved exam mAP50 0.2285 and mAP50–95 0.1103. At confidence 0.30, the exam threshold sweep had precision 0.3296, recall 0.2465 and a false-alarm rate of 0.7467 across 304 negative images. This is not adequate for a production aquarium detector. Treat it as an integration candidate for controlled experiments only, and do not display stress scores or behavioural conclusions from detections without a separate, validated tracking/rules pipeline.

The Kaggle run reported 40/40 identical detection counts between ONNX and PyTorch and 40/40 identical counts between the worker decoder and Ultralytics (mean IoU 1.000). A local CPU smoke test also confirmed ONNX session loading and the expected (N, 5) output shape. These checks establish runtime/decoder consistency, not domain-level detection accuracy.

Before enabling this model in the worker, run the integration sequence in section 7 and add fixtures from representative aquarium videos. The model confidence threshold is not a stress threshold.

## 9. Updated Claude Stage 1 / Stage 2 acceptance gap

The v2 candidate does not satisfy the updated Claude Stage 1 judge-set requirement. The exact sources goldfish-e66xa, goldfish-aivvq, and the public Aquarium judge set do not appear by those identifiers in ml-artifacts/v2/dataset_manifest.csv. The existing 454-image hf_aquarium_qlnqy exam source must not be assumed equivalent without provenance proof. The v2 manifest shows Kaggle Fish 13 Species, Kaggle DeepFish and HF Peixos for train/val/test, with hf_aquarium_qlnqy in exam only.

The optional Fraunhofer HHI clips were not evaluated; check licensing and attribution before use. Stage 2 final retraining with the three judge datasets moved into teaching has not been performed. See ml-artifacts/v2/CLAUDE_STAGE1_GAP.md for the dataset counts and exact requested corrections. Do not claim the updated Claude Stage 1/Stage 2 plan is complete.


## 10. V3 detector-only worker integration (19 December 2026)

The active PostgreSQL daemon now uses `backend/worker/video_inference.py` and the existing NumPy/OpenCV/ONNX Runtime decoder. The V3 ONNX model is packaged at `backend/worker/models/best.onnx`; it must match the canonical artifact at `ml-artifacts/v3/release/best.onnx` (SHA-256 `ef3f321803746c67aa8bfb4b15806e8e359b1839d17a386a68bf7392ff1d90be`). The daemon is configured with `SUNDU_DETECTION_CONFIDENCE=0.50`, `SUNDU_DETECTION_IOU=0.60` and `SUNDU_DETECTION_SAMPLE_FPS=8` by default.

Local mode reads the uploaded video under `/storage`. R2 mode downloads the immutable source object to a temporary directory and deletes that temporary copy after inference. Both paths decode frames, sample at approximately 8 FPS, run the V3 ONNX detector, and persist a JSON result in the existing analysis row. The frontend renders sampled frames, positive frames, total detections, peak fish count and mean confidence. No raw frame images are returned.

The result mode is `DETECTOR_ONLY`; `fish` remains an empty array until ByteTrack assigns stable track IDs. The optional `detectionSummary` and `detectionFrames` fields are frame-level detections and must not be treated as identities, tracks, stress scores, or care recommendations. No tracks, stress_events or notifications are inserted by this stage.

The model artifact itself has been evaluated on a group-held-out 453-image test split; however, video worker integration still requires an end-to-end run with a real uploaded aquarium video. The Vercel Daemon, R2 credentials, cloud CPU/memory use and production upload flow have not yet been deployed or verified.

Next: add ByteTrack and track-quality diagnostics, then calculate behaviour features only after stable tracks are available. Keep tracker metrics and behaviour-rule validation separate from detector metrics.
