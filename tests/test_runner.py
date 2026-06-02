import shutil
from pathlib import Path
from unittest.mock import MagicMock, patch, call
import pytest
from karasolve.models import Word, Caption, Settings, RunContext, WordInLine
from karasolve.pipeline.runner import run, RunResult, TrackConflictError


def _make_ctx(video_items=None) -> RunContext:
    timeline = MagicMock()
    timeline.GetItemListInTrack.return_value = video_items or []
    timeline.GetSetting.return_value = "24"
    timeline.GetStartFrame.return_value = 0
    settings = Settings(
        audio_track_index=1, video_track_index=2, template_item=MagicMock(),
        whisper_model="base", max_words_per_line=5, max_lines=2,
        strip_punctuation=False,
    )
    return RunContext(
        resolve=None, project=None,
        timeline=timeline, media_pool=MagicMock(), settings=settings,
    )


_WORDS = [Word("hello", 0.0, 0.5), Word("world", 0.6, 1.0)]
_CAPTIONS = [Caption(lines=["hello world"], start_sec=0.0, end_sec=1.0)]
_KARAOKE_CAPTIONS = [Caption(
    lines=["hello world"],
    start_sec=0.0,
    end_sec=1.0,
    words=[
        WordInLine("hello", 0.0, 0.5, 0, 4),
        WordInLine("world", 0.6, 1.0, 6, 10),
    ],
)]


@patch("karasolve.pipeline.runner.writer.write_captions", return_value=1)
@patch("karasolve.pipeline.runner.segmentation.segment", return_value=_CAPTIONS)
@patch("karasolve.pipeline.runner.cache.save")
@patch("karasolve.pipeline.runner.cache.load", return_value=None)
@patch("karasolve.pipeline.runner.transcription.transcribe", return_value=_WORDS)
@patch("karasolve.pipeline.runner.audio.extract_audio", return_value=(Path("audio.wav"), None))
def test_full_pipeline_runs(mock_audio, mock_tx, mock_load, mock_save, mock_seg, mock_write):
    ctx = _make_ctx()
    result = run(ctx, lambda s, r: None)
    assert result.captions_total == 1
    assert result.captions_placed == 1
    assert result.skipped == 0


@patch("karasolve.pipeline.runner.writer.write_captions", return_value=1)
@patch("karasolve.pipeline.runner.segmentation.segment", return_value=_CAPTIONS)
@patch("karasolve.pipeline.runner.cache.save")
@patch("karasolve.pipeline.runner.cache.load", return_value=_WORDS)
@patch("karasolve.pipeline.runner.transcription.transcribe")
@patch("karasolve.pipeline.runner.audio.extract_audio", return_value=(Path("audio.wav"), None))
def test_cache_hit_skips_transcription(mock_audio, mock_tx, mock_load, mock_save, mock_seg, mock_write):
    ctx = _make_ctx()
    run(ctx, lambda s, r: None)
    mock_tx.assert_not_called()


@patch("karasolve.pipeline.runner.writer.write_captions", return_value=1)
@patch("karasolve.pipeline.runner.segmentation.segment", return_value=_CAPTIONS)
@patch("karasolve.pipeline.runner.cache.save")
@patch("karasolve.pipeline.runner.cache.load", return_value=None)
@patch("karasolve.pipeline.runner.transcription.transcribe", return_value=_WORDS)
@patch("karasolve.pipeline.runner.audio.extract_audio", return_value=(Path("audio.wav"), None))
def test_cache_miss_calls_save(mock_audio, mock_tx, mock_load, mock_save, mock_seg, mock_write):
    ctx = _make_ctx()
    run(ctx, lambda s, r: None)
    mock_save.assert_called_once()


def test_raises_track_conflict_when_items_exist():
    ctx = _make_ctx(video_items=[MagicMock(), MagicMock()])
    with pytest.raises(TrackConflictError) as exc_info:
        run(ctx, lambda s, r: None)
    assert exc_info.value.clip_count == 2


