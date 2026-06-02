from __future__ import annotations
from pathlib import Path
from unittest.mock import patch

from karasolve.pipeline.audio import _ffmpeg_env


def test_ffmpeg_env_prepends_bundled_dir(tmp_path):
    ffmpeg_dir = tmp_path / "KaRaSolve" / "ffmpeg"
    ffmpeg_dir.mkdir(parents=True)
    with patch.dict("os.environ", {"LOCALAPPDATA": str(tmp_path), "PATH": "/usr/bin"}):
        env = _ffmpeg_env()
    assert env["PATH"].startswith(str(ffmpeg_dir))


def test_ffmpeg_env_skips_missing_bundled_dir(tmp_path):
    with patch.dict("os.environ", {"LOCALAPPDATA": str(tmp_path), "PATH": "/usr/bin"}):
        env = _ffmpeg_env()
    assert env["PATH"] == "/usr/bin"
