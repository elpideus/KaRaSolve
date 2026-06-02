import json
import io
import pytest
from pathlib import Path
from fastapi.testclient import TestClient
from fastapi import FastAPI
from unittest.mock import patch, MagicMock
from karasolve.web.state import State
from karasolve.web.routes.captions import make_router
from karasolve.models import Word
from karasolve.pipeline import alignment

# ── Shared resolve mock ──────────────────────────────────────────
def _mock_rc():
    rc = MagicMock()
    rc.timeline.GetTrackCount.return_value = 2
    rc.timeline.GetTrackName.return_value = "A1"
    rc.media_pool.GetRootFolder.return_value.GetClipList.return_value = []
    return rc

state = State()
app = FastAPI()
app.include_router(make_router(state))
client = TestClient(app)

TRANSCRIBE_PAYLOAD = {
    "audio_track_index": 1,
    "video_track_index": 2,
    "template_name": "Default",
    "whisper_model": "base",
    "max_words_per_line": 5,
    "max_lines": 2,
    "strip_punctuation": False,
    "highlight_spoken_word": False,
    "speaker_count": 1,
    "speaker_base_colors": [[1.0, 1.0, 1.0]],
    "speaker_highlight_colors": [[1.0, 1.0, 0.0]],
}

def test_transcribe_stores_words_in_state():
    mock_words = [MagicMock(text="Hello", start_sec=0.0, end_sec=0.4, speaker=None)]
    with patch("karasolve.web.routes.captions.resolve_bridge.connect") as mock_conn, \
         patch("karasolve.web.routes.captions.audio.extract_audio", return_value=(MagicMock(), None)), \
         patch("karasolve.web.routes.captions.cache.load", return_value=None), \
         patch("karasolve.web.routes.captions.transcription.transcribe", return_value=(mock_words, "en")), \
         patch("karasolve.web.routes.captions.cache.save"), \
         patch("karasolve.web.routes.captions._find_templates", return_value=[MagicMock(GetName=lambda: "Default")]):
        mock_conn.return_value = _mock_rc()
        r = client.post("/api/transcribe", json=TRANSCRIBE_PAYLOAD)
    assert r.status_code == 200
    data = r.json()
    assert len(data["words"]) == 1
    assert data["words"][0]["text"] == "Hello"
    assert state.transcription_result is not None

def test_transcribe_returns_error_when_no_templates():
    with patch("karasolve.web.routes.captions.resolve_bridge.connect") as mock_conn, \
         patch("karasolve.web.routes.captions._find_templates", return_value=[]):
        mock_conn.return_value = _mock_rc()
        r = client.post("/api/transcribe", json=TRANSCRIBE_PAYLOAD)
    assert r.status_code == 422

def test_apply_writes_captions():
    state.transcription_result = {
        "words": [{"text": "Hello", "dur": 0.4, "speaker": 1, "start_sec": 0.0, "end_sec": 0.4}],
        "settings_snapshot": TRANSCRIBE_PAYLOAD,
    }
    apply_payload = {
        "words": [{"text": "Hello", "start_sec": 0.0, "dur": 0.4, "speaker": 1}],
        "settings": TRANSCRIBE_PAYLOAD,
    }
    with patch("karasolve.web.routes.captions.resolve_bridge.connect") as mock_conn, \
         patch("karasolve.web.routes.captions.segmentation.segment") as mock_seg, \
         patch("karasolve.web.routes.captions.writer.write_captions", return_value=1), \
         patch("karasolve.web.routes.captions._find_templates", return_value=[MagicMock(GetName=lambda: "Default")]):
        mock_conn.return_value = _mock_rc()
        mock_seg.return_value = [MagicMock()]
        r = client.post("/api/apply", json=apply_payload)
    assert r.status_code == 200
    assert r.json()["placed"] >= 0

def test_apply_without_prior_transcription_returns_409():
    fresh_state = State()
    fresh_app = FastAPI()
    fresh_app.include_router(make_router(fresh_state))
    c = TestClient(fresh_app)
    apply_payload = {
        "words": [{"text": "Hello", "start_sec": 0.0, "dur": 0.4, "speaker": 1}],
        "settings": TRANSCRIBE_PAYLOAD,
    }
    r = c.post("/api/apply", json=apply_payload)
    assert r.status_code == 409


