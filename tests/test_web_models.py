import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI
from unittest.mock import patch, MagicMock
from karasolve.web.state import State
from karasolve.web.routes.models import make_router

state = State()
app = FastAPI()
app.include_router(make_router(state))
client = TestClient(app)

MODELS = ["tiny","base","small","medium","large-v2","large-v3","large-v3-turbo"]

def test_list_models_returns_all():
    with patch("karasolve.web.routes.models.is_model_cached", return_value=False), \
         patch("karasolve.web.routes.models.is_diarization_cached", return_value=False):
        r = client.get("/api/models")
    assert r.status_code == 200
    data = r.json()
    assert len(data["whisper"]) == 7
    assert data["whisper"][0]["id"] == "tiny"
    assert data["whisper"][0]["status"] == "idle"

def test_list_models_cached_shows_cached():
    with patch("karasolve.web.routes.models.is_model_cached", return_value=True), \
         patch("karasolve.web.routes.models.is_diarization_cached", return_value=False):
        r = client.get("/api/models")
    data = r.json()
    assert data["whisper"][0]["status"] == "cached"

def test_delete_cached_model():
    with patch("karasolve.web.routes.models.is_model_cached", return_value=True), \
         patch("karasolve.web.routes.models.shutil.rmtree") as mock_rm, \
         patch("karasolve.web.routes.models.model_cache_dir") as mock_dir:
        mock_dir.return_value = MagicMock(is_dir=lambda: True)
        r = client.delete("/api/models/base")
    assert r.status_code == 200
    assert r.json()["status"] == "deleted"

def test_delete_uncached_model_returns_404():
    with patch("karasolve.web.routes.models.is_model_cached", return_value=False):
        r = client.delete("/api/models/base")
    assert r.status_code == 404

def test_download_starts_background_job():
    state2 = State()
    app2 = FastAPI()
    app2.include_router(make_router(state2))
    c = TestClient(app2)
    with patch("karasolve.web.routes.models.is_model_cached", return_value=False), \
         patch("karasolve.web.routes.models._launch_download_thread"):
        r = c.post("/api/models/base/download")
    assert r.status_code == 200
    assert r.json()["status"] == "downloading"

def test_download_already_cached_returns_409():
    with patch("karasolve.web.routes.models.is_model_cached", return_value=True):
        r = client.post("/api/models/base/download")
    assert r.status_code == 409

def test_download_unknown_model_returns_400():
    r = client.post("/api/models/../../etc/passwd/download")
    assert r.status_code in (400, 404, 422)

def test_delete_unknown_model_returns_400():
    with patch("karasolve.web.routes.models.is_model_cached", return_value=False):
        r = client.delete("/api/models/not-a-real-model")
    assert r.status_code == 400
