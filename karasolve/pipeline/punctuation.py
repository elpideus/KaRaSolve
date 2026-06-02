"""Post-processing step that restores punctuation and capitalisation to a
flat word list produced by Whisper.

Calls oliverguhr/fullstop-punctuation-multilang-large directly via the
transformers pipeline API, bypassing the deepmultilingualpunctuation wrapper
which uses the removed `grouped_entities` kwarg from transformers 4.x.

Words are joined into a single string per chunk so the model has full sentence
context; token predictions are mapped back to words via character offsets.
"""
from __future__ import annotations
import re

from karasolve.models import Word

_pipe = None
_I_PREFIX_RE = re.compile(r"^i('|$)")
_CHUNK = 250


def _get_pipe():
    global _pipe
    if _pipe is None:
        import torch
        from transformers import pipeline as hf_pipeline
        from karasolve.ui.punctuation_cache import is_punctuation_cached, punctuation_cache_dir

        model_path = str(punctuation_cache_dir()) if is_punctuation_cached() else "oliverguhr/fullstop-punctuation-multilang-large"
        device = 0 if torch.cuda.is_available() else -1
        _pipe = hf_pipeline(
            "token-classification",
            model=model_path,
            aggregation_strategy="none",
            device=device,
        )
    return _pipe


def _predict(pipe, words: list[str]) -> list[tuple[str, str]]:
    result: list[tuple[str, str]] = []
    for i in range(0, len(words), _CHUNK):
        chunk = words[i : i + _CHUNK]
        text = " ".join(chunk)

        spans: list[tuple[int, int]] = []
        pos = 0
        for w in chunk:
            start = text.index(w, pos)
            spans.append((start, start + len(w)))
            pos = start + len(w)

        tags = pipe(text)

        for word, (ws, we) in zip(chunk, spans):
            matching = [
                t for t in tags
                if t.get("start") is not None and t["start"] >= ws and t["end"] <= we + 1
            ]
            label = matching[-1]["entity"] if matching else "0"
            if label in ("O", "LABEL_0"):
                label = "0"
            result.append((word, label))
    return result


def restore(words: list[Word]) -> list[Word]:
    """Return a new word list with punctuation appended and capitalisation applied.

    Falls back to the original list if the model cannot be loaded.
    """
    if not words:
        return words

    try:
        pipe = _get_pipe()
    except Exception as exc:
        print(f"[KaRaSolve] Punctuation model unavailable ({exc}), skipping restoration")
        return words

    texts = [w.text for w in words]
    try:
        tagged = _predict(pipe, texts)
    except Exception as exc:
        print(f"[KaRaSolve] Punctuation prediction failed ({exc}), skipping restoration")
        return words

    result: list[Word] = []
    capitalize_next = True

    for word, (_, punct) in zip(words, tagged):
        text = word.text

        if _I_PREFIX_RE.match(text):
            text = "I" + text[1:]
        elif capitalize_next and text:
            text = text[0].upper() + text[1:]
        capitalize_next = False

        if punct and punct != "0":
            text = text + punct
            if punct in ".!?":
                capitalize_next = True

        result.append(Word(
            text=text,
            start_sec=word.start_sec,
            end_sec=word.end_sec,
            speaker=word.speaker,
        ))

    return result
