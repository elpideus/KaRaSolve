"""Groups a flat list of Word objects into Caption blocks.

Each caption can span up to max_lines lines, each with up to max_words_per_line words.
Captions always break at speaker boundaries.
In karaoke mode, captions include WordInLine objects with character offsets.
"""
from __future__ import annotations
from karasolve.models import Word, Caption, WordInLine, Settings


def segment(words: list[Word], settings: Settings) -> list[Caption]:
    """Group transcribed words into Caption blocks.

    Raises ValueError if max_words_per_line < 1 or max_lines < 1.
    Speaker changes always force a new caption, regardless of line position.
    """
    if not words:
        return []

    if settings.max_words_per_line < 1 or settings.max_lines < 1:
        raise ValueError("max_words_per_line and max_lines must both be >= 1")

    captions: list[Caption] = []
    i = 0

    while i < len(words):
        caption_speaker = words[i].speaker
        lines: list[str] = []
        caption_words: list[Word] = []
        caption_start = words[i].start_sec

        for _ in range(settings.max_lines):
            if i >= len(words):
                break
            # Break before this line if speaker changed
            if caption_words and words[i].speaker != caption_speaker:
                break

            line_words: list[Word] = []
            for _ in range(settings.max_words_per_line):
                if i >= len(words):
                    break
                if words[i].speaker != caption_speaker:
                    break
                line_words.append(words[i])
                i += 1

            if not line_words:
                break

            lines.append(" ".join(w.text for w in line_words))
            caption_words.extend(line_words)

        if not caption_words:
            i += 1
            continue

        caption_end = caption_words[-1].end_sec

        word_in_lines = (
            _build_word_in_lines(caption_words, lines)
            if settings.highlight_spoken_word
            else None
        )

        captions.append(Caption(
            lines=lines,
            start_sec=caption_start,
            end_sec=caption_end,
            words=word_in_lines,
            speaker=caption_speaker,
        ))

    return captions


def _build_word_in_lines(
    words: list[Word],
    lines: list[str],
) -> list[WordInLine]:
    """Build WordInLine objects with character offsets into "\\n".join(lines)."""
    joined = "\n".join(lines)
    result: list[WordInLine] = []
    pos = 0

    for word in words:
        start = joined.index(word.text, pos)
        end = start + len(word.text) - 1
        result.append(WordInLine(
            text=word.text,
            start_sec=word.start_sec,
            end_sec=word.end_sec,
            char_start=start,
            char_end=end,
        ))
        pos = end + 1

    return result
