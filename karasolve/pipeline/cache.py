"""SHA-256 based transcription cache.

Cache key = SHA-256(WAV bytes + model name + strip-punctuation flag).
Stores JSON at %LOCALAPPDATA%/KaRaSolve/cache/transcription/<hash>.json.
All cache operations gracefully fail on exceptions (cache is non-essential).
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path

from karasolve.models import Word

_CACHE_DIR: Path = (
    Path(os.environ.get("LOCALAPPDATA", Path.home())) / "KaRaSolve" / "cache" / "transcription"
)


def _get_cache_enabled() -> bool:
    from karasolve import config as cfg
    return cfg.get_cache_enabled()


def _key(wav_path: Path, model: str, strip_punct: bool) -> str:
    h = hashlib.sha256()
    with open(wav_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    h.update(model.encode())
    # v2: strip_punct now controls initial_prompt too, so both flags affect output
    h.update(b"v2:")
    h.update(b"1" if strip_punct else b"0")
    return h.hexdigest()


def _entry_path(key: str) -> Path:
    _CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return _CACHE_DIR / f"{key}.json"


def load(wav_path: Path, model: str, strip_punct: bool) -> list[Word] | None:
    """Load cached transcription. Returns None on miss, disabled cache, or error."""
    if not _get_cache_enabled():
        return None
    try:
        p = _entry_path(_key(wav_path, model, strip_punct))
        if not p.exists():
            return None
        with p.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return [Word(**item) for item in data]
    except Exception as e:
        print(f"[KaRaSolve] Cache read failed (non-fatal): {e}")
        return None


def save(wav_path: Path, model: str, strip_punct: bool, words: list[Word]) -> None:
    """Persist transcription to cache. No-op if cache disabled."""
    if not _get_cache_enabled():
        return
    try:
        p = _entry_path(_key(wav_path, model, strip_punct))
        with p.open("w", encoding="utf-8") as f:
            json.dump(
                [
                    {
                        "text": w.text,
                        "start_sec": w.start_sec,
                        "end_sec": w.end_sec,
                        "speaker": w.speaker,
                    }
                    for w in words
                ],
                f,
            )
    except Exception as e:
        print(f"[KaRaSolve] Cache write failed (non-fatal): {e}")


def delete_all() -> int:
    """Delete all cached transcription files. Returns count of deleted files."""
    if not _CACHE_DIR.is_dir():
        return 0
    count = 0
    for p in _CACHE_DIR.glob("*.json"):
        try:
            p.unlink()
            count += 1
        except Exception:
            pass
    return count
