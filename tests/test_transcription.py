from __future__ import annotations
import json
from pathlib import Path
from unittest.mock import patch, MagicMock
import pytest

from karasolve.models import Settings
from karasolve.pipeline import transcription


def _settings(model="base", strip=False):
    return Settings(
        audio_track_index=1,
        video_track_index=1,
        template_item=MagicMock(),
        whisper_model=model,
        max_words_per_line=5,
        max_lines=2,
        strip_punctuation=strip,
        highlight_spoken_word=False,
        speaker_count=1,
        speaker_base_colors=[[1.0, 1.0, 1.0]],
        speaker_highlight_colors=[[1.0, 1.0, 0.0]],
    )


def _fake_output(words, language="en"):
    return json.dumps({"words": words, "language": language}).encode()


def test_transcribe_returns_words_and_language(tmp_path):
    wav = tmp_path / "audio.wav"
    wav.write_bytes(b"")
    payload = _fake_output([{"text": "Hello", "start_sec": 0.0, "end_sec": 0.5}])
    mock_result = MagicMock(stdout=payload, returncode=0)
    with patch("karasolve.pipeline.transcription.subprocess.run", return_value=mock_result):
        words, lang = transcription.transcribe(wav, _settings())
    assert len(words) == 1
    assert words[0].text == "Hello"
    assert lang == "en"


def test_transcribe_passes_strip_punctuation_flag(tmp_path):
    wav = tmp_path / "audio.wav"
    wav.write_bytes(b"")
    payload = _fake_output([])
    mock_result = MagicMock(stdout=payload, returncode=0)
    with patch("karasolve.pipeline.transcription.subprocess.run", return_value=mock_result) as mock_run:
        transcription.transcribe(wav, _settings(strip=True))
    cmd = mock_run.call_args[0][0]
    assert "True" in cmd


def test_transcribe_raises_on_error_json(tmp_path):
    wav = tmp_path / "audio.wav"
    wav.write_bytes(b"")
    payload = json.dumps({"error": "CUDA not available"}).encode()
    mock_result = MagicMock(stdout=payload, returncode=1)
    with patch("karasolve.pipeline.transcription.subprocess.run", return_value=mock_result):
        with pytest.raises(RuntimeError, match="CUDA not available"):
            transcription.transcribe(wav, _settings())


def test_transcribe_raises_on_empty_stdout(tmp_path):
    wav = tmp_path / "audio.wav"
    wav.write_bytes(b"")
    mock_result = MagicMock(stdout=b"", returncode=1, stderr=b"crash")
    with patch("karasolve.pipeline.transcription.subprocess.run", return_value=mock_result):
        with pytest.raises(RuntimeError, match="no output"):
            transcription.transcribe(wav, _settings())


def test_find_python_returns_bundled_if_exists(tmp_path):
    bundled = tmp_path / "KaRaSolve" / "python" / "python.exe"
    bundled.parent.mkdir(parents=True)
    bundled.write_text("")
    with patch.dict("os.environ", {"LOCALAPPDATA": str(tmp_path)}):
        result = transcription._find_bundled_python()
    assert result == bundled


def test_find_python_falls_back_to_sys_executable(tmp_path):
    with patch.dict("os.environ", {"LOCALAPPDATA": str(tmp_path)}):
        result = transcription._find_bundled_python()
    import sys
    assert result == Path(sys.executable)
