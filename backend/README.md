# Sundu backend — Phase C foundation

This is the first backend slice from the Sundu implementation plan. It adds a Spring Boot 3.5 / Java 21 API, PostgreSQL schema migrations, cookie-based authentication, tank CRUD, upload validation, analysis-job creation and a separate FastAPI mock worker.

## Services

- `api`: Spring Boot 3.5.9, Spring Security, BCrypt, signed HS256 JWT in an HttpOnly cookie, JPA and Flyway.
- `db`: PostgreSQL 17 with a persistent volume.
- `worker-mock`: FastAPI job contract. It deliberately returns `MOCK_NO_MODEL`, an empty fish list and explicit warnings. It never invents detections or stress scores.

## Run with Docker Compose

From this `backend/` directory:

```bash
cp .env.example .env
# Edit .env and replace both secrets before exposing the API.
docker compose up --build
```

API: `http://localhost:8080`; health: `http://localhost:8080/actuator/health`; mock worker health (inside Compose): `http://worker-mock:8001/health`.

The API container includes `ffprobe` (from the FFmpeg package) for media validation. The API and worker share the `video_storage` volume at `/storage`.

## Implemented endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/auth/csrf` | Obtain CSRF token before cookie-authenticated writes |
| POST | `/api/auth/register` | Create account and set session cookie |
| POST | `/api/auth/login` | Authenticate and set session cookie |
| POST | `/api/auth/logout` | Clear session cookie |
| GET | `/api/auth/me` | Current account |
| GET / POST | `/api/tanks` | List/create the signed-in user's tanks |
| PUT / DELETE | `/api/tanks/{id}` | Update/delete an owned tank |
| POST | `/api/analyses` | Upload a clip and queue a job (multipart) |
| GET | `/api/analyses` | List the user's analyses |
| GET | `/api/analyses/{id}` | Read status/progress |
| GET | `/api/analyses/{id}/result` | Read result after completion |

Before register/login/logout or other state-changing requests, call `GET /api/auth/csrf`, retain the `XSRF-TOKEN` cookie and send its value in the `X-XSRF-TOKEN` header. The session JWT itself is HttpOnly. All tank and analysis queries are scoped by the authenticated user. Upload checks include actual ffprobe readability, 0-byte rejection, 50 MB maximum, MP4/MOV/WebM extension allow-list, 60-second maximum duration, side/top view, a per-user 5 uploads / 10-minute in-memory rate limit and a configurable 500 MB default storage quota. Stored names are random UUIDs.

## Mock inference behaviour

The mock worker exercises the job contract only. It returns an empty `fish` array and warnings that no model is loaded and no analysis has been performed. The real ONNX model, ByteTrack, behavioural scoring, annotated MP4 and domain validation are not implemented in this phase.

## Local tests

API (requires a JDK 25 build toolchain here; bytecode target is Java 21):

```bash
cd api
./gradlew clean test bootJar
```

Worker:

```bash
cd worker
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
pytest -q
```

The full Compose stack has not been executed in the current workspace because its Docker daemon is unavailable. Compose syntax is validated with `docker compose config --quiet`.

## Important before deployment

- Replace `JWT_SECRET` and `DATABASE_PASSWORD` with long random secrets.
- Set `COOKIE_SECURE=true` behind HTTPS.
- Set `SUNDU_FRONTEND_ORIGIN` to the exact frontend origin.
- Keep the worker private; do not publish port 8001.
- Add durable queue state, storage deletion/recycle-bin lifecycle, fish/event/notification tables, and integration tests before production release.
