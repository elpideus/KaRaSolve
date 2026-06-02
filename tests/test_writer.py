from unittest.mock import MagicMock, patch, call
import pytest
from karasolve.models import Caption, Settings, RunContext, WordInLine
from karasolve.pipeline.writer import write_captions, _set_text, _get_comp


def _make_ctx(fps: str = "24", start_frame: int = 0) -> RunContext:
    timeline = MagicMock()
    timeline.GetSetting.return_value = fps
    timeline.GetStartFrame.return_value = start_frame
    media_pool = MagicMock()
    settings = Settings(
        audio_track_index=1, video_track_index=2, template_item=MagicMock(),
        whisper_model="base", max_words_per_line=5, max_lines=2,
        strip_punctuation=False,
    )
    resolve = MagicMock()
    resolve.GetCurrentPage.return_value = "edit"
    return RunContext(
        resolve=resolve, project=None,
        timeline=timeline, media_pool=media_pool, settings=settings,
    )


def test_places_each_caption():
    ctx = _make_ctx(fps="24", start_frame=0)
    placed_item = MagicMock()
    comp = MagicMock()
    tool = MagicMock()
    placed_item.GetFusionCompByIndex.return_value = comp
    comp.FindToolByID.return_value = tool
    ctx.media_pool.AppendToTimeline.return_value = [placed_item]

    captions = [
        Caption(lines=["hello world"], start_sec=1.0, end_sec=2.0),
        Caption(lines=["foo bar"], start_sec=3.0, end_sec=4.0),
    ]
    count = write_captions(captions, ctx)
    assert count == 2
    assert ctx.media_pool.AppendToTimeline.call_count == 2


def test_sets_text_on_placed_item():
    ctx = _make_ctx(fps="24", start_frame=0)
    placed_item = MagicMock()
    comp = MagicMock()
    tool = MagicMock()
    placed_item.GetFusionCompByIndex.return_value = comp
    comp.FindToolByID.return_value = tool
    ctx.media_pool.AppendToTimeline.return_value = [placed_item]

    write_captions([Caption(lines=["line one", "line two"], start_sec=0.0, end_sec=1.0)], ctx)
    assert tool.StyledText == "line one\nline two"


def test_continues_on_append_failure():
    ctx = _make_ctx(fps="24", start_frame=0)
    ctx.media_pool.AppendToTimeline.return_value = None

    captions = [
        Caption(lines=["a"], start_sec=0.0, end_sec=1.0),
        Caption(lines=["b"], start_sec=1.0, end_sec=2.0),
    ]
    count = write_captions(captions, ctx)
    assert count == 0
    assert ctx.media_pool.AppendToTimeline.call_count == 2


def test_continues_on_none_element_in_result():
    ctx = _make_ctx(fps="24", start_frame=0)
    ctx.media_pool.AppendToTimeline.return_value = [None]
    captions = [Caption(lines=["a"], start_sec=0.0, end_sec=1.0)]
    count = write_captions(captions, ctx)
    assert count == 0


def test_skips_zero_duration_caption():
    ctx = _make_ctx(fps="24", start_frame=0)
    captions = [Caption(lines=["hi"], start_sec=1.0, end_sec=1.0)]
    count = write_captions(captions, ctx)
    assert count == 0
    ctx.media_pool.AppendToTimeline.assert_not_called()


def test_frame_calculation_with_offset():
    ctx = _make_ctx(fps="24", start_frame=48)
    placed_item = MagicMock()
    comp = MagicMock()
    placed_item.GetFusionCompByIndex.return_value = comp
    comp.FindToolByID.return_value = MagicMock()
    ctx.media_pool.AppendToTimeline.return_value = [placed_item]

    write_captions([Caption(lines=["x"], start_sec=1.0, end_sec=2.0)], ctx)
    call_args = ctx.media_pool.AppendToTimeline.call_args[0][0][0]
    # 48 offset + 1.0*24 = 72
    assert call_args["recordFrame"] == 72


