"""Subprocess transcription worker — runs in bundled Python, not Resolve's Python.

Usage: python _transcribe.py <wav_path> <model> <strip_punctuation>
Output: JSON to stdout: {"words": [{"text": str, "start_sec": float, "end_sec": float}], "language": str}
         or error: {"error": "message string"}
"""
from __future__ import annotations
import json
import os
import re
import sys

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")

if len(sys.argv) < 4:
    print(
        json.dumps(
            {
                "error": "Usage: python _transcribe.py <wav_path> <model> <strip_punctuation>"
            }
        ),
        flush=True,
    )
    sys.exit(1)

wav_path = sys.argv[1]
model = sys.argv[2]
strip_punctuation = sys.argv[3].lower() == "true"
device = sys.argv[4] if len(sys.argv) > 4 else "cuda"
compute_type = "float16" if device == "cuda" else "int8"

_PUNCT_RE = re.compile(r"^[.,!?;:…—\-]+|[.,!?;:…—\-]+$")

try:
    from faster_whisper import WhisperModel

    wm = WhisperModel(model, device=device, compute_type=compute_type)
    initial_prompt = (
        None
        if strip_punctuation
        else "Hello! This transcript uses standard punctuation and capitalization."
    )
    segments, info = wm.transcribe(
        wav_path,
        word_timestamps=True,
        language=None,
        initial_prompt=initial_prompt,
    )

    words = []
    for seg in segments:
        for w in seg.words:
            text = w.word.strip()
            if strip_punctuation:
                text = _PUNCT_RE.sub("", text).strip()
            if text:
                words.append({"text": text, "start_sec": w.start, "end_sec": w.end})

    print(json.dumps({"words": words, "language": info.language}), flush=True)
except Exception as exc:
    print(json.dumps({"error": str(exc)}), flush=True)
    sys.exit(1)
