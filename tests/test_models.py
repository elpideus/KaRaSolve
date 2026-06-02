from dataclasses import field
from karasolve.models import Word, Caption, Settings, RunContext, WordInLine


def test_word_fields():
    w = Word(text="hello", start_sec=0.0, end_sec=0.5)
    assert w.text == "hello"
    assert w.start_sec == 0.0
    assert w.end_sec == 0.5


def test_word_speaker_defaults_to_none():
    w = Word(text="hello", start_sec=0.0, end_sec=0.5)
    assert w.speaker is None


def test_word_speaker_can_be_set():
    w = Word(text="hello", start_sec=0.0, end_sec=0.5, speaker="SPEAKER_00")
    assert w.speaker == "SPEAKER_00"


def test_caption_fields():
    c = Caption(lines=["hello world"], start_sec=0.0, end_sec=1.0)
    assert c.lines == ["hello world"]
    assert c.start_sec == 0.0
    assert c.end_sec == 1.0


def test_caption_speaker_defaults_to_none():
    c = Caption(lines=["hello"], start_sec=0.0, end_sec=1.0)
    assert c.speaker is None


def test_caption_speaker_can_be_set():
    c = Caption(lines=["hello"], start_sec=0.0, end_sec=1.0, speaker="SPEAKER_01")
    assert c.speaker == "SPEAKER_01"


def test_settings_fields():
    s = Settings(
        audio_track_index=1,
        video_track_index=2,
        template_item=object(),
        whisper_model="base",
        max_words_per_line=5,
        max_lines=2,
        strip_punctuation=False,
    )
    assert s.audio_track_index == 1
    assert s.video_track_index == 2
    assert s.whisper_model == "base"
    assert s.max_words_per_line == 5
    assert s.max_lines == 2
    assert s.strip_punctuation is False


def test_settings_speaker_defaults():
    s = Settings(
        audio_track_index=1, video_track_index=2, template_item=None,
        whisper_model="base", max_words_per_line=5, max_lines=2,
        strip_punctuation=False,
    )
    assert s.speaker_count == 1
    assert s.speaker_base_colors == [(1.0, 1.0, 1.0)]
    assert s.speaker_highlight_colors == [(1.0, 1.0, 0.0)]


def test_settings_highlight_defaults():
    s = Settings(
        audio_track_index=1, video_track_index=2, template_item=None,
        whisper_model="base", max_words_per_line=5, max_lines=2,
        strip_punctuation=False,
    )
    assert s.highlight_spoken_word is False


def test_run_context_holds_settings():
    s = Settings(
        audio_track_index=1, video_track_index=2, template_item=None,
        whisper_model="base", max_words_per_line=5, max_lines=2,
        strip_punctuation=False,
    )
    ctx = RunContext(resolve=None, project=None, timeline=None, media_pool=None, settings=s)
    assert ctx.settings.whisper_model == "base"


def test_word_in_line_fields():
    w = WordInLine(text="hello", start_sec=0.0, end_sec=0.5, char_start=0, char_end=4)
    assert w.text == "hello"
    assert w.char_start == 0
    assert w.char_end == 4


def test_caption_words_defaults_to_none():
    c = Caption(lines=["hello"], start_sec=0.0, end_sec=1.0)
    assert c.words is None