def test_caption_duration_includes_final_frame():
    ctx = _make_ctx(fps="24", start_frame=0)
    placed_item = MagicMock()
    comp = MagicMock()
    placed_item.GetFusionCompByIndex.return_value = comp
    comp.FindToolByID.return_value = MagicMock()
    ctx.media_pool.AppendToTimeline.return_value = [placed_item]

    write_captions([Caption(lines=["x"], start_sec=0.0, end_sec=1.0)], ctx)
    call_args = ctx.media_pool.AppendToTimeline.call_args[0][0][0]
    assert call_args["endFrame"] == 24


def test_set_text_skips_when_no_tool():
    item = MagicMock()
    comp = MagicMock()
    item.GetFusionCompByIndex.return_value = comp
    comp.FindToolByID.return_value = None
    _set_text(item, "hello")
    # Should not raise; tool is None → no assignment


def _make_karaoke_ctx(
    fps: str = "24",
    start_frame: int = 0,
) -> RunContext:
    timeline = MagicMock()
    timeline.GetSetting.return_value = fps
    timeline.GetStartFrame.return_value = start_frame
    media_pool = MagicMock()
    settings = Settings(
        audio_track_index=1, video_track_index=2, template_item=MagicMock(),
        whisper_model="base", max_words_per_line=5, max_lines=2,
        strip_punctuation=False,
        highlight_spoken_word=True,
    )
    resolve = MagicMock()
    resolve.GetCurrentPage.return_value = "edit"
    return RunContext(
        resolve=resolve, project=None,
        timeline=timeline, media_pool=media_pool, settings=settings,
    )


def _make_word(text: str, start: float, end: float, cs: int, ce: int) -> WordInLine:
    return WordInLine(text=text, start_sec=start, end_sec=end, char_start=cs, char_end=ce)


def test_karaoke_places_one_clip_per_word():
    ctx = _make_karaoke_ctx()
    placed_item = MagicMock()
    comp = MagicMock()
    tool = MagicMock()
    placed_item.GetFusionCompByIndex.return_value = comp
    comp.FindToolByID.return_value = tool
    ctx.media_pool.AppendToTimeline.return_value = [placed_item]

    words = [
        _make_word("hello", 0.0, 0.5, 0, 4),
        _make_word("world", 0.6, 1.0, 6, 10),
    ]
    caption = Caption(lines=["hello world"], start_sec=0.0, end_sec=1.0, words=words)

    with patch("karasolve.pipeline.writer.apply_colored_text") as mock_color:
        count = write_captions([caption], ctx)

    assert count == 2                                          # only word clips counted
    assert ctx.media_pool.AppendToTimeline.call_count == 3    # word + gap + word
    assert mock_color.call_count == 2                         # coloring only on word clips


def test_karaoke_gap_clip_sets_plain_text():
    ctx = _make_karaoke_ctx(fps="24", start_frame=0)
    placed_item = MagicMock()
    comp = MagicMock()
    tool = MagicMock()
    placed_item.GetFusionCompByIndex.return_value = comp
    comp.FindToolByID.return_value = tool
    ctx.media_pool.AppendToTimeline.return_value = [placed_item]

    # 0.5 -> 0.6 is a 2-frame gap at 24fps
    words = [
        _make_word("hello", 0.0, 0.5, 0, 4),
        _make_word("world", 0.6, 1.0, 6, 10),
    ]
    caption = Caption(lines=["hello world"], start_sec=0.0, end_sec=1.0, words=words)

    with patch("karasolve.pipeline.writer.apply_colored_text") as mock_color:
        write_captions([caption], ctx)

    # 3 calls: word1, gap, word2
    assert ctx.media_pool.AppendToTimeline.call_count == 3
    # gap clip frame range: start=int(0.5*24)=12, end=int(0.6*24)-1=13, duration=2
    gap_call = ctx.media_pool.AppendToTimeline.call_args_list[1][0][0][0]
    assert gap_call["recordFrame"] == 12
    assert gap_call["endFrame"] == 2
    # apply_colored_text never called for gap
    assert mock_color.call_count == 2


