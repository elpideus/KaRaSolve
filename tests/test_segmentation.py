import pytest
from karasolve.models import Word, Caption, WordInLine, Settings
from karasolve.pipeline.segmentation import segment


def _settings(max_words: int, max_lines: int) -> Settings:
    return Settings(
        audio_track_index=1, video_track_index=2, template_item=None,
        whisper_model="base", max_words_per_line=max_words,
        max_lines=max_lines, strip_punctuation=False,
    )


def _words(texts: list[str]) -> list[Word]:
    words = []
    for i, t in enumerate(texts):
        words.append(Word(text=t, start_sec=float(i), end_sec=float(i) + 0.9))
    return words


def test_empty_input_returns_empty():
    assert segment([], _settings(5, 1)) == []


def test_single_line_single_word():
    captions = segment(_words(["hello"]), _settings(5, 1))
    assert len(captions) == 1
    assert captions[0].lines == ["hello"]
    assert captions[0].start_sec == 0.0
    assert captions[0].end_sec == 0.9


def test_single_line_respects_max_words():
    captions = segment(_words(["a", "b", "c", "d", "e", "f"]), _settings(3, 1))
    assert len(captions) == 2
    assert captions[0].lines == ["a b c"]
    assert captions[1].lines == ["d e f"]


def test_single_line_partial_last_chunk():
    captions = segment(_words(["a", "b", "c", "d", "e"]), _settings(3, 1))
    assert len(captions) == 2
    assert captions[1].lines == ["d e"]


def test_multiline_groups_correctly():
    words = _words(["a", "b", "c", "d", "e", "f"])
    captions = segment(words, _settings(2, 2))
    assert len(captions) == 2
    assert captions[0].lines == ["a b", "c d"]
    assert captions[1].lines == ["e f"]


def test_timestamps_are_correct():
    words = _words(["a", "b", "c", "d"])
    captions = segment(words, _settings(2, 1))
    assert captions[0].start_sec == 0.0
    assert captions[0].end_sec == pytest.approx(1.9)
    assert captions[1].start_sec == 2.0
    assert captions[1].end_sec == pytest.approx(3.9)


def test_multiline_timestamps_span_all_lines():
    words = _words(["a", "b", "c", "d"])
    captions = segment(words, _settings(2, 2))
    assert len(captions) == 1
    assert captions[0].start_sec == 0.0
    assert captions[0].end_sec == pytest.approx(3.9)


def test_max_lines_1_is_same_as_single_line():
    words = _words(["x", "y", "z"])
    captions_single = segment(words, _settings(2, 1))
    assert captions_single[0].lines == ["x y"]
    assert captions_single[1].lines == ["z"]


def test_more_words_than_max_words_times_max_lines():
    words = _words(list("abcdefghij"))
    captions = segment(words, _settings(3, 2))
    # 3 words * 2 lines = 6 words per caption block
    # 10 words → 1 full block (a b c / d e f) + 1 partial (g h i / j)
    assert len(captions) == 2
    assert captions[0].lines == ["a b c", "d e f"]
    assert captions[1].lines == ["g h i", "j"]


def test_invalid_settings_raises():
    with pytest.raises(ValueError):
        segment(_words(["a"]), _settings(0, 1))


def _karaoke_settings(max_words: int, max_lines: int) -> Settings:
    return Settings(
        audio_track_index=1, video_track_index=2, template_item=None,
        whisper_model="base", max_words_per_line=max_words,
        max_lines=max_lines, strip_punctuation=False,
        highlight_spoken_word=True,
    )


def test_karaoke_off_leaves_words_none():
    words = _words(["hello", "world"])
    captions = segment(words, _settings(5, 1))
    assert captions[0].words is None


def test_karaoke_on_populates_words():
    words = _words(["hello", "world"])
    captions = segment(words, _karaoke_settings(5, 1))
    assert captions[0].words is not None
    assert len(captions[0].words) == 2


def test_karaoke_word_timings():
    words = [
        Word(text="hello", start_sec=0.0, end_sec=0.5),
        Word(text="world", start_sec=0.6, end_sec=1.2),
    ]
    captions = segment(words, _karaoke_settings(5, 1))
    w = captions[0].words
    assert w[0].start_sec == 0.0
    assert w[0].end_sec == 0.5
    assert w[1].start_sec == 0.6
    assert w[1].end_sec == 1.2


