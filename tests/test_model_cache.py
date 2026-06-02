from pathlib import Path
import karasolve.ui.model_cache as mc


def test_model_cache_dir_returns_path(tmp_path, monkeypatch):
    monkeypatch.setattr(mc, "_HF_HUB_BASE", tmp_path)
    d = mc.model_cache_dir("base")
    assert d == tmp_path / "models--Systran--faster-whisper-base"


def test_is_model_cached_false_when_dir_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(mc, "_HF_HUB_BASE", tmp_path)
    assert mc.is_model_cached("base") is False


def test_is_model_cached_false_when_dir_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(mc, "_HF_HUB_BASE", tmp_path)
    (tmp_path / "models--Systran--faster-whisper-base").mkdir()
    assert mc.is_model_cached("base") is False


def test_is_model_cached_true_when_file_present(tmp_path, monkeypatch):
    monkeypatch.setattr(mc, "_HF_HUB_BASE", tmp_path)
    snap = tmp_path / "models--Systran--faster-whisper-base" / "snapshots" / "abc123"
    snap.mkdir(parents=True)
    (snap / "model.bin").write_bytes(b"fake")
    assert mc.is_model_cached("base") is True
