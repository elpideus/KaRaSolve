"""Standalone script invoked by model_manager.py to download a Whisper model.

Usage: python _download_model.py <model> [hf_token]

Runs in a separate process so the download doesn't block the Resolve UI thread.
Stdout is line-buffered; model_manager.py reads and prints each line.
"""
from __future__ import annotations
import os
import sys

sys.stdout.reconfigure(line_buffering=True)  # type: ignore[attr-defined]

model = sys.argv[1]
# Token passed via env var (not argv) so it doesn't appear in process listings.
_raw_token = os.environ.get("KS_HF_TOKEN", "")
token: str | None = _raw_token if _raw_token else None

os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"

try:
    from huggingface_hub import snapshot_download
    print(f"[KaRaSolve] Downloading Whisper {model}...", flush=True)
    snapshot_download(f"Systran/faster-whisper-{model}", token=token)
    print(f"[KaRaSolve] Done: Whisper {model}", flush=True)
except Exception as e:
    print(f"[KaRaSolve] Failed: Whisper {model} — {e}", flush=True)
    sys.exit(1)
