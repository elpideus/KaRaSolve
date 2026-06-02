from __future__ import annotations
from typing import Any
from fastapi import APIRouter
from pydantic import BaseModel

from karasolve import config as cfg
from karasolve.pipeline import audio, cache

router = APIRouter()


class SettingsPayload(BaseModel):
    whisper_model: str
    max_words_per_line: int
    max_lines: int
    strip_punctuation: bool
    highlight_spoken_word: bool
    speaker_count: int
    speaker_base_colors: list[list[float]]
    speaker_highlight_colors: list[list[float]]
    hf_token: str = ""


@router.get("/api/settings")
def get_settings() -> dict[str, Any]:
    last = cfg.get_last_settings()
    last["hf_token"] = cfg.get_hf_token()
    return last


@router.post("/api/settings")
def post_settings(payload: SettingsPayload) -> dict[str, str]:
    data = payload.model_dump()
    hf_token = data.pop("hf_token", "")
    cfg.save_last_settings(data)
    cfg.set_hf_token(hf_token)
    return {"status": "ok"}


@router.post("/api/cache/audio/clear")
def clear_audio_cache() -> dict[str, str]:
    audio.delete_audio_cache()
    return {"status": "ok"}


@router.post("/api/cache/transcription/clear")
def clear_transcription_cache() -> dict[str, str]:
    cache.delete_all()
    return {"status": "ok"}
