from __future__ import annotations
import os
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException

from karasolve.ui._model_info import MODELS, MODEL_DISPLAY_NAME, MODEL_SIZE
from karasolve.ui._model_info import DIARIZATION_DISPLAY_NAME, DIARIZATION_MODEL_SIZE
from karasolve.ui.model_cache import is_model_cached, model_cache_dir
from karasolve.ui.diarization_cache import is_diarization_cached, diarization_cache_dir
from karasolve import config as cfg
from karasolve.web.state import State

_DOWNLOAD_SCRIPT = Path(__file__).parent.parent.parent / "scripts" / "_download_model.py"
_DOWNLOAD_DIAR_SCRIPT = Path(__file__).parent.parent.parent / "scripts" / "_download_diarization.py"
_VALID_MODEL_IDS: frozenset[str] = frozenset(MODELS) | {"__diarization__"}


def _require_valid_model(model_id: str) -> None:
    if model_id not in _VALID_MODEL_IDS:
        raise HTTPException(status_code=400, detail="unknown model")


def make_router(state: State) -> APIRouter:
    router = APIRouter()

    def _model_entry(model_id: str) -> dict[str, Any]:
        dl_status = state.get_download_status(model_id)
        if dl_status == "downloading":
            status = "downloading"
        elif is_model_cached(model_id):
            status = "cached"
        else:
            status = "idle"
        return {
            "id": model_id,
            "label": MODEL_DISPLAY_NAME[model_id],
            "size": MODEL_SIZE[model_id],
            "status": status,
        }

    def _diar_entry() -> dict[str, Any]:
        dl_status = state.get_download_status("__diarization__")
        if dl_status == "downloading":
            status = "downloading"
        elif is_diarization_cached():
            status = "cached"
        else:
            status = "idle"
        return {
            "id": "__diarization__",
            "label": DIARIZATION_DISPLAY_NAME,
            "size": DIARIZATION_MODEL_SIZE,
            "status": status,
        }

    @router.get("/api/models")
    def list_models() -> dict[str, Any]:
        return {
            "whisper": [_model_entry(m) for m in MODELS],
            "diarization": _diar_entry(),
        }

    @router.delete("/api/models/{model_id}")
    def delete_model(model_id: str) -> dict[str, str]:
        _require_valid_model(model_id)
        if model_id == "__diarization__":
            if not is_diarization_cached():
                raise HTTPException(status_code=404, detail="not cached")
            cache_dir = diarization_cache_dir()
            if cache_dir.is_dir():
                shutil.rmtree(cache_dir)
            return {"status": "deleted"}
        if not is_model_cached(model_id):
            raise HTTPException(status_code=404, detail="not cached")
        cache_dir = model_cache_dir(model_id)
        if cache_dir.is_dir():
            shutil.rmtree(cache_dir)
        return {"status": "deleted"}

    @router.post("/api/models/{model_id}/download")
    def download_model(model_id: str) -> dict[str, str]:
        _require_valid_model(model_id)
        if model_id == "__diarization__":
            if is_diarization_cached():
                raise HTTPException(status_code=409, detail="already cached")
        else:
            if is_model_cached(model_id):
                raise HTTPException(status_code=409, detail="already cached")
        if state.get_download_status(model_id) == "downloading":
            return {"status": "downloading"}
        state.set_download_status(model_id, "downloading")
        _launch_download_thread(state, model_id)
        return {"status": "downloading"}

    return router


def _launch_download_thread(state: State, model_id: str) -> None:
    def _run() -> None:
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        # Pass token via env var so it never appears in process listings.
        env["KS_HF_TOKEN"] = cfg.get_hf_token() or ""
        try:
            import sys
            if model_id == "__diarization__":
                cmd = [sys.executable, str(_DOWNLOAD_DIAR_SCRIPT)]
            else:
                # model_id is already allowlist-validated before this call.
                cmd = [sys.executable, str(_DOWNLOAD_SCRIPT), model_id]
            subprocess.run(cmd, env=env, capture_output=True)
        finally:
            state.set_download_status(model_id, "idle")

    t = threading.Thread(target=_run, daemon=True)
    t.start()
