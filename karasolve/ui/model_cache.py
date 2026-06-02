"""Check if a faster-whisper model is already cached in Hugging Face Hub's cache directory.

On Windows, HF Hub stores files directly under snapshots/ (no symlinks).
"""
from __future__ import annotations
from pathlib import Path

try:
    from huggingface_hub.constants import HF_HUB_CACHE
    _HF_HUB_BASE: Path = Path(HF_HUB_CACHE)
except Exception:
    import os
    _HF_HUB_BASE = Path(
        os.environ.get(
            "HUGGINGFACE_HUB_CACHE",
            Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface")) / "hub",
        )
    )


def model_cache_dir(model_size: str) -> Path:
    """Return the expected cache directory for a given Whisper model size."""
    return _HF_HUB_BASE / f"models--Systran--faster-whisper-{model_size}"


def is_model_cached(model_size: str) -> bool:
    """Return True if the model has at least one file in its snapshots directory."""
    snapshots = model_cache_dir(model_size) / "snapshots"
    if not snapshots.is_dir():
        return False
    return any(
        f.is_file()
        for snap in snapshots.iterdir()
        if snap.is_dir()
        for f in snap.iterdir()
    )
