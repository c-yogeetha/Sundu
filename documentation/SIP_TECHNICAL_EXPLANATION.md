# Sundu — SIP Technical Explanation and Architecture FAQ

**Prepared:** 12 December 2026
**Repository:** [c-yogeetha/Sundu](https://github.com/c-yogeetha/Sundu)
**Purpose:** A plain-language but technically accurate reference for SIP reviews, project demonstrations and implementation decisions.

> **Status warning:** This document was prepared on 12 December 2026. As of 19 December 2026, Sundu V3 ONNX fish detection has been integrated into the worker code in `DETECTOR_ONLY` mode. The R2/Vercel deployment has not been configured or verified, and ByteTrack/behaviour analysis is still pending. Historical sections below are being updated incrementally.

## 1. Sundu in one minute

Sundu is a goldfish-first, uploaded-video behaviour-observation application.

A user can create an account, organise aquariums (called **tanks** in the application), add fish records and care notes, upload a short video linked to a tank, and manage video records and storage.

The future computer-vision pipeline will detect fish in the uploaded video, track each fish within that video, measure its movement and apply transparent rules to identify **possible stress indicators**. It is not a veterinary diagnostic system and it does not monitor a live camera.

### What works without AI

The application can still provide useful organisation and record-keeping features without a trained model:

- Account registration, login and logout.
- Tank creation, editing, deletion (subject to retained video records), and tank details.
- Fish records, names, notes and archive actions.
- Video selection, upload-intent creation, file validation and upload progress.
- Analysis records and their processing states.
- Storage usage, available quota, recycle-bin listing, restore and eventual purge.
- UI areas for analysis results, behaviour events and notifications.

**What it cannot currently do:** recognise fish in the video, assign real detections or tracks, calculate behaviour scores, create fish crops, or generate an annotated video. Those outputs must not be fabricated.

## 2. The system in ordinary language

The system has five main responsibilities:

1. **Frontend:** The website and the signed-in application the user interacts with.
2. **Backend API:** Checks requests, applies business rules, authenticates users and talks to the database and storage.
3. **Database:** Stores structured information and the queue of videos waiting to be processed.
4. **Object storage:** Stores the actual video and image files.
5. **Background worker:** Picks up queued videos and performs work without holding a user's web request open.

These responsibilities can run on one hosting provider or be split across providers. They are separate responsibilities, not necessarily separate companies.

## 3. Current intended architecture

```text
Browser
  |
  v
Cloudflare Pages
React + TypeScript + Vite (frontend)
  |
  +-- /api/* requests
  v
Cloudflare Pages Function
(same-origin API proxy)
  |
  v
Backend hosting (currently configured for Vercel)
  |
  +-- Spring Boot API / Java 21
  |      |
  |      +---- PostgreSQL
  |      |
  |      +---- creates presigned R2 upload URLs
  |
  +-- Python analysis Daemon
         |
         +---- polls PostgreSQL for queued jobs
         |
         +---- reads source video from Cloudflare R2
         |
         +---- future: OpenCV -> YOLO/ONNX -> ByteTrack -> behaviour rules
         |
         +---- writes output media to R2
         +---- writes results/status to PostgreSQL

Kaggle: offline model training (not a production web service)
```

### Does AI need a completely separate hosting provider?

Not necessarily.

The Python worker is a separate **process/service**, but it can be hosted by the same provider that hosts the Spring Boot API.

With the current Vercel design:
- Cloudflare Pages hosts the frontend.
- A Vercel Service hosts the Spring Boot API.
- A Vercel Daemon hosts the Python worker.
- PostgreSQL and R2 are external managed services.
- Kaggle is used separately for offline model training.

There is no extra “AI server” required just because the worker runs AI inference. The worker itself is the compute process that runs the inference libraries and model.

If the selected hosting provider cannot provide sufficient CPU/RAM, the worker can later move to a dedicated compute host without rewriting the frontend or the main API.

## 4. What is locally connected and what still needs external setup

The backend is integrated locally in GitHub Codespaces. A deployed cloud backend is a separate step: local integration has been tested against PostgreSQL 17 and the Python PostgreSQL-polling worker, but external credentials and cloud services are not configured.

### Implemented in the repository

- Spring Boot API foundation: authentication, tanks, fish records, upload intents, analysis records, storage endpoints and related controllers.
- PostgreSQL schema migrations V1–V6.
- Python job-polling Daemon and job recovery code.
- Cloudflare R2 storage adapter and presigned-upload flow.
- Typed frontend API client and frontend integration with those API routes.
- Cloudflare Pages Function that forwards `/api/*` requests.

### External setup still required

The following services/configuration have not been provisioned and verified for Sundu:

- A reachable PostgreSQL database and its connection credentials.
- A private Cloudflare R2 bucket and bucket-scoped access keys.
- A deployed Spring Boot API.
- A deployed Python worker/Daemon.
- Backend secrets such as `JWT_SECRET`, cookie settings and frontend origin.
- Cloudflare Pages environment variable `SUNDU_API_ORIGIN`, pointing to the deployed API.

The public Pages website currently returns HTTP 503 for `/api/auth/csrf` because `SUNDU_API_ORIGIN` is not configured. This is an expected “backend origin missing” response from the proxy, not proof that the Spring Boot API is already reachable.

### Why a full integration test has not been possible in the current workspace

On 12 December 2026, the local end-to-end path was exercised in GitHub Codespaces using Docker Compose, PostgreSQL 17, the Spring API and the PostgreSQL-polling Python worker. Flyway V1–V6 applied successfully. Registration/login, tank/fish lifecycle and ownership, synthetic WebM upload, video validation, mock result retrieval, local video playback, and recycle-bin delete/restore were tested. The 45 Java tests, 17 Python tests and 4 Chromium browser journeys passed. No live R2 bucket or cloud deployment credentials are configured, so the direct-to-R2 and production Daemon paths remain unverified.

The local mock journey is integration-tested at the HTTP/database level. The cloud journey remains separate:
register -> login -> create tank -> upload bytes to R2 -> verify/queue video -> production Daemon claims it -> result is saved -> deployed frontend reads result.

Do not call the cloud journey integration-tested until it has been run against actual PostgreSQL and R2 resources.

## 5. Upload limits and why they exist

The current upload intent code enforces these product limits:

| Constraint | Current setting |
|---|---:|
| Accepted video formats | MP4, MOV, WebM |
| Maximum size of one video | 50 MiB (displayed in the UI as 50 MB) |
| Maximum duration of one video | 60 seconds |
| Default storage quota per account | 500 MiB |
| Upload-intent rate limit | 5 upload intents per user in a rolling 10-minute window |
| Recycle-bin retention | 7 days before permanent purge |

The rate-limit check counts recent analysis/upload-intent records. It is not a daily upload allowance.

The 500 MiB quota is an **application-level per-user quota**. It is not a Cloudflare R2-imposed quota. The current quota calculation includes videos that are in the recycle bin until their objects are physically purged; moving a video to the recycle bin does not immediately free the bytes.

### Why 50 MiB and 60 seconds?

These are initial product/workload limits, not physical limits imposed by PostgreSQL or R2.

Short, bounded clips make the initial CPU processing cost, storage usage, upload time and queue delay more predictable. The system should benchmark the trained detector on actual clips before increasing the limit. If processing is consistently fast and affordable, the limits can be raised deliberately.

The limits must be reviewed together:
- Larger files increase storage and upload time.
- Longer videos produce more frames and longer inference time.
- Higher frame-sampling rates improve temporal detail but increase compute.

## 6. PostgreSQL versus Cloudflare R2

### What exactly is Cloudflare R2?

Cloudflare R2 is **cloud object storage**. It stores files as objects inside named storage containers called **buckets**. It is compatible with the Amazon S3 API, which allows S3-compatible software libraries to communicate with it.

R2 is not a relational database and it does not run the AI model.

For Sundu:

- R2 stores the original uploaded MP4/MOV/WebM bytes.
- R2 can store generated annotated MP4 files and fish-crop images.
- R2 can also store a private exported model artefact, if the model is deployed from object storage.
- PostgreSQL stores the user's records, filename, file size, tank ID, object key, upload status, job status, timestamps, errors and result metadata.

Example:

```text
PostgreSQL row:
  analysis_id = 8f...
  user_id = 12...
  tank_id = 91...
  filename = sundu-swimming.mp4
  object_key = analyses/8f.../original.mp4
  size = 28 MB
  status = QUEUED

Cloudflare R2:
  bucket: sundu-private-media
  object: analyses/8f.../original.mp4
  bytes: [the actual video file]
```

The database row points to the object. It does not contain the full video bytes in this design.

### Is the video processed inside R2?

No. R2 stores and returns the video bytes. The Python worker does the processing.

The planned real-inference path is:
1. Read the original object from R2.
2. Download it to temporary worker storage.
3. Decode and process the video with the validated model and behaviour rules.
4. Upload generated output media back to R2.
5. Save result metadata and status in PostgreSQL.

The active worker code now downloads the immutable R2 object to temporary worker storage (or reads the local shared-volume file), decodes it with OpenCV, samples frames and runs the Sundu V3 ONNX detector. It persists a `DETECTOR_ONLY` result with frame-scoped boxes and summary counts. The R2/Vercel deployment and credentials remain unconfigured/unverified. No stable tracks or behaviour metrics are produced yet.

### Does R2 have limits or costs?

R2 is usage-priced rather than giving each Sundu user an unlimited private bucket.

Cloudflare's R2 pricing page, checked 11 December 2026, lists a Standard-storage free allowance of:
- 10 GB-month storage.
- 1 million Class A operations per month.
- 10 million Class B operations per month.
- No egress charge for internet data transfer.

The R2 pricing page also announces that Standard storage pricing changes for new pay-as-you-go subscriptions on or after 1 January 2027: from $0.015 to $0.0185 per GB-month. Operation prices remain $4.50 per million Class A operations and $0.36 per million Class B operations. Verify the current pricing page before provisioning or forecasting costs.

Reference: https://developers.cloudflare.com/r2/pricing/

The separate **500 MiB per-user Sundu quota** is enforced by our application. It limits each user's video library even if the R2 account has more capacity available.

### Can users be warned when storage is full?

Yes. The current UI displays used, available and total quota. If a new upload would exceed the user's quota, the API rejects the upload with an insufficient-storage response and the UI can display that error.

Email is technically possible, but **email alerts are not integrated yet**. To send them, Sundu needs a transactional email provider (for example, Amazon SES, Resend or Postmark), a verified sender/domain, API credentials and a backend notification component.

A sensible policy would be to send:
- An optional warning when a user approaches a threshold, such as 80% usage.
- A full-quota email when an upload is rejected because no quota remains.
- A link to the storage page where the user can review and delete older clips.

The email provider and trigger policy should be configured before claiming this is a shipped feature. The existing in-app storage/error display does not require an email provider.

## 7. The direct upload and presigned URL

A traditional upload sends the whole video through the API:

```text
Browser -- 50 MiB video --> Spring Boot API --> R2
```

That forces the API service to receive and forward the large binary request.

Sundu uses a **presigned URL** instead:

1. Browser sends the API metadata: filename, expected content type, byte size, tank and view details.
2. API checks authentication, tank ownership, format/size constraints, upload-rate limit and quota.
3. API creates an `UPLOADING` database record and generates a short-lived, object-specific R2 upload URL.
4. Browser sends the video bytes directly to R2 using that URL.
5. Browser calls the API's completion endpoint.
6. API checks the uploaded object's actual size, downloads a temporary copy and uses ffprobe to validate the video stream, resolution and duration.
7. API copies the verified temporary object to its final immutable analysis key and marks the analysis `QUEUED`.

A presigned URL is a temporary permission to perform a defined operation on a particular object. It does not give the browser the R2 account's secret access key.

This approach reduces large request-body handling by the API. The API still validates the completed object; it simply does not relay the browser's entire upload.

References:
- https://developers.cloudflare.com/r2/api/s3/presigned-urls/
- https://developers.cloudflare.com/r2/buckets/cors/

## 8. What the Python Daemon does

A **Daemon** is a long-running background process. In Sundu, it is the Python program that looks for analysis jobs in PostgreSQL and processes them independently of browser requests.

Current settings in code:
- Poll interval while idle: approximately 3 seconds.
- Maximum configured instances in the Vercel Daemon configuration: one instance in Mumbai (`bom1`).
- Job selection: one job at a time per process.
- Default maximum processing attempts: two.
- A job left `RUNNING` for more than 15 minutes can be recovered or failed depending on its attempt count.
- Expired upload records and seven-day recycle-bin items are cleaned up periodically.

### Why only one job at a time?

The worker loop does this:

```python
job = claim_one()
if job is None:
    time.sleep(POLL_SECONDS)
    continue
process(job)
```

It waits for `process(job)` to finish before it claims the next job. It does not start a second job in parallel in the same process.

One worker instance can still process many jobs over time. If ten users upload videos, the jobs wait in PostgreSQL and are processed sequentially.

The database claim uses `FOR UPDATE SKIP LOCKED` so that if we later run multiple worker instances, they do not claim the same row simultaneously.

Starting with one worker is a deliberate capacity limit: it makes CPU/RAM use easier to understand while measuring the real inference time. We can increase parallelism after benchmarking, but more workers increase compute consumption and database/R2 traffic.

### What does the worker do today?

The active worker validates the source video, samples frames and runs the V3 ONNX detector. It returns per-frame fish boxes/counts in `DETECTOR_ONLY` mode and keeps `fish[]` empty until ByteTrack is integrated. It does not generate stress scores, behaviour events, care suggestions, crops or annotated MP4s.

## 9. Future computer-vision pipeline

The intended inference flow is:

```text
R2 video
  |
  v
Python worker downloads temporary copy
  |
  v
OpenCV reads/decode video frames
  |
  v
Resize frames and sample at the configured rate
  |
  v
YOLO detector (exported ONNX model via ONNX Runtime)
  |
  v
ByteTrack associates detections across frames
  |
  v
Behaviour feature calculations
  |
  v
Transparent, versioned behaviour rules
  |
  v
Result JSON + annotated video + fish crops
  |
  +--> R2 stores output files
  +--> PostgreSQL stores result metadata/events/status
```

### YOLO: detecting fish

YOLO is an object detector. It receives one image/frame and predicts bounding boxes around objects that it recognises as fish.

A bounding box is a rectangle around an object. It is commonly represented by:
- centre x-coordinate,
- centre y-coordinate,
- width,
- height,
- detected class,
- confidence score.

YOLOv8n is the Nano model variant; YOLOv8s is the Small variant. The Nano model is smaller and typically faster. The Small model has more parameters and typically needs more computation. The choice must be based on evaluation using Sundu's actual goldfish images/videos, not on model size alone.

Ultralytics' reference model table lists about 3.2 million parameters for YOLOv8n and 11.2 million for YOLOv8s for the standard 640-pixel COCO detection models. Those are reference architecture counts, not a claim about a trained Sundu checkpoint.

Reference: https://docs.ultralytics.com/models/yolov8

### Confidence score: what it means

A detector's confidence score is the score associated with its prediction that a particular detected box belongs to a class, such as fish.

It is **not**:
- The fish's stress score.
- A measurement of the fish's health.
- A guarantee that the prediction is correct.
- Automatically a statistically calibrated probability.

A confidence threshold is a filtering setting:
- A higher threshold keeps only stronger predictions. This can reduce false detections, but may miss faint, small or partially obscured fish.
- A lower threshold keeps more candidate detections. This may find more fish, but can also keep reflections, bubbles or other false positives.

There is no validated Sundu confidence threshold in the current implementation because the real detector has not been integrated. We should choose it using a held-out validation set and report precision/recall trade-offs, not guess a number.

The detector confidence and any later behaviour/stress indicator are separate outputs.

### Weights: what the trained numbers look like

A trained model contains many learned numerical values called **weights** (and other learned parameters). They are stored as arrays/tensors inside the model file. Individual values are ordinary floating-point numbers, for example:

```text
0.0142, -0.0831, 0.2710, ...
```

The real model has millions of these values distributed across many layers. They are not human-readable rules like “if x is greater than 20, classify as fish”.

During training:
1. An annotated training image supplies the correct fish class and bounding box.
2. The model predicts a bounding box and class score.
3. The training code compares predictions with the annotation and calculates a loss.
4. Backpropagation calculates how the learned parameters contributed to that error.
5. An optimizer changes many model parameters slightly to reduce the loss.
6. This repeats over batches and epochs.

Example:
- Annotated bounding-box centre: `(x=0.40, y=0.60)`.
- Model-predicted centre: `(x=0.47, y=0.52)`.

The loss measures the localisation mismatch (along with other detection errors). The optimizer updates the network's weights through gradients. It does **not** simply change one weight from 0.47 to 0.40 or assign a coordinate directly to a weight. Many parameters jointly influence a prediction.

### Why annotated images and a separate test set are needed

For object detection, each training image needs an annotation (for example, a bounding box around each fish and its class label).

Keep separate data splits:
- **Training set:** used to calculate losses and update the weights.
- **Validation set:** used during development to compare model versions and choose settings such as the confidence threshold.
- **Test set:** held back until the end to estimate how well the chosen model performs on unseen examples.

Test images are not supposed to be used to keep adjusting the weights. Otherwise, the model is indirectly being tuned to the test set and the evaluation becomes overly optimistic.

Use varied images/videos: different goldfish colours and sizes, lighting, water clarity, reflections, backgrounds, occlusion, tank layouts and both supported camera views. Ensure the annotations match the intended camera-view limitations.

### ONNX Runtime

ONNX is a portable model-exchange format. The trained detector can be exported from the training environment (for example, a Kaggle checkpoint) to an ONNX model file.

ONNX Runtime is the software that loads and executes the exported model for inference. Training is not repeated on each upload.

The model file is an artefact containing learned parameter values and model graph information. It is not a script that retrains itself.

### OpenCV and frames per second

A video is made of frames. The source video's frame rate (FPS) is part of the video stream/container metadata.

OpenCV can read a video and query its reported FPS and frame count (for example, using the VideoCapture properties `CAP_PROP_FPS` and `CAP_PROP_FRAME_COUNT`). OpenCV is not an AI model and it does not decide the Sundu inference-sampling policy.

There are two different rates:
- **Source FPS:** how many frames per second the uploaded recording contains (for example, 30 FPS).
- **Inference sampling FPS:** how many frames per second Sundu chooses to send to the detector.

The current architecture proposes initially sampling **about 8 frames per second**, not 80. For a 60-second clip:
- At 30 source FPS: about 1,800 source frames.
- At 8 inference FPS: about 480 selected frames.

The 8 FPS sampling setting is a planned initial configuration. It is not implemented in the current mock worker. The actual source FPS would be read from the uploaded video; the worker's sampling logic would then choose frames at the desired intervals. Variable-frame-rate clips may require timestamp-aware handling rather than trusting only a nominal FPS field.

### ByteTrack

YOLO detects fish on individual frames. ByteTrack links detections across successive frames and assigns a track ID such as `Fish_1` or `Fish_2`.

This gives the worker a sequence of positions for each tracked fish, allowing movement measurements over time.

A track ID identifies an object track within one uploaded video. It does not prove permanent biological identity across separate video uploads. Cross-video individual identity is not required for the initial scope.

### Behaviour rules

The worker can calculate measurements such as:
- movement speed normalised by frame width,
- direction changes per second,
- isolation time,
- surface/bottom/vertical position measures where the side-view footage supports them.

Versioned rules interpret those measurements and produce possible behaviour indicators. They should include thresholds, units, camera-view constraints and rationale.

YOLO detects fish. ByteTrack tracks fish. Behaviour rules interpret measured movement. None of those components, by themselves, proves a veterinary diagnosis.

For the exact current local HTTP request, production daemon inputs, result JSON fields and object-key rules, see the [ML Integration Contract](./ML_INTEGRATION_CONTRACT.md).

## 10. Flyway and database schema changes

PostgreSQL is the relational database. Flyway is the database migration tool.

A **schema** is the structure of the database: tables, columns, indexes, constraints and relationships.

As Sundu evolves, it adds new tables and columns. Flyway stores those changes as ordered SQL migration files, such as:
- `V1__users_and_tanks.sql`
- `V2__analysis_jobs.sql`
- `V3__vercel_object_storage_and_queue.sql`
- `V4__fish_tracks_events_notifications.sql`
- `V5__bounded_worker_attempts.sql`

On application startup, Flyway checks its migration history and applies migrations that have not yet run. Hibernate is configured to validate the schema rather than silently modify it.

This helps ensure that a development, test and production database has the intended schema version.

## 11. BCrypt password hashing

The current Spring Security configuration creates:

```java
new BCryptPasswordEncoder(12)
```

BCrypt is a password-hashing function based on the EksBlowfish key setup and the Blowfish cipher.

Conceptually:
1. Generate a cryptographically random salt for the password.
2. Combine the password and salt in BCrypt's key setup.
3. Repeat the expensive key-expansion work according to the configured cost.
4. Produce a password hash string containing the algorithm/version, cost, salt and hash output.
5. Store that hash, not the original password.

The cost value 12 is logarithmic: the key setup's work grows roughly with (2^{12}) rounds relative to the base cost. Higher cost makes both password hashing and password verification slower, which also raises the cost of offline guessing if the password database is stolen.

At login, the server uses the stored salt/cost information to verify the submitted password against the stored hash. It does not decrypt the stored value.

BCrypt is deliberately slow, unlike a general-purpose fast hash such as plain SHA-256. The current code also rejects passwords longer than 72 UTF-8 bytes, matching BCrypt's common input limit.

**Security nuance:** OWASP's current password-storage guidance prefers Argon2id for new systems and treats BCrypt as an acceptable option when Argon2id/scrypt are unavailable or in legacy compatibility contexts. The current application uses BCrypt cost 12 because that is what its Spring Security implementation is configured for; the project should consider Argon2id before a wider production rollout.

Reference: https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html

## 12. Hosting choices and how they fit together

### Cloudflare Pages

Hosts the static React application built by Vite. It delivers the frontend files to the browser.

### Cloudflare Pages Function

A small server-side proxy for same-origin `/api/*` requests. It forwards the browser's API request and cookies to the actual backend. It does not replace Spring Boot.

### Vercel Service

The current intended host for the Spring Boot HTTP API.

### Vercel Daemon

The current intended host for the Python background worker. Vercel documents Daemons as pull-based long-running processes that can poll databases/queues. The number of instances is configured per region. The initial Daemon release does not provide persistent filesystem storage or inbound HTTP request serving.

Vercel Services and Daemons are Beta features; verify account access, capacity and pricing before deployment.

References:
- https://vercel.com/daemons
- https://vercel.com/kb/guide/vercel-services
- https://vercel.com/changelog/vercel-daemons-is-now-in-public-beta
- https://vercel.com/pricing

### Render as a temporary test target

Render can host a Docker-based Spring Boot web service and a separate Docker-based background worker. This is a valid way to test the current API/worker design, but the worker is a paid service type; Render does not provide a free compute plan for background workers.

Render's free web services can spin down after 15 minutes without inbound traffic and can take roughly a minute to start again. Render's free PostgreSQL database is limited to 1 GB and expires 30 days after creation. These free resources are appropriate for short-lived evaluation, not production reliability.

A real Render end-to-end test also needs:
- a PostgreSQL instance,
- the Spring Boot API service,
- the Python worker service,
- Cloudflare R2 bucket and credentials,
- required environment variables,
- Cloudflare Pages `SUNDU_API_ORIGIN` set to the Render API origin.

References:
- https://render.com/docs/background-workers
- https://render.com/docs/free
- https://render.com/docs/blueprint-spec
- https://render.com/docs/docker

### Oracle Cloud as a possible single-VM deployment

Oracle Cloud Infrastructure (OCI) can host the Spring Boot API and the Python worker on one Linux VM, for example as separate Docker containers/services. PostgreSQL could be on the VM for a small proof of concept or managed externally; R2 can remain external object storage.

Oracle's published Always Free resources specify an Ampere A1 allocation equivalent to 2 OCPUs and 12 GB RAM for Always Free tenancies, subject to the account's home region and capacity. Oracle explicitly notes that an “out of host capacity” error can occur when Always Free capacity is unavailable in that region. Always Free instances must be created in the tenancy's home region.

An A1 instance uses ARM architecture. The Java and Python Docker images, FFmpeg and any future ONNX/OpenCV binary dependencies must be validated for ARM64 before assuming the AI worker will run unchanged.

References:
- https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm
- https://docs.oracle.com/en-us/iaas/Content/Compute/References/arm.htm

### Does Oracle replace the other providers?

If OCI is chosen:
- Cloudflare Pages can continue hosting the frontend.
- Oracle can host the Spring Boot API and Python worker together.
- Cloudflare R2 can continue storing videos and outputs.
- PostgreSQL can run on Oracle or be hosted by an external managed database.

The AI does not require a third provider. It requires a suitable worker process with enough CPU/RAM to execute the ONNX model.

The Vercel/Oracle/Render decision is a hosting decision. The React, Spring Boot, Python, PostgreSQL and object-storage responsibilities do not need to be redesigned just because the hosting provider changes.

## 13. Email notifications for storage quota

Current behaviour:
- Storage page reads the account's quota, used bytes and available bytes.
- Upload-intent creation rejects a request that would exceed the quota.
- The user sees the API error in the application.

Not implemented:
- Transactional email sending.
- Email-provider credentials.
- A verified Sundu sender domain.
- A notification policy for approaching/full storage.

Possible implementation later:
1. Add an email provider to the backend (for example, Amazon SES, Resend or Postmark).
2. Keep its API key in deployment secrets, never in Git.
3. When quota reaches a configured threshold or a new upload is rejected, enqueue an email notification.
4. Send a concise message containing current storage usage and a link to the storage page.
5. Avoid sending repeated emails for every failed retry; persist a notification/deduplication record.

## 14. Testing and release truth

A useful test plan has three layers:

### Automated checks
- Frontend TypeScript type-check and Vite production build.
- Spring Boot unit/controller tests.
- Python worker unit tests.
- Docker Compose configuration validation.

### Service integration tests
- Real PostgreSQL connection and Flyway migrations.
- API registration/login with cookies and CSRF.
- Tank/fish ownership checks.
- Presigned upload to a private R2 bucket.
- Upload-completion verification and quota accounting.
- Worker claims a queued job and updates status.
- Original and generated media URLs are owner-checked.

### Full user journey
Register -> sign in -> create tank -> upload valid MP4 -> see it in storage -> worker claims job -> result is persisted -> frontend retrieves result -> delete/restore/purge lifecycle behaves correctly.

Do not call the integration or end-to-end layers complete until they have been run against real services.

## 15. References

- Cloudflare R2 pricing: https://developers.cloudflare.com/r2/pricing/
- Cloudflare R2 presigned URLs: https://developers.cloudflare.com/r2/api/s3/presigned-urls/
- Cloudflare Pages Function routing: https://developers.cloudflare.com/pages/functions/routing/
- Vercel Daemons: https://vercel.com/daemons
- Vercel Services: https://vercel.com/docs/services
- Render Background Workers: https://render.com/docs/background-workers
- Render Free plan limitations: https://render.com/docs/free
- Oracle Always Free resources: https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm
- Ultralytics YOLOv8 model specifications: https://docs.ultralytics.com/models/yolov8
- OWASP Password Storage Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
