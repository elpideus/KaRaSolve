from __future__ import annotations
import re

_TIMESTAMP_RE = re.compile(
    r'^\d{2}:\d{2}:\d{2}[,.]\d{3}\s*-->\s*\d{2}:\d{2}:\d{2}[,.]\d{3}'
)
_TAG_RE = re.compile(r'<[^>]+>')


def parse(srt_text: str) -> list[str]:
    """Extract a flat ordered list of words from SRT text.

    Processes blocks separated by blank lines. Within each block:
    - First non-blank line is the sequence number (skipped).
    - Second non-blank line is the timestamp (skipped if it matches timestamp format).
    - Remaining lines are subtitle text (HTML tags stripped, words extracted).

    Returns [] for empty or unparseable input.
    """
    words: list[str] = []
    for block in re.split(r'\n\s*\n', srt_text.strip()):
        lines = [l.strip() for l in block.splitlines() if l.strip()]
        if len(lines) < 1:
            continue
        # lines[0] = sequence number (always skip)
        # Determine where text starts: after sequence number and optional timestamp
        text_start = 1
        if len(lines) > 1 and _TIMESTAMP_RE.match(lines[1]):
            text_start = 2
        # Process text lines (lines[text_start:])
        for text_line in lines[text_start:]:
            clean = _TAG_RE.sub("", text_line).strip()
            words.extend(w for w in clean.split() if w)
    return words