def test_karaoke_no_gap_clip_when_words_contiguous():
    ctx = _make_karaoke_ctx(fps="24", start_frame=0)
    placed_item = MagicMock()
    comp = MagicMock()
    tool = MagicMock()
    placed_item.GetFusionCompByIndex.return_value = comp
    comp.FindToolByID.return_value = tool
    ctx.media_pool.AppendToTimeline.return_value = [placed_item]

    # words touch exactly — no gap
    words = [
        _make_word("hello", 0.0, 0.5, 0, 4),
        _make_word("world", 0.5, 1.0, 6, 10),
    ]
    caption = Caption(lines=["hello world"], start_sec=0.0, end_sec=1.0, words=words)

    with patch("karasolve.pipeline.writer.apply_colored_text"):
        write_captions([caption], ctx)

    assert ctx.media_pool.AppendToTimeline.call_count == 2  # no gap clip


def test_karaoke_calls_apply_colored_text_per_word():
    ctx = _make_karaoke_ctx()
    placed_item = MagicMock()
    comp = MagicMock()
    tool = MagicMock()
    placed_item.GetFusionCompByIndex.return_value = comp
    comp.FindToolByID.return_value = tool
    ctx.media_pool.AppendToTimeline.return_value = [placed_item]

    words = [
        _make_word("hello", 0.0, 0.5, 0, 4),
        _make_word("world", 0.6, 1.0, 6, 10),
    ]
    caption = Caption(lines=["hello world"], start_sec=0.0, end_sec=1.0, words=words)

    with patch("karasolve.pipeline.writer.apply_colored_text") as mock_color:
        write_captions([caption], ctx)

    assert mock_color.call_count == 2
    first_call = mock_color.call_args_list[0]
    assert first_call[0][2] == "hello world"   # full text
    assert first_call[0][3] == [(0, 4, 1.0, 1.0, 0.0)]


def test_karaoke_sets_full_text_before_coloring():
    ctx = _make_karaoke_ctx()
    placed_item = MagicMock()
    comp = MagicMock()
    tool = MagicMock()
    placed_item.GetFusionCompByIndex.return_value = comp
    comp.FindToolByID.return_value = tool
    ctx.media_pool.AppendToTimeline.return_value = [placed_item]

    words = [_make_word("hello", 0.0, 0.5, 0, 4)]
    caption = Caption(lines=["hello world"], start_sec=0.0, end_sec=1.0, words=words)

    with patch("karasolve.pipeline.writer.apply_colored_text"):
        write_captions([caption], ctx)

    assert tool.StyledText == "hello world"


def test_karaoke_contiguous_words_have_no_frame_gap():
    ctx = _make_karaoke_ctx(fps="24", start_frame=0)
    placed_item = MagicMock()
    comp = MagicMock()
    tool = MagicMock()
    placed_item.GetFusionCompByIndex.return_value = comp
    comp.FindToolByID.return_value = tool
    ctx.media_pool.AppendToTimeline.return_value = [placed_item]

    words = [
        _make_word("hello", 0.0, 0.5, 0, 4),
        _make_word("world", 0.5, 1.0, 6, 10),
    ]
    caption = Caption(lines=["hello world"], start_sec=0.0, end_sec=1.0, words=words)

    with patch("karasolve.pipeline.writer.apply_colored_text"):
        write_captions([caption], ctx)

    first = ctx.media_pool.AppendToTimeline.call_args_list[0][0][0][0]
    second = ctx.media_pool.AppendToTimeline.call_args_list[1][0][0][0]
    assert first["recordFrame"] == 0
    assert first["endFrame"] == 12
    assert second["recordFrame"] == 12
    assert second["endFrame"] == 12



def test_karaoke_skips_zero_duration_word():
    ctx = _make_karaoke_ctx()
    words = [_make_word("hi", 1.0, 1.0, 0, 1)]  # zero duration
    caption = Caption(lines=["hi"], start_sec=1.0, end_sec=1.0, words=words)

    with patch("karasolve.pipeline.writer.apply_colored_text"):
        count = write_captions([caption], ctx)

    assert count == 0
    ctx.media_pool.AppendToTimeline.assert_not_called()


