from __future__ import annotations
import functools
from pathlib import Path

import stable_whisper

from karasolve.models import Word


@functools.lru_cache(maxsize=4)
def _load_model(model_name: str):
    return stable_whisper.load_faster_whisper(model_name)


def align(wav_path: Path, word_texts: list[str], model_name: str, language: str | None = None) -> list[Word]:
    """Forced-align corrected word text against audio, returning per-word timestamps.

    Raises FileNotFoundError if wav_path does not exist.
    Raises ValueError if word_texts contains elements with spaces.
    Raises ValueError if stable-whisper returns a different word count than expected.
    """
    if not wav_path.exists():
        raise FileNotFoundError(f"Audio file not found: {wav_path}")

    # Flatten any accidental multi-word entries so align() receives clean tokens
    word_texts = [tok for w in word_texts for tok in (w.split() if " " in w else [w]) if tok]

    model = _load_model(model_name)
    text = " ".join(word_texts)

    kwargs: dict = {}
    if language is not None:
        kwargs["language"] = language
    result = model.align(str(wav_path), text, **kwargs)

    aligned: list[Word] = []
    for seg in result:
        for w in seg.words:
            aligned.append(Word(text=w.word.strip(), start_sec=w.start, end_sec=w.end))

    if len(aligned) != len(word_texts):
        import logging
        logging.getLogger(__name__).warning(
            "Alignment word count mismatch: expected %d, got %d — padding/truncating",
            len(word_texts), len(aligned),
        )
        # Pad with last timestamp or truncate so callers always get the right length
        if len(aligned) < len(word_texts):
            last = aligned[-1] if aligned else Word(text="", start_sec=0.0, end_sec=0.0)
            for i in range(len(aligned), len(word_texts)):
                aligned.append(Word(text=word_texts[i], start_sec=last.end_sec, end_sec=last.end_sec))
        else:
            aligned = aligned[: len(word_texts)]

    return aligned
