from fastapi.testclient import TestClient
from main import app, JOBS
from pathlib import Path
from uuid import uuid4
import main

client = TestClient(app)
TOKEN = "test-worker-token-which-is-long-enough"


def setup_worker(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "STORAGE_ROOT", tmp_path.resolve())
    monkeypatch.setattr(main, "WORKER_API_TOKEN", TOKEN)
    JOBS.clear()


def test_health_reports_no_model_loaded():
    response = client.get('/health')
    assert response.status_code == 200
    assert response.json()['modelLoaded'] is False


def test_mock_job_finishes_without_fabricating_fish_results(tmp_path, monkeypatch):
    setup_worker(tmp_path, monkeypatch)
    clip = tmp_path / 'clip.mp4'
    clip.write_bytes(b'placeholder test file')
    job_id = str(uuid4())
    headers = {"X-Worker-Token": TOKEN}
    response = client.post('/jobs', headers=headers, json={
        'jobId': job_id,
        'videoPath': str(clip),
        'viewType': 'side',
        'tankInfo': {'tankName': 'Test tank', 'fishCount': 1},
    })
    assert response.status_code == 202
    result = client.get(f'/jobs/{job_id}', headers=headers)
    assert result.status_code == 200
    body = result.json()
    assert body['status'] == 'DONE'
    assert body['result']['mode'] == 'MOCK_NO_MODEL'
    assert body['result']['fish'] == []
    assert body['result']['fps'] is None
    assert body['result']['viewType'] == 'side'
    assert 'generatedAt' in body['result']
    assert any('no fish detection' in warning.lower() for warning in body['result']['warnings'])
    result_path = Path(body['resultPath']).resolve()
    assert result_path.is_relative_to(tmp_path.resolve())
    assert result_path.is_file()


def test_worker_routes_reject_missing_or_incorrect_token(tmp_path, monkeypatch):
    setup_worker(tmp_path, monkeypatch)
    clip = tmp_path / 'clip.mp4'
    clip.write_bytes(b'video')
    job_id = str(uuid4())
    payload = {'jobId': job_id, 'videoPath': str(clip), 'viewType': 'side', 'tankInfo': {}}

    assert client.post('/jobs', json=payload).status_code == 401
    assert client.post('/jobs', headers={"X-Worker-Token": "wrong"}, json=payload).status_code == 401
    assert client.get(f'/jobs/{job_id}').status_code == 401


def test_worker_fails_closed_when_token_is_not_configured(tmp_path, monkeypatch):
    setup_worker(tmp_path, monkeypatch)
    monkeypatch.setattr(main, "WORKER_API_TOKEN", "")
    clip = tmp_path / 'clip.mp4'
    clip.write_bytes(b'video')
    payload = {'jobId': str(uuid4()), 'videoPath': str(clip), 'viewType': 'side', 'tankInfo': {}}

    assert client.post('/jobs', headers={"X-Worker-Token": TOKEN}, json=payload).status_code == 503


def test_worker_rejects_video_paths_outside_shared_storage(tmp_path, monkeypatch):
    setup_worker(tmp_path, monkeypatch)
    outside = tmp_path.parent / 'outside.mp4'
    outside.write_bytes(b'private')
    payload = {'jobId': str(uuid4()), 'videoPath': str(outside), 'viewType': 'side', 'tankInfo': {}}

    response = client.post('/jobs', headers={"X-Worker-Token": TOKEN}, json=payload)
    assert response.status_code == 400
    outside.unlink(missing_ok=True)


def test_worker_rejects_non_uuid_job_ids(tmp_path, monkeypatch):
    setup_worker(tmp_path, monkeypatch)
    clip = tmp_path / 'clip.mp4'
    clip.write_bytes(b'video')
    payload = {'jobId': '../../etc/passwd', 'videoPath': str(clip), 'viewType': 'side', 'tankInfo': {}}

    response = client.post('/jobs', headers={"X-Worker-Token": TOKEN}, json=payload)
    assert response.status_code == 422


def test_missing_video_is_rejected(tmp_path, monkeypatch):
    setup_worker(tmp_path, monkeypatch)
    response = client.post('/jobs', headers={"X-Worker-Token": TOKEN}, json={
        'jobId': str(uuid4()), 'videoPath': str(tmp_path / 'missing.mp4'),
        'viewType': 'top', 'tankInfo': {},
    })
    assert response.status_code == 404
