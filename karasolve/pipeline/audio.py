"""Audio track extraction via DaVinci Resolve's render engine + optional ffmpeg.

Mutes all non-selected audio tracks, renders the timeline, and converts to WAV.
"""
from __future__ import annotations
import os
import subprocess
import tempfile
import time
from pathlib import Path

from karasolve import config as cfg
from karasolve.models import RunContext


def _ffmpeg_env() -> dict[str, str]:
    """Return os.environ copy with bundled ffmpeg prepended to PATH if present."""
    env = os.environ.copy()
    bundled = Path(os.environ.get("LOCALAPPDATA", "")) / "KaRaSolve" / "ffmpeg"
    if bundled.is_dir():
        env["PATH"] = str(bundled) + os.pathsep + env.get("PATH", "")
    return env


_FILENAME = "karasolve_audio"
_AUDIO_EXTENSIONS = {".wav", ".mov", ".mp4", ".m4a", ".aac", ".mp3", ".mxf"}
_AUDIO_CACHE_DIR: Path = (
    Path(os.environ.get("LOCALAPPDATA", Path.home())) / "KaRaSolve" / "cache" / "audio"
)


def extract_audio(ctx: RunContext) -> tuple[Path, Path | None]:
    """Render the selected audio track to WAV with all other tracks muted.

    Returns (wav_path, temp_dir).  temp_dir is None when using the persistent
    cache directory (cache enabled).  When not None, the caller must delete it.

    Original per-track mute states are restored in a finally block.
    """
    track_idx = ctx.settings.audio_track_index
    timeline = ctx.timeline
    project = ctx.project

    track_count = timeline.GetTrackCount("audio")
    original_states: dict[int, bool] = {}

    try:
        original_states = {
            i: timeline.GetIsTrackEnabled("audio", i)
            for i in range(1, track_count + 1)
        }
        for i in range(1, track_count + 1):
            timeline.SetTrackEnable("audio", i, i == track_idx)

        if cfg.get_cache_enabled():
            _AUDIO_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            target_dir = _AUDIO_CACHE_DIR
            temp_dir: Path | None = None
        else:
            target_dir = Path(tempfile.mkdtemp())
            temp_dir = target_dir

        project.SetCurrentRenderFormatAndCodec("wav", "LinearPCM")
        project.SetRenderSettings({
            "SelectAllFrames": True,
            "TargetDir": str(target_dir),
            "CustomName": _FILENAME,
            "ExportVideo": False,
            "ExportAudio": True,
        })

        job_id = project.AddRenderJob()
        project.StartRendering(job_id)
        while project.IsRenderingInProgress():
            time.sleep(0.5)

        status = project.GetRenderJobStatus(job_id)
        project.DeleteRenderJob(job_id)

        if status.get("JobStatus") != "Complete":
            raise RuntimeError(f"Audio render failed: {status}")

        audio_files = [
            f for f in os.listdir(target_dir)
            if f.startswith(_FILENAME) and os.path.splitext(f)[1].lower() in _AUDIO_EXTENSIONS
        ]
        if not audio_files:
            raise RuntimeError(
                f"Audio render produced no output in {target_dir} (got: {os.listdir(target_dir)})"
            )

        rendered = target_dir / audio_files[0]
        if rendered.suffix.lower() == ".wav":
            return rendered, temp_dir

        wav_path = target_dir / (_FILENAME + ".wav")
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(rendered), "-vn", "-acodec", "pcm_s16le", str(wav_path)],
            check=True,
            capture_output=True,
            env=_ffmpeg_env(),
        )
        rendered.unlink()
        return wav_path, temp_dir

    finally:
        for i, state in original_states.items():
            timeline.SetTrackEnable("audio", i, state)


def delete_audio_cache() -> None:
    """Delete all cached WAV files."""
    if not _AUDIO_CACHE_DIR.is_dir():
        return
    for p in _AUDIO_CACHE_DIR.glob("*.wav"):
        try:
            p.unlink()
        except Exception:
            pass
