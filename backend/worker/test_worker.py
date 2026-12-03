from fastapi.testclient import TestClient
from main import app, JOBS
from pathlib import Path
import tempfile

client = TestClient(app)

def test_health_reports_no_model_loaded():
    response = client.get('/health')
    assert response.status_code == 200
    assert response.json()['modelLoaded'] is False

def test_mock_job_finishes_without_fabricating_fish_results(tmp_path):
    clip = tmp_path / 'clip.mp4'
    clip.write_bytes(b'placeholder test file')
    job_id = 'test-job-no-model'
    response = client.post('/jobs', json={
        'jobId': job_id,
        'videoPath': str(clip),
        'viewType': 'side',
        'tankInfo': {'tankName': 'Test tank', 'fishCount': 1},
    })
    assert response.status_code == 202
    result = client.get(f'/jobs/{job_id}')
    assert result.status_code == 200
    body = result.json()
    assert body['status'] == 'DONE'
    assert body['result']['mode'] == 'MOCK_NO_MODEL'
    assert body['result']['fish'] == []
    assert body['result']['fps'] is None
    assert body['result']['viewType'] == 'side'
    assert 'generatedAt' in body['result']
    assert any('no fish detection' in warning.lower() for warning in body['result']['warnings'])
    assert Path(body['resultPath']).is_file()

def test_missing_video_is_rejected():
    response = client.post('/jobs', json={
        'jobId': 'missing-video', 'videoPath': '/does/not/exist.mp4',
        'viewType': 'top', 'tankInfo': {},
    })
    assert response.status_code == 404
