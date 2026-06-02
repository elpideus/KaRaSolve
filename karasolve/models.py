"""Shared data types for the KaRaSolve pipeline."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Word:
    """A single transcribed word with its timing."""
    text: str
    start_sec: float
    end_sec: float
    speaker: str | None = None


@dataclass
class WordInLine:
    """A word with character offsets into the joined caption text.

    char_start/char_end are 0-based inclusive indices into "\\n".join(caption.lines).
    """
    text: str
    start_sec: float
    end_sec: float
    char_start: int
    char_end: int


@dataclass
class Caption:
    """A caption block: one or more lines of text with timing.

    words=None  → plain mode (1 clip per caption)
    words=list  → karaoke mode (1 clip per word + coloring)
    """
    lines: list[str]
    start_sec: float
    end_sec: float
    words: list[WordInLine] | None = None
    speaker: str | None = None


@dataclass
class Settings:
    """User-defined settings passed through the entire pipeline."""
    audio_track_index: int
    video_track_index: int
    template_item: Any
    whisper_model: str
    max_words_per_line: int
    max_lines: int
    strip_punctuation: bool
    highlight_spoken_word: bool = False
    highlight_pre_pad_ms: int = 0
    highlight_post_pad_ms: int = 0
    speaker_count: int = 1
    speaker_base_colors: list[tuple[float, float, float]] = field(
        default_factory=lambda: [(1.0, 1.0, 1.0)]
    )
    speaker_highlight_colors: list[tuple[float, float, float]] = field(
        default_factory=lambda: [(1.0, 1.0, 0.0)]
    )
    language: str | None = None


@dataclass
class RunContext:
    """Wires Resolve scripting objects and user settings together."""
    resolve: Any
    project: Any
    timeline: Any
    media_pool: Any
    settings: Settings
