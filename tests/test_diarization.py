# tests/test_diarization.py
from unittest.mock import patch, MagicMock
from pathlib import Path
import pytest
from karasolve.models import Word
from karasolve.pipeline.diarization import assign_speakers, _find_speaker_for_word


# --- _find_speaker_for_word ---

def _seg(label, start, end):
    """Build a minimal fake pyannote (segment, track, label) tuple."""
    seg = MagicMock()
    seg.start = start
    seg.end = end
    return (seg, "A", label)


def test_find_speaker_exact_match():
    segments = [_seg("SPEAKER_00", 0.0, 1.0), _seg("SPEAKER_01", 1.0, 2.0)]
    assert _find_speaker_for_word(0.5, segments) == "SPEAKER_00"


def test_find_speaker_uses_nearest_midpoint_when_no_overlap():
    # word at 0.9 sec, seg 0 ends at 0.5, seg 1 starts at 1.5
    segments = [_seg("SPEAKER_00", 0.0, 0.5), _seg("SPEAKER_01", 1.5, 2.0)]
    # midpoint of seg0 = 0.25 (dist 0.65), midpoint of seg1 = 1.75 (dist 0.85)
    assert _find_speaker_for_word(0.9, segments) == "SPEAKER_00"


def test_find_speaker_returns_none_when_no_segments():
    assert _find_speaker_for_word(1.0, []) is None


# --- assign_speakers ---

def _make_words():
    return [
        Word("hello", 0.1, 0.5),
        Word("world", 0.6, 1.0),
        Word("foo",   1.1, 1.5),
    ]


def test_assign_speakers_mutates_in_place(tmp_path):
    (tmp_path / "config.yaml").write_text("")
    fake_seg0 = MagicMock(); fake_seg0.start = 0.0; fake_seg0.end = 0.8
    fake_seg1 = MagicMock(); fake_seg1.start = 0.9; fake_seg1.end = 2.0
    fake_annotation = MagicMock()
    fake_annotation.itertracks.return_value = [
        (fake_seg0, "A", "SPEAKER_00"),
        (fake_seg1, "A", "SPEAKER_01"),
    ]
    # Handle both pyannote 3.x (bare Annotation) and 4.x (DiarizeOutput.speaker_diarization)
    fake_annotation.speaker_diarization = fake_annotation
    fake_pipeline = MagicMock(return_value=fake_annotation)

    with patch("karasolve.pipeline.diarization.diarization_cache_dir", return_value=tmp_path), \
         patch("karasolve.pipeline.diarization.is_diarization_cached", return_value=True), \
         patch("karasolve.pipeline.diarization._load_pipeline", return_value=fake_pipeline), \
         patch("karasolve.pipeline.diarization._load_audio", return_value={}):
        words = _make_words()
        assign_speakers(words, Path("audio.wav"), speaker_count=2)
        # Words are matched by start_sec:
        # word[0] at 0.1 -> seg0 (0.0-0.8) -> SPEAKER_00
        # word[1] at 0.6 -> seg0 (0.0-0.8) -> SPEAKER_00
        # word[2] at 1.1 -> seg1 (0.9-2.0) -> SPEAKER_01
        assert words[0].speaker == "SPEAKER_00"
        assert words[1].speaker == "SPEAKER_00"
        assert words[2].speaker == "SPEAKER_01"


def test_assign_speakers_raises_when_not_cached():
    with patch("karasolve.pipeline.diarization.is_diarization_cached", return_value=False):
        with pytest.raises(RuntimeError, match="not downloaded"):
            assign_speakers(_make_words(), Path("audio.wav"), speaker_count=2)


def test_assign_speakers_clamps_excess_speakers(tmp_path):
    """When pyannote detects 3 speakers but user said 2, wrap by modulo."""
    (tmp_path / "config.yaml").write_text("")

    seg0 = MagicMock(); seg0.start = 0.0; seg0.end = 0.4
    seg1 = MagicMock(); seg1.start = 0.5; seg1.end = 0.9
    seg2 = MagicMock(); seg2.start = 1.0; seg2.end = 1.6

    fake_annotation = MagicMock()
    fake_annotation.itertracks.return_value = [
        (seg0, "A", "SPEAKER_00"),
        (seg1, "A", "SPEAKER_01"),
        (seg2, "A", "SPEAKER_02"),
    ]
    # Handle both pyannote 3.x (bare Annotation) and 4.x (DiarizeOutput.speaker_diarization)
    fake_annotation.speaker_diarization = fake_annotation
    fake_pipeline = MagicMock(return_value=fake_annotation)

    with patch("karasolve.pipeline.diarization.diarization_cache_dir", return_value=tmp_path), \
         patch("karasolve.pipeline.diarization.is_diarization_cached", return_value=True), \
         patch("karasolve.pipeline.diarization._load_pipeline", return_value=fake_pipeline), \
         patch("karasolve.pipeline.diarization._load_audio", return_value={}):
        words = [Word("a", 0.1, 0.3), Word("b", 0.6, 0.8), Word("c", 1.1, 1.4)]
        assign_speakers(words, Path("audio.wav"), speaker_count=2)
        # SPEAKER_02 (index 2) % 2 = 0 → mapped to SPEAKER_00
        assert words[0].speaker == "SPEAKER_00"
        assert words[1].speaker == "SPEAKER_01"
        assert words[2].speaker == "SPEAKER_00"
