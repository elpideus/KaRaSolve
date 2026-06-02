"""Tests for forced alignment module."""
from __future__ import annotations
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from karasolve.pipeline.alignment import align
from karasolve.models import Word


def _fake_stable_result(word_texts: list[str]) -> MagicMock:
    """Build a fake stable-whisper result with one segment per word."""
    words = []
    t = 0.0
    for i, text in enumerate(word_texts):
        w = MagicMock()
        w.word = text
        w.start = t
        w.end = t + 0.4
        words.append(w)
        t += 0.4

    seg = MagicMock()
    seg.words = words

    result = MagicMock()
    result.__iter__ = MagicMock(return_value=iter([seg]))
    return result


@patch("karasolve.pipeline.alignment._load_model")
@patch("pathlib.Path.exists", return_value=True)
def test_align_returns_correct_word_count(mock_exists, mock_load_model):
    model = MagicMock()
    mock_load_model.return_value = model
    model.align.return_value = _fake_stable_result(["hello", "world"])

    result = align(Path("fake.wav"), ["hello", "world"], "base")

    assert len(result) == 2
    assert result[0].text == "hello"
    assert result[1].text == "world"


@patch("karasolve.pipeline.alignment._load_model")
@patch("pathlib.Path.exists", return_value=True)
def test_align_sets_timestamps(mock_exists, mock_load_model):
    model = MagicMock()
    mock_load_model.return_value = model
    model.align.return_value = _fake_stable_result(["hi"])

    result = align(Path("fake.wav"), ["hi"], "base")

    assert result[0].start_sec == pytest.approx(0.0)
    assert result[0].end_sec == pytest.approx(0.4)


@patch("karasolve.pipeline.alignment._load_model")
@patch("pathlib.Path.exists", return_value=True)
def test_align_raises_on_word_count_mismatch(mock_exists, mock_load_model):
    model = MagicMock()
    mock_load_model.return_value = model
    # stable-whisper returns 1 word but we expected 2
    model.align.return_value = _fake_stable_result(["hello"])

    with pytest.raises(ValueError, match="word count mismatch"):
        align(Path("fake.wav"), ["hello", "world"], "base")


@patch("karasolve.pipeline.alignment._load_model")
@patch("pathlib.Path.exists", return_value=True)
def test_align_passes_joined_text_to_model(mock_exists, mock_load_model):
    model = MagicMock()
    mock_load_model.return_value = model
    model.align.return_value = _fake_stable_result(["a", "b", "c"])

    align(Path("fake.wav"), ["a", "b", "c"], "large-v3")

    mock_load_model.assert_called_once_with("large-v3")
    call_args = model.align.call_args
    assert call_args[0][1] == "a b c"


@patch("karasolve.pipeline.alignment._load_model")
@patch("pathlib.Path.exists", return_value=True)
def test_align_handles_multiple_segments(mock_exists, mock_load_model):
    model = MagicMock()
    mock_load_model.return_value = model

    # Two segments, one word each
    w1 = MagicMock(); w1.word = "hello"; w1.start = 0.0; w1.end = 0.4
    w2 = MagicMock(); w2.word = "world"; w2.start = 0.5; w2.end = 0.9
    seg1 = MagicMock(); seg1.words = [w1]
    seg2 = MagicMock(); seg2.words = [w2]
    result = MagicMock()
    result.__iter__ = MagicMock(return_value=iter([seg1, seg2]))
    model.align.return_value = result

    out = align(Path("fake.wav"), ["hello", "world"], "base")

    assert len(out) == 2
    assert out[0].text == "hello"
    assert out[1].text == "world"
    assert out[1].end_sec == pytest.approx(0.9)


@patch("karasolve.pipeline.alignment._load_model")
@patch("pathlib.Path.exists", return_value=True)
def test_align_rejects_word_texts_with_spaces(mock_exists, mock_load_model):
    mock_load_model.return_value = MagicMock()
    with pytest.raises(ValueError, match="must not contain spaces"):
        align(Path("fake.wav"), ["New York", "city"], "base")


def test_align_raises_for_missing_wav():
    with pytest.raises(FileNotFoundError):
        align(Path("nonexistent.wav"), ["hello"], "base")