def test_karaoke_char_offsets_single_line():
    # joined text = "hello world"
    # "hello" -> 0..4, "world" -> 6..10
    words = [
        Word(text="hello", start_sec=0.0, end_sec=0.5),
        Word(text="world", start_sec=0.6, end_sec=1.2),
    ]
    captions = segment(words, _karaoke_settings(5, 1))
    w = captions[0].words
    assert w[0].char_start == 0
    assert w[0].char_end == 4
    assert w[1].char_start == 6
    assert w[1].char_end == 10


def test_karaoke_char_offsets_multiline():
    # lines = ["a b", "c d"], joined = "a b\nc d"
    # offsets: a=0..0, b=2..2, c=4..4, d=6..6
    words = [
        Word(text="a", start_sec=0.0, end_sec=0.2),
        Word(text="b", start_sec=0.3, end_sec=0.5),
        Word(text="c", start_sec=0.6, end_sec=0.8),
        Word(text="d", start_sec=0.9, end_sec=1.1),
    ]
    captions = segment(words, _karaoke_settings(2, 2))
    assert len(captions) == 1
    w = captions[0].words
    joined = "\n".join(captions[0].lines)
    assert joined == "a b\nc d"
    assert w[0].char_start == 0 and w[0].char_end == 0   # "a"
    assert w[1].char_start == 2 and w[1].char_end == 2   # "b"
    assert w[2].char_start == 4 and w[2].char_end == 4   # "c"
    assert w[3].char_start == 6 and w[3].char_end == 6   # "d"


def _words_with_speakers(specs: list[tuple[str, str | None]]) -> list[Word]:
    """Build Word list from (text, speaker) pairs with auto-timestamps."""
    result = []
    for i, (text, speaker) in enumerate(specs):
        result.append(Word(
            text=text,
            start_sec=float(i),
            end_sec=float(i) + 0.9,
            speaker=speaker,
        ))
    return result


def test_speaker_change_always_starts_new_caption():
    words = _words_with_speakers([
        ("hello", "SPEAKER_00"),
        ("world", "SPEAKER_01"),
    ])
    captions = segment(words, _settings(5, 2))
    assert len(captions) == 2
    assert captions[0].lines == ["hello"]
    assert captions[1].lines == ["world"]


def test_speaker_change_mid_line_breaks_before_new_speaker():
    # max_words=4, mid-sentence speaker change at word index 2
    words = _words_with_speakers([
        ("a", "SPEAKER_00"),
        ("b", "SPEAKER_00"),
        ("c", "SPEAKER_01"),
        ("d", "SPEAKER_01"),
    ])
    captions = segment(words, _settings(4, 1))
    assert len(captions) == 2
    assert captions[0].lines == ["a b"]
    assert captions[1].lines == ["c d"]


def test_caption_speaker_set_from_first_word():
    words = _words_with_speakers([
        ("hello", "SPEAKER_00"),
        ("world", "SPEAKER_01"),
    ])
    captions = segment(words, _settings(5, 1))
    assert captions[0].speaker == "SPEAKER_00"
    assert captions[1].speaker == "SPEAKER_01"


def test_no_speaker_leaves_caption_speaker_none():
    words = _words(["hello", "world"])
    captions = segment(words, _settings(5, 1))
    assert captions[0].speaker is None


def test_same_speaker_does_not_break_caption():
    words = _words_with_speakers([
        ("a", "SPEAKER_00"),
        ("b", "SPEAKER_00"),
        ("c", "SPEAKER_00"),
    ])
    captions = segment(words, _settings(5, 1))
    assert len(captions) == 1
    assert captions[0].lines == ["a b c"]


def test_speaker_change_at_line_boundary_still_breaks():
    # max_words=2, max_lines=2 → caption holds 4 words
    # words 0-1: SPEAKER_00, words 2-3: SPEAKER_01
    # speaker change falls exactly at line boundary but MUST still break
    words = _words_with_speakers([
        ("a", "SPEAKER_00"),
        ("b", "SPEAKER_00"),
        ("c", "SPEAKER_01"),
        ("d", "SPEAKER_01"),
    ])
    captions = segment(words, _settings(2, 2))
    assert len(captions) == 2
    assert captions[0].lines == ["a b"]
    assert captions[1].lines == ["c d"]
