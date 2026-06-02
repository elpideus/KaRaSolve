"""Static data about available faster-whisper model sizes."""
from __future__ import annotations

MODELS: list[str] = [
    "tiny", "base", "small", "medium",
    "large-v2", "large-v3", "large-v3-turbo",
]

MODEL_DISPLAY_NAME: dict[str, str] = {m: f"Whisper {m}" for m in MODELS}

MODEL_SIZE: dict[str, str] = {
    "tiny":            "~77 MB",
    "base":            "~148 MB",
    "small":           "~488 MB",
    "medium":          "~1.5 GB",
    "large-v2":        "~3.1 GB",
    "large-v3":        "~3.1 GB",
    "large-v3-turbo":  "~809 MB",
}

DIARIZATION_MODEL_ID = "pyannote/speaker-diarization-3.1"
DIARIZATION_DISPLAY_NAME = "Speaker Diarization 3.1"
DIARIZATION_MODEL_SIZE = "~1 GB"