@patch("karasolve.pipeline.runner.writer.write_captions", return_value=1)
@patch("karasolve.pipeline.runner.segmentation.segment", return_value=_CAPTIONS)
@patch("karasolve.pipeline.runner.cache.save")
@patch("karasolve.pipeline.runner.cache.load", return_value=None)
@patch("karasolve.pipeline.runner.transcription.transcribe", return_value=_WORDS)
@patch("karasolve.pipeline.runner.audio.extract_audio", return_value=(Path("audio.wav"), None))
def test_force_bypasses_conflict_check(mock_audio, mock_tx, mock_load, mock_save, mock_seg, mock_write):
    ctx = _make_ctx(video_items=[MagicMock()])
    result = run(ctx, lambda s, r: None, force=True)
    assert result.captions_placed == 1


@patch("karasolve.pipeline.runner.writer.write_captions", return_value=1)
@patch("karasolve.pipeline.runner.segmentation.segment", return_value=_CAPTIONS)
@patch("karasolve.pipeline.runner.cache.save")
@patch("karasolve.pipeline.runner.cache.load", return_value=None)
@patch("karasolve.pipeline.runner.transcription.transcribe", return_value=_WORDS)
@patch("karasolve.pipeline.runner.audio.extract_audio", return_value=(Path("audio.wav"), None))
def test_no_conflict_when_get_item_list_returns_none(mock_audio, mock_tx, mock_load, mock_save, mock_seg, mock_write):
    # GetItemListInTrack returns None (Resolve API quirk on empty tracks)
    ctx = _make_ctx()
    ctx.timeline.GetItemListInTrack.return_value = None
    result = run(ctx, lambda s, r: None)
    assert result.captions_placed == 1


@patch("karasolve.pipeline.runner.writer.write_captions", return_value=1)
@patch("karasolve.pipeline.runner.segmentation.segment", return_value=_CAPTIONS)
@patch("karasolve.pipeline.runner.cache.save")
@patch("karasolve.pipeline.runner.cache.load", return_value=None)
@patch("karasolve.pipeline.runner.transcription.transcribe", return_value=_WORDS)
@patch("karasolve.pipeline.runner.audio.extract_audio", return_value=(Path("audio.wav"), Path("/tmp/ks_test")))
@patch("karasolve.pipeline.runner.shutil.rmtree")
def test_temp_dir_deleted_when_cache_disabled(mock_rmtree, mock_audio, mock_tx, mock_load, mock_save, mock_seg, mock_write):
    ctx = _make_ctx()
    run(ctx, lambda s, r: None)
    mock_rmtree.assert_called_once_with(Path("/tmp/ks_test"))


@patch("karasolve.pipeline.runner.writer.write_captions", return_value=0)
@patch("karasolve.pipeline.runner.segmentation.segment", return_value=_CAPTIONS)
@patch("karasolve.pipeline.runner.cache.save")
@patch("karasolve.pipeline.runner.cache.load", return_value=None)
@patch("karasolve.pipeline.runner.transcription.transcribe", return_value=_WORDS)
@patch("karasolve.pipeline.runner.audio.extract_audio", return_value=(Path("audio.wav"), None))
def test_result_tracks_skipped_count(mock_audio, mock_tx, mock_load, mock_save, mock_seg, mock_write):
    ctx = _make_ctx()
    result = run(ctx, lambda s, r: None)
    assert result.captions_total == 1
    assert result.captions_placed == 0
    assert result.skipped == 1


@patch("karasolve.pipeline.runner.writer.write_captions", return_value=2)
@patch("karasolve.pipeline.runner.segmentation.segment", return_value=_KARAOKE_CAPTIONS)
@patch("karasolve.pipeline.runner.cache.save")
@patch("karasolve.pipeline.runner.cache.load", return_value=None)
@patch("karasolve.pipeline.runner.transcription.transcribe", return_value=_WORDS)
@patch("karasolve.pipeline.runner.audio.extract_audio", return_value=(Path("audio.wav"), None))
def test_result_counts_karaoke_word_clips(mock_audio, mock_tx, mock_load, mock_save, mock_seg, mock_write):
    ctx = _make_ctx()
    result = run(ctx, lambda s, r: None)
    assert result.captions_total == 2
    assert result.captions_placed == 2
    assert result.skipped == 0