# ── Helpers ──────────────────────────────────────────────
IMPORT_SRT_CONTENT = b"1\n00:00:01,000 --> 00:00:03,000\nHello world\n"

def _mock_aligned_words():
    return [
        Word(text="Hello", start_sec=1.0, end_sec=1.5),
        Word(text="world", start_sec=1.6, end_sec=2.0),
    ]


def _import_srt_form(srt_bytes=IMPORT_SRT_CONTENT, settings_override=None):
    settings = dict(TRANSCRIBE_PAYLOAD)
    if settings_override:
        settings.update(settings_override)
    return {
        "file": ("test.srt", io.BytesIO(srt_bytes), "text/plain"),
        "settings_json": (None, json.dumps(settings)),
    }


# ── Tests ────────────────────────────────────────────────
def test_import_srt_returns_word_list():
    mock_wav = MagicMock(spec=Path)
    mock_wav.exists.return_value = True
    with patch("karasolve.web.routes.captions.resolve_bridge.connect") as mock_conn, \
         patch("karasolve.web.routes.captions.audio.extract_audio", return_value=(mock_wav, None)), \
         patch("karasolve.web.routes.captions.alignment.align", return_value=_mock_aligned_words()), \
         patch("karasolve.web.routes.captions._find_templates",
               return_value=[MagicMock(GetName=lambda: "Default")]):
        mock_conn.return_value = _mock_rc()
        r = client.post("/api/import-srt", files=_import_srt_form())
    assert r.status_code == 200
    data = r.json()
    assert len(data["words"]) == 2
    assert data["words"][0]["text"] == "Hello"
    assert data["words"][1]["text"] == "world"


def test_import_srt_sets_state():
    fresh_state = State()
    fresh_app = FastAPI()
    fresh_app.include_router(make_router(fresh_state))
    fresh_client = TestClient(fresh_app)

    mock_wav = MagicMock(spec=Path)
    mock_wav.exists.return_value = True
    with patch("karasolve.web.routes.captions.resolve_bridge.connect") as mock_conn, \
         patch("karasolve.web.routes.captions.audio.extract_audio", return_value=(mock_wav, None)), \
         patch("karasolve.web.routes.captions.alignment.align", return_value=_mock_aligned_words()), \
         patch("karasolve.web.routes.captions._find_templates",
               return_value=[MagicMock(GetName=lambda: "Default")]):
        mock_conn.return_value = _mock_rc()
        fresh_client.post("/api/import-srt", files=_import_srt_form())

    assert fresh_state.wav_path is not None
    assert fresh_state.transcription_result is not None


def test_import_srt_empty_file_returns_422():
    with patch("karasolve.web.routes.captions.resolve_bridge.connect") as mock_conn, \
         patch("karasolve.web.routes.captions._find_templates",
               return_value=[MagicMock(GetName=lambda: "Default")]):
        mock_conn.return_value = _mock_rc()
        r = client.post("/api/import-srt", files=_import_srt_form(srt_bytes=b""))
    assert r.status_code == 422
    assert "No words" in r.json()["detail"]


def test_import_srt_calls_diarization_when_speaker_count_gt_1():
    mock_wav = MagicMock(spec=Path)
    mock_wav.exists.return_value = True
    with patch("karasolve.web.routes.captions.resolve_bridge.connect") as mock_conn, \
         patch("karasolve.web.routes.captions.audio.extract_audio", return_value=(mock_wav, None)), \
         patch("karasolve.web.routes.captions.alignment.align", return_value=_mock_aligned_words()), \
         patch("karasolve.web.routes.captions._find_templates",
               return_value=[MagicMock(GetName=lambda: "Default")]), \
         patch("karasolve.pipeline.diarization.assign_speakers") as mock_diar:
        mock_conn.return_value = _mock_rc()
        r = client.post(
            "/api/import-srt",
            files=_import_srt_form(settings_override={
                "speaker_count": 2,
                "speaker_base_colors": [[1,1,1],[0,0,1]],
                "speaker_highlight_colors": [[1,1,0],[0,1,1]],
            }),
        )
    assert r.status_code == 200
    mock_diar.assert_called_once()
