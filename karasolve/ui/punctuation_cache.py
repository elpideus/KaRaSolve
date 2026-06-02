from __future__ import annotations
import os
from pathlib import Path


def punctuation_cache_dir() -> Path:
    return (
        Path(os.environ.get("LOCALAPPDATA", Path.home()))
        / "KaRaSolve" / "models" / "punctuation" / "fullstop-punctuation-multilang-large"
    )


def is_punctuation_cached() -> bool:
    return (punctuation_cache_dir() / "config.json").is_file()
