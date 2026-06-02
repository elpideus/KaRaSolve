import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
from karasolve.web.routes.settings import router
from fastapi import FastAPI

app = FastAPI()
app.include_router(router)
client = TestClient(app)

DEFAULTS = {
    "whisper_model": "base",
    "max_words_per_line": 5,
    "max_lines": 2,
    "strip_punctuation": False,
    "highlight_spoken_word": False,
    "speaker_count": 1,
    "speaker_base_colors": [[1.0, 1.0, 1.0]],
    "speaker_highlight_colors": [[1.0, 1.0, 0.0]],
    "hf_token": "",
}

def test_get_settings_returns_last_settings():
    with patch("karasolve.web.routes.settings.cfg.get_last_settings", return_value=DEFAULTS), \
         patch("karasolve.web.routes.settings.cfg.get_hf_token", return_value=""):
        r = client.get("/api/settings")
    assert r.status_code == 200
    data = r.json()
    assert data["whisper_model"] == "base"
    assert data["hf_token"] == ""

def test_post_settings_saves():
    payload = {**DEFAULTS, "whisper_model": "small"}
    with patch("karasolve.web.routes.settings.cfg.save_last_settings") as mock_save, \
         patch("karasolve.web.routes.settings.cfg.set_hf_token") as mock_token:
        r = client.post("/api/settings", json=payload)
    assert r.status_code == 200
    mock_save.assert_called_once()

def test_post_settings_saves_hf_token():
    payload = {**DEFAULTS, "hf_token": "hf_abc"}
    with patch("karasolve.web.routes.settings.cfg.save_last_settings"), \
         patch("karasolve.web.routes.settings.cfg.set_hf_token") as mock_token:
        client.post("/api/settings", json=payload)
    mock_token.assert_called_once_with("hf_abc")

def test_clear_audio_cache():
    with patch("karasolve.web.routes.settings.audio.delete_audio_cache") as mock:
        r = client.post("/api/cache/audio/clear")
    assert r.status_code == 200
    mock.assert_called_once()

def test_clear_transcription_cache():
    with patch("karasolve.web.routes.settings.cache.delete_all") as mock:
        r = client.post("/api/cache/transcription/clear")
    assert r.status_code == 200
    mock.assert_called_once()
