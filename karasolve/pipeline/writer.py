"""Places Caption objects on the DaVinci Resolve timeline.

Two modes:
  - Plain (words=None): one timeline clip per caption
  - Karaoke (words=list): one clip per word with colored text via StyledTextCLS
"""
from __future__ import annotations
from karasolve.models import Caption, RunContext
from karasolve.pipeline.coloring import apply_colored_text


def write_captions(captions: list[Caption], ctx: RunContext) -> int:
    """Place all captions on the timeline. Returns the number of successfully placed clips."""
    timeline = ctx.timeline
    media_pool = ctx.media_pool
    template_item = ctx.settings.template_item
    video_track_index = ctx.settings.video_track_index
    settings = ctx.settings

    fps = float(timeline.GetSetting("timelineFrameRate"))
    timeline_start = timeline.GetStartFrame()
    placed = 0

    all_speakers = sorted({c.speaker for c in captions if c.speaker is not None})
    max_idx = max(0, settings.speaker_count - 1)

    prev_page = ctx.resolve.GetCurrentPage()
    if prev_page != "edit":
        ctx.resolve.OpenPage("edit")

    try:
        for caption in captions:
            speaker_idx = _speaker_index(caption.speaker, all_speakers, max_idx)
            base_color = (
                settings.speaker_base_colors[speaker_idx]
                if settings.speaker_count > 1
                else None
            )
            hl_color = settings.speaker_highlight_colors[speaker_idx]

            if caption.words is not None:
                placed += _place_karaoke(
                    caption, ctx, fps, timeline_start, hl_color, base_color
                )
            else:
                placed += _place_plain(
                    caption,
                    media_pool,
                    template_item,
                    video_track_index,
                    fps,
                    timeline_start,
                    base_color,
                )
    finally:
        if prev_page != "edit":
            ctx.resolve.OpenPage(prev_page)

    return placed


def _speaker_index(speaker: str | None, all_speakers: list[str], max_index: int = 0) -> int:
    """Return the 0-based index for *speaker* into the colors lists.

    Strategy:
    1. If the label ends with a numeric suffix (e.g. ``SPEAKER_01``) use that
       number directly — it maps straight to ``speaker_*_colors[n]``.
    2. Otherwise fall back to the position in *all_speakers* (sorted unique
       speakers seen in the current batch of captions).
    3. If the speaker is ``None`` or unknown, return 0.
    4. Always clamp to [0, max_index] to stay within color array bounds.
    """
    if speaker is None:
        return 0
    # Try to parse a trailing integer from the label (e.g. "SPEAKER_01" → 1)
    parts = speaker.rsplit("_", 1)
    if len(parts) == 2 and parts[1].isdigit():
        return min(int(parts[1]), max_index)
    if speaker in all_speakers:
        return min(all_speakers.index(speaker), max_index)
    return 0


def _place_plain(
    caption: Caption,
    media_pool: object,
    template_item: object,
    video_track_index: int,
    fps: float,
    timeline_start: int,
    base_color: tuple[float, float, float] | None,
) -> int:
    """Place one clip per caption. Returns 1 on success, 0 on failure."""
    start_frame, duration_frames = _clip_frame_range(
        caption.start_sec, caption.end_sec, fps, timeline_start,
    )
    if duration_frames < 1:
        return 0

    result = media_pool.AppendToTimeline([{
        "mediaPoolItem": template_item,
        "startFrame": 0,
        "endFrame": duration_frames,
        "trackIndex": video_track_index,
        "recordFrame": start_frame,
    }])
    if not result or result[0] is None:
        print(f"[KaRaSolve] Warning: failed to place caption at frame {start_frame}")
        return 0

    text = "\n".join(caption.lines)
    if base_color is not None:
        comp = _get_comp(result[0])
        if comp is not None:
            tool = comp.FindToolByID("TextPlus")
            if tool is not None:
                r, g, b = base_color
                apply_colored_text(
                    comp, tool, text,
                    [(0, len(text) - 1, r, g, b)],
                )
            else:
                _set_text(result[0], text)
        else:
            _set_text(result[0], text)
    else:
        _set_text(result[0], text)
    return 1