def test_get_comp_falls_back_to_index_zero():
    item = MagicMock()
    item.GetFusionCompByIndex.side_effect = lambda idx: None if idx == 1 else MagicMock()
    comp = _get_comp(item)
    assert comp is not None
    assert item.GetFusionCompByIndex.call_args_list == [call(1), call(0)]


def test_get_comp_returns_none_if_both_fail():
    item = MagicMock()
    item.GetFusionCompByIndex.return_value = None
    assert _get_comp(item) is None


def _make_multi_speaker_ctx(fps: str = "24", start_frame: int = 0) -> RunContext:
    timeline = MagicMock()
    timeline.GetSetting.return_value = fps
    timeline.GetStartFrame.return_value = start_frame
    media_pool = MagicMock()
    settings = Settings(
        audio_track_index=1, video_track_index=2, template_item=MagicMock(),
        whisper_model="base", max_words_per_line=5, max_lines=2,
        strip_punctuation=False,
        speaker_count=2,
        speaker_base_colors=[(1.0, 0.0, 0.0), (0.0, 0.0, 1.0)],
        speaker_highlight_colors=[(1.0, 1.0, 0.0), (0.0, 1.0, 1.0)],
    )
    resolve = MagicMock()
    resolve.GetCurrentPage.return_value = "edit"
    return RunContext(
        resolve=resolve, project=None,
        timeline=timeline, media_pool=media_pool, settings=settings,
    )


def test_plain_single_speaker_no_base_color_applied():
    """speaker_count==1: base color NOT applied, template default used."""
    ctx = _make_ctx()
    placed_item = MagicMock()
    comp = MagicMock()
    tool = MagicMock()
    placed_item.GetFusionCompByIndex.return_value = comp
    comp.FindToolByID.return_value = tool
    ctx.media_pool.AppendToTimeline.return_value = [placed_item]

    with patch("karasolve.pipeline.writer.apply_colored_text") as mock_color:
        write_captions([Caption(lines=["hello"], start_sec=0.0, end_sec=1.0)], ctx)

    mock_color.assert_not_called()


def test_plain_multi_speaker_applies_base_color():
    """speaker_count>1: base color applied via full-span StyledTextCLS."""
    ctx = _make_multi_speaker_ctx()
    placed_item = MagicMock()
    comp = MagicMock()
    tool = MagicMock()
    placed_item.GetFusionCompByIndex.return_value = comp
    comp.FindToolByID.return_value = tool
    ctx.media_pool.AppendToTimeline.return_value = [placed_item]

    caption = Caption(lines=["hello"], start_sec=0.0, end_sec=1.0, speaker="SPEAKER_00")

    with patch("karasolve.pipeline.writer.apply_colored_text") as mock_color:
        write_captions([caption], ctx)

    mock_color.assert_called_once()
    call_args = mock_color.call_args[0]
    # color_ranges: full span with SPEAKER_00 base color (1.0, 0.0, 0.0)
    assert call_args[3] == [(0, len("hello") - 1, 1.0, 0.0, 0.0)]


def test_karaoke_uses_per_speaker_highlight_color():
    """Karaoke clips use the speaker's highlight color, not a global one."""
    ctx = _make_multi_speaker_ctx()
    ctx.settings.highlight_spoken_word = True
    placed_item = MagicMock()
    comp = MagicMock()
    tool = MagicMock()
    placed_item.GetFusionCompByIndex.return_value = comp
    comp.FindToolByID.return_value = tool
    ctx.media_pool.AppendToTimeline.return_value = [placed_item]

    words = [_make_word("hello", 0.0, 0.5, 0, 4)]
    caption = Caption(
        lines=["hello"], start_sec=0.0, end_sec=0.5, words=words,
        speaker="SPEAKER_01",
    )

    with patch("karasolve.pipeline.writer.apply_colored_text") as mock_color:
        write_captions([caption], ctx)

    assert mock_color.call_count == 1
    call_args = mock_color.call_args[0]
    # SPEAKER_01 has highlight (0.0, 1.0, 1.0)
    assert call_args[3] == [(0, 4, 0.0, 1.0, 1.0)]