@patch("karasolve.pipeline.runner.writer.write_captions", return_value=1)
@patch("karasolve.pipeline.runner.segmentation.segment", return_value=_CAPTIONS)
@patch("karasolve.pipeline.runner.cache.save")
@patch("karasolve.pipeline.runner.cache.load", return_value=None)
@patch("karasolve.pipeline.runner.transcription.transcribe", return_value=_WORDS)
@patch("karasolve.pipeline.runner.audio.extract_audio", return_value=(Path("audio.wav"), None))
def test_progress_callback_called_for_each_stage(mock_audio, mock_tx, mock_load, mock_save, mock_seg, mock_write):
    ctx = _make_ctx()
    calls = []
    run(ctx, lambda s, r: calls.append(s))
    stage_names = [c for c in calls]
    assert any("audio" in s.lower() or "extracting" in s.lower() for s in stage_names)
    assert any("transcrib" in s.lower() for s in stage_names)
    assert any("caption" in s.lower() or "writing" in s.lower() for s in stage_names)


@patch("karasolve.pipeline.runner.writer.write_captions", return_value=1)
@patch("karasolve.pipeline.runner.segmentation.segment", return_value=_CAPTIONS)
@patch("karasolve.pipeline.runner.cache.save")
@patch("karasolve.pipeline.runner.cache.load", return_value=None)
@patch("karasolve.pipeline.runner.transcription.transcribe", return_value=_WORDS)
@patch("karasolve.pipeline.runner.audio.extract_audio", return_value=(Path("audio.wav"), None))
def test_diarization_called_when_speaker_count_gt_1(
    mock_audio, mock_tx, mock_load, mock_save, mock_seg, mock_write
):
    with patch("karasolve.pipeline.diarization.assign_speakers") as mock_diar:
        ctx = _make_ctx()
        ctx.settings.speaker_count = 2
        run(ctx, lambda s, r: None)
        mock_diar.assert_called_once_with(_WORDS, Path("audio.wav"), 2)


@patch("karasolve.pipeline.runner.writer.write_captions", return_value=1)
@patch("karasolve.pipeline.runner.segmentation.segment", return_value=_CAPTIONS)
@patch("karasolve.pipeline.runner.cache.save")
@patch("karasolve.pipeline.runner.cache.load", return_value=None)
@patch("karasolve.pipeline.runner.transcription.transcribe", return_value=_WORDS)
@patch("karasolve.pipeline.runner.audio.extract_audio", return_value=(Path("audio.wav"), None))
def test_diarization_skipped_when_speaker_count_is_1(
    mock_audio, mock_tx, mock_load, mock_save, mock_seg, mock_write
):
    with patch("karasolve.pipeline.diarization.assign_speakers") as mock_diar:
        ctx = _make_ctx()
        ctx.settings.speaker_count = 1
        run(ctx, lambda s, r: None)
        mock_diar.assert_not_called()


@patch("karasolve.pipeline.runner.writer.write_captions", return_value=1)
@patch("karasolve.pipeline.runner.segmentation.segment", return_value=_CAPTIONS)
@patch("karasolve.pipeline.runner.cache.save")
@patch("karasolve.pipeline.runner.cache.load", return_value=None)
@patch("karasolve.pipeline.runner.transcription.transcribe", return_value=_WORDS)
@patch("karasolve.pipeline.runner.audio.extract_audio", return_value=(Path("audio.wav"), None))
def test_diarization_error_propagates_from_runner(
    mock_audio, mock_tx, mock_load, mock_save, mock_seg, mock_write
):
    with patch("karasolve.pipeline.diarization.assign_speakers", side_effect=RuntimeError("not downloaded")):
        ctx = _make_ctx()
        ctx.settings.speaker_count = 2
        with pytest.raises(RuntimeError, match="not downloaded"):
            run(ctx, lambda s, r: None)
