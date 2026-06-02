from unittest.mock import patch, MagicMock
from pathlib import Path
from karasolve.ui.diarization_cache import diarization_cache_dir, is_diarization_cached


def test_cache_dir_is_under_localappdata():
    with patch.dict("os.environ", {"LOCALAPPDATA": "C:/Users/test/AppData/Local"}):
        from karasolve.ui.diarization_cache import diarization_cache_dir as _fn
        d = _fn()
        assert "KaRaSolve" in str(d)
        assert "diarization" in str(d)


def test_is_diarization_cached_false_when_dir_missing(tmp_path):
    with patch("karasolve.ui.diarization_cache.diarization_cache_dir", return_value=tmp_path / "missing"):
        from karasolve.ui.diarization_cache import is_diarization_cached
        assert is_diarization_cached() is False


def test_is_diarization_cached_false_when_config_yaml_absent(tmp_path):
    cache_dir = tmp_path / "diarization"
    cache_dir.mkdir()
    with patch("karasolve.ui.diarization_cache.diarization_cache_dir", return_value=cache_dir):
        from karasolve.ui.diarization_cache import is_diarization_cached
        assert is_diarization_cached() is False


def test_is_diarization_cached_true_when_config_yaml_present(tmp_path):
    cache_dir = tmp_path / "diarization"
    cache_dir.mkdir()
    (cache_dir / "config.yaml").write_text("dummy")
    with patch("karasolve.ui.diarization_cache.diarization_cache_dir", return_value=cache_dir):
        from karasolve.ui.diarization_cache import is_diarization_cached
        assert is_diarization_cached() is True
