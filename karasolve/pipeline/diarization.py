"""Speaker diarization via a locally-cached pyannote.audio pipeline.

assign_speakers() mutates Word.speaker in-place.
Requires the model to be pre-downloaded to diarization_cache_dir().
"""
from __future__ import annotations
from pathlib import Path

from karasolve.models import Word
from karasolve.ui.diarization_cache import diarization_cache_dir, is_diarization_cached


def assign_speakers(words: list[Word], wav_path: Path, speaker_count: int) -> None:
    """Assign Word.speaker labels by matching each word's start time to a diarization segment.

    Mutates words in-place. Raises RuntimeError if the model is not cached.
    If pyannote detects more speakers than speaker_count, excess labels are
    wrapped modulo speaker_count so they map into the user's color array.
    """
    if not is_diarization_cached():
        raise RuntimeError(
            "Diarization model not downloaded. "
            "Open Manage Models → Diarization and click Download."
        )

    pipeline = _load_pipeline(str(diarization_cache_dir()))
    audio_input = _load_audio(wav_path)
    result = pipeline(audio_input, num_speakers=speaker_count)
    # pyannote 4.x returns DiarizeOutput(speaker_diarization=...) instead of bare Annotation
    annotation = getattr(result, "speaker_diarization", result)
    segments = list(annotation.itertracks(yield_label=True))

    # Build a sorted label list to enable modulo wrapping
    unique_labels = sorted({label for _, _, label in segments})
    label_to_index = {label: i for i, label in enumerate(unique_labels)}

    def _remap(label: str) -> str:
        idx = label_to_index.get(label, 0)
        return f"SPEAKER_{idx % speaker_count:02d}"

    for word in words:
        raw_label = _find_speaker_for_word(word.start_sec, segments)
        word.speaker = _remap(raw_label) if raw_label is not None else None


def _find_speaker_for_word(
    start_sec: float,
    segments: list[tuple],
) -> str | None:
    """Return the speaker label whose segment contains start_sec.

    Falls back to the segment with the nearest midpoint if none contains it.
    Returns None if segments is empty.
    """
    if not segments:
        return None

    for seg, _, label in segments:
        if seg.start <= start_sec <= seg.end:
            return label

    # Nearest-midpoint fallback
    def _dist(item):
        seg, _, _ = item
        return abs((seg.start + seg.end) / 2 - start_sec)

    _, _, label = min(segments, key=_dist)
    return label


def _load_audio(wav_path: Path) -> dict:
    """Load wav as a waveform dict to avoid torchcodec dependency."""
    import numpy as np
    import torch
    from scipy.io import wavfile
    sample_rate, data = wavfile.read(str(wav_path))
    if data.ndim == 1:
        data = data[:, np.newaxis]
    # scipy returns int16/int32; normalize to float32 in [-1, 1]
    data = data.astype(np.float32) / np.iinfo(data.dtype).max
    # (frames, channels) -> (channels, frames)
    waveform = torch.from_numpy(data.T)
    return {"waveform": waveform, "sample_rate": sample_rate}


def _load_pipeline(cache_dir: str) -> object:
    """Load pyannote Pipeline from local cache directory.

    The config.yaml is patched at download time to reference the segmentation
    model by local path, so no token or network access is required here.
    """
    from pyannote.audio import Pipeline
    return Pipeline.from_pretrained(cache_dir)