def _place_karaoke(
    caption: Caption,
    ctx: RunContext,
    fps: float,
    timeline_start: int,
    hl_color: tuple[float, float, float],
    base_color: tuple[float, float, float] | None,
) -> int:
    """Place one highlighted clip per word, with plain gap clips between words."""
    media_pool = ctx.media_pool
    template_item = ctx.settings.template_item
    video_track_index = ctx.settings.video_track_index
    r, g, b = hl_color
    full_text = "\n".join(caption.lines)
    placed = 0

    pre_pad = ctx.settings.highlight_pre_pad_ms / 1000.0
    post_pad = ctx.settings.highlight_post_pad_ms / 1000.0
    words = caption.words

    # Compute padded start/end for each word, clamped so highlights never overlap.
    padded: list[tuple[float, float]] = []
    for i, word in enumerate(words):
        ps = word.start_sec - pre_pad
        pe = word.end_sec + post_pad
        # Pre-pad must not reach into the previous word's padded region.
        if i > 0:
            ps = max(ps, padded[i - 1][1])
        # Post-pad must not reach into the next word's padded start.
        if i + 1 < len(words):
            next_ps = words[i + 1].start_sec - pre_pad
            pe = min(pe, next_ps)
        # Ensure start <= end (degenerate case: two words overlap in source data).
        pe = max(ps, pe)
        padded.append((ps, pe))

    for i, word in enumerate(words):
        pad_start, pad_end = padded[i]
        start_frame, duration_frames = _clip_frame_range(pad_start, pad_end, fps, timeline_start)
        if duration_frames >= 1:
            result = media_pool.AppendToTimeline([{
                "mediaPoolItem": template_item,
                "startFrame": 0,
                "endFrame": duration_frames,
                "trackIndex": video_track_index,
                "recordFrame": start_frame,
            }])
            if not result or result[0] is None:
                print(f"[KaRaSolve] Warning: failed to place word clip at frame {start_frame}")
            else:
                comp = _get_comp(result[0])
                if comp is None:
                    print("[KaRaSolve] Warning: could not access Fusion comp — skipping word")
                else:
                    tool = comp.FindToolByID("TextPlus")
                    if tool is None:
                        print("[KaRaSolve] Warning: template has no TextPlus tool — skipping word")
                    else:
                        tool.StyledText = full_text
                        apply_colored_text(
                            comp, tool, full_text,
                            [(word.char_start, word.char_end, r, g, b)],
                        )
                        placed += 1

        # Fill gap between this word's padded end and the next word's padded start.
        if i + 1 < len(words):
            gap_end = padded[i + 1][0]
            if gap_end > pad_end:
                gap_start_frame, gap_duration = _clip_frame_range(
                    pad_end, gap_end, fps, timeline_start
                )
                if gap_duration >= 1:
                    gap_result = media_pool.AppendToTimeline([{
                        "mediaPoolItem": template_item,
                        "startFrame": 0,
                        "endFrame": gap_duration,
                        "trackIndex": video_track_index,
                        "recordFrame": gap_start_frame,
                    }])
                    if gap_result and gap_result[0] is not None:
                        _set_text(gap_result[0], full_text)

    return placed


def _clip_frame_range(
    start_sec: float,
    end_sec: float,
    fps: float,
    timeline_start: int,
) -> tuple[int, int]:
    start_frame = timeline_start + int(start_sec * fps)
    end_frame = timeline_start + int(end_sec * fps) - 1
    duration_frames = end_frame - start_frame + 1
    return start_frame, duration_frames


def _get_comp(timeline_item: object) -> object | None:
    for idx in (1, 0):
        comp = timeline_item.GetFusionCompByIndex(idx)
        if comp is not None:
            return comp
    return None


def _set_text(timeline_item: object, text: str) -> None:
    comp = timeline_item.GetFusionCompByIndex(1)
    tool = comp.FindToolByID("TextPlus")
    if tool is None:
        print("[KaRaSolve] Warning: template has no TextPlus tool — text not applied")
        return
    tool.StyledText = text
