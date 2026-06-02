from __future__ import annotations
from pathlib import Path
from threading import Lock
from typing import Any


class State:
    """In-memory shared state for the web server lifetime."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._download: dict[str, str] = {}
        self.transcription_result: Any = None
        self.wav_path: Path | None = None
        self.last_model: str | None = None
        self.last_language: str | None = None

    def get_download_status(self, model_id: str) -> str:
        with self._lock:
            return self._download.get(model_id, "idle")

    def set_download_status(self, model_id: str, status: str) -> None:
        with self._lock:
            self._download[model_id] = status
