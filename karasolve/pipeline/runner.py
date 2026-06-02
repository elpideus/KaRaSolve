"""Pipeline orchestrator.

Runs the full pipeline: audio extraction → transcription (with cache) →
segmentation → timeline writing. Handles conflict detection and temp dir cleanup.
"""
from __future__ import annotations
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from karasolve.models import Caption, RunContext
from karasolve.pipeline import audio, transcription, cache, segmentation, writer


@dataclass
class RunResult:
    """Result of a pipeline run: how many captions were expected vs placed."""
    captions_total: int
    captions_placed: int

    @property
    def skipped(self) -> int:
        return self.captions_total - self.captions_placed


class TrackConflictError(Exception):
    """Raised when the destination video track already has clips."""

    def __init__(self, clip_count: int) -> None:
        self.clip_count = clip_count
        super().__init__(f"Destination track has {clip_count} existing clip(s).")


Progress = Callable[[str, str | None], None]


def run(ctx: RunContext, on_progress: Progress, force: bool = False) -> RunResult:
    """Run the full captioning pipeline.

    Stages:
      1. Check destination track for conflicts (skipped if force=True)
      2. Extract audio track to WAV
      3. Try cache; on miss, transcribe with faster-whisper, then cache result
      4. Segment words into Caption blocks
      5. Write captions to the timeline

    The temp directory from audio.extract_audio() is cleaned up in a finally block.
    """
    on_progress("Checking destination track…", None)
    if not force:
        conflicts = _count_existing_clips(ctx)
        if conflicts:
            raise TrackConflictError(conflicts)

    on_progress("Extracting audio…", None)
    wav_path, temp_dir = audio.extract_audio(ctx)

    try:
        on_progress("Transcribing…", None)
        words = cache.load(wav_path, ctx.settings.whisper_model, ctx.settings.strip_punctuation)
        if words is None:
            words = transcription.transcribe(wav_path, ctx.settings)
            cache.save(wav_path, ctx.settings.whisper_model, ctx.settings.strip_punctuation, words)
        on_progress("Transcribing…", f"{len(words)} words transcribed")

        if ctx.settings.speaker_count > 1:
            on_progress("Diarizing speakers…", None)
            from karasolve.pipeline import diarization as _diarization
            _diarization.assign_speakers(words, wav_path, ctx.settings.speaker_count)
            on_progress("Diarizing speakers…", f"{ctx.settings.speaker_count} speakers assigned")

        on_progress("Generating captions…", None)
        captions: list[Caption] = segmentation.segment(words, ctx.settings)
        on_progress("Generating captions…", f"{len(captions)} captions generated")

        on_progress("Writing captions…", None)
        placed = writer.write_captions(captions, ctx)
        expected = _expected_clip_count(captions)
        on_progress("Writing captions…", f"{placed}/{expected} captions placed")

        return RunResult(captions_total=expected, captions_placed=placed)

    finally:
        if temp_dir is not None:
            try:
                shutil.rmtree(temp_dir)
            except Exception as e:
                print(f"[KaRaSolve] Failed to clean temp dir {temp_dir}: {e}")


def _count_existing_clips(ctx: RunContext) -> int:
    items = ctx.timeline.GetItemListInTrack("video", ctx.settings.video_track_index)
    return len(items) if items else 0


def _expected_clip_count(captions: list[Caption]) -> int:
    """In karaoke mode, each word is its own clip; in plain mode, each caption is one clip."""
    return sum(len(caption.words) if caption.words is not None else 1 for caption in captions)
