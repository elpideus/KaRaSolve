from __future__ import annotations
import os
from pathlib import Path


def diarization_cache_dir() -> Path:
    return (
        Path(os.environ.get("LOCALAPPDATA", Path.home()))
        / "KaRaSolve" / "models" / "diarization" / "pyannote-speaker-diarization-3.1"
    )


def is_diarization_cached() -> bool:
    return (diarization_cache_dir() / "config.yaml").is_file()
