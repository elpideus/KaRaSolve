import json
from pathlib import Path
from unittest.mock import patch
import pytest
import karasolve.pipeline.cache as cache_mod
from karasolve.models import Word


@pytest.fixture()
def wav_file(tmp_path) -> Path:
    p = tmp_path / "audio.wav"
    p.write_bytes(b"RIFF" + b"\x00" * 100)
    return p


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(cache_mod, "_CACHE_DIR", tmp_path / "transcription")


def test_load_returns_none_when_no_file(wav_file):
    with patch("karasolve.pipeline.cache._get_cache_enabled", return_value=True):
        assert cache_mod.load(wav_file, "base", False) is None


def test_save_and_load_roundtrip(wav_file):
    words = [Word(text="hello", start_sec=0.0, end_sec=0.5),
             Word(text="world", start_sec=0.6, end_sec=1.0)]
    with patch("karasolve.pipeline.cache._get_cache_enabled", return_value=True):
        cache_mod.save(wav_file, "base", False, words)
        loaded = cache_mod.load(wav_file, "base", False)
    assert loaded is not None
    assert len(loaded) == 2
    assert loaded[0].text == "hello"
    assert loaded[1].end_sec == 1.0


def test_different_model_produces_cache_miss(wav_file):
    words = [Word(text="hi", start_sec=0.0, end_sec=0.3)]
    with patch("karasolve.pipeline.cache._get_cache_enabled", return_value=True):
        cache_mod.save(wav_file, "base", False, words)
        result = cache_mod.load(wav_file, "large-v3", False)
    assert result is None


def test_different_strip_punct_produces_cache_miss(wav_file):
    words = [Word(text="hi", start_sec=0.0, end_sec=0.3)]
    with patch("karasolve.pipeline.cache._get_cache_enabled", return_value=True):
        cache_mod.save(wav_file, "base", False, words)
        result = cache_mod.load(wav_file, "base", True)
    assert result is None


def test_load_returns_none_when_cache_disabled(wav_file):
    words = [Word(text="hi", start_sec=0.0, end_sec=0.3)]
    with patch("karasolve.pipeline.cache._get_cache_enabled", return_value=True):
        cache_mod.save(wav_file, "base", False, words)
    with patch("karasolve.pipeline.cache._get_cache_enabled", return_value=False):
        assert cache_mod.load(wav_file, "base", False) is None


def test_save_is_noop_when_cache_disabled(wav_file, tmp_path):
    words = [Word(text="hi", start_sec=0.0, end_sec=0.3)]
    with patch("karasolve.pipeline.cache._get_cache_enabled", return_value=False):
        cache_mod.save(wav_file, "base", False, words)
    cache_dir = tmp_path / "transcription"
    if cache_dir.exists():
        assert list(cache_dir.glob("*.json")) == []


def test_delete_all_returns_zero_when_dir_missing():
    # _CACHE_DIR is redirected by the autouse fixture to a tmp path that doesn't exist yet
    count = cache_mod.delete_all()
    assert count == 0


def test_load_returns_none_on_corrupt_json(wav_file):
    with patch("karasolve.pipeline.cache._get_cache_enabled", return_value=True):
        # Manually write a corrupt entry at the expected key path
        cache_mod._CACHE_DIR.mkdir(parents=True, exist_ok=True)
        key = cache_mod._key(wav_file, "base", False)
        (cache_mod._CACHE_DIR / f"{key}.json").write_text("not json")
        result = cache_mod.load(wav_file, "base", False)
    assert result is None


def test_delete_all_removes_json_files(wav_file, tmp_path):
    words = [Word(text="hi", start_sec=0.0, end_sec=0.3)]
    with patch("karasolve.pipeline.cache._get_cache_enabled", return_value=True):
        cache_mod.save(wav_file, "base", False, words)
        count = cache_mod.delete_all()
    assert count == 1
    assert list((tmp_path / "transcription").glob("*.json")) == []


def test_load_handles_missing_speaker_field(wav_file):
    """Old cache entries without 'speaker' load with speaker=None."""
    with patch("karasolve.pipeline.cache._get_cache_enabled", return_value=True):
        cache_mod._CACHE_DIR.mkdir(parents=True, exist_ok=True)
        key = cache_mod._key(wav_file, "base", False)
        (cache_mod._CACHE_DIR / f"{key}.json").write_text(
            '[{"text": "hello", "start_sec": 0.0, "end_sec": 0.5}]'
        )
        result = cache_mod.load(wav_file, "base", False)
    assert result is not None
    assert result[0].speaker is None


def test_save_includes_speaker_field(wav_file):
    words = [Word(text="hi", start_sec=0.0, end_sec=0.3, speaker="SPEAKER_00")]
    with patch("karasolve.pipeline.cache._get_cache_enabled", return_value=True):
        cache_mod.save(wav_file, "base", False, words)
        loaded = cache_mod.load(wav_file, "base", False)
    assert loaded[0].speaker == "SPEAKER_00"
