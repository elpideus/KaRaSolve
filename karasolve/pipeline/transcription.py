"""Transcription via faster-whisper running in the bundled Python subprocess."""
from __future__ import annotations
import json
import os
import subprocess
import sys
from pathlib import Path

from karasolve.models import Word, Settings

_SCRIPT = Path(__file__).parent.parent / "scripts" / "_transcribe.py"


def transcribe(wav_path: Path, settings: Settings) -> tuple[list[Word], str]:
    python = _find_bundled_python()
    result = subprocess.run(
        [
            str(python), str(_SCRIPT),
            str(wav_path),
            settings.whisper_model,
            str(settings.strip_punctuation),
            "cuda",  # device — future: read from config
        ],
        capture_output=True,
    )
    if not result.stdout:
        raise RuntimeError(
            f"Transcription subprocess exited with no output (returncode={result.returncode}). "
            f"stderr: {result.stderr.decode(errors='replace') if result.stderr else '(empty)'}"
        )
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"Transcription subprocess returned invalid JSON: {exc}. "
            f"stdout: {result.stdout[:200]}"
        ) from exc
    if "error" in data:
        raise RuntimeError(data["error"])
    words = [Word(text=w["text"], start_sec=w["start_sec"], end_sec=w["end_sec"]) for w in data["words"]]
    return words, data["language"]


def _find_bundled_python() -> Path:
    local_app = Path(os.environ.get("LOCALAPPDATA", Path.home()))
    bundled = local_app / "KaRaSolve" / "python" / "python.exe"
    if bundled.exists():
        return bundled
    return Path(sys.executable)
