"""Main entry point for KaRaSolve in DaVinci Resolve.

Called by Resolve when the user clicks Workspace > Scripts > KaRaSolve > KaRaSolve.
Starts a local FastAPI server and opens the UI in a native frameless window.
"""
from __future__ import annotations
import sys
import io


class _SafeStream:
    """Wraps a stream so write/flush never raise even if the underlying object
    is Resolve's broken fu_stdout/fu_stderr whose write builtin corrupts the
    CPython exception state when called from C extensions (torch/numpy/pyannote).
    """
    def __init__(self, inner: object) -> None:
        self._inner = inner

    def write(self, s: str) -> int:
        try:
            return self._inner.write(s)  # type: ignore[union-attr]
        except Exception:
            return len(s) if isinstance(s, str) else 0

    def flush(self) -> None:
        try:
            self._inner.flush()  # type: ignore[union-attr]
        except Exception:
            pass

    def isatty(self) -> bool:
        return False

    def fileno(self) -> int:
        raise io.UnsupportedOperation("fileno")


# Replace both streams before any heavy imports so C extensions never touch
# Resolve's broken fu_stdout/fu_stderr.
for _attr in ("stdout", "stderr"):
    _s = getattr(sys, _attr, None)
    if _s is not None:
        setattr(sys, _attr, _SafeStream(_s))


_LOADING_HTML = """<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    background: #1a1a1a;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    height: 100vh; display: flex; flex-direction: column;
    align-items: center; justify-content: center; gap: 14px;
    user-select: none;
  }
  .dot { width: 8px; height: 8px; border-radius: 50%; background: #e64b3d; opacity: 0.6; }
  .title { font-size: 12px; color: #555; letter-spacing: 0.08em; font-weight: 500; }
  .spinner {
    width: 20px; height: 20px;
    border: 2px solid #2a2a2a; border-top-color: #555;
    border-radius: 50%;
    animation: spin 0.8s linear infinite;
  }
  @keyframes spin { to { transform: rotate(360deg); } }
</style>
</head>
<body>
  <div class="dot"></div>
  <span class="title">KaRaSolve</span>
  <div class="spinner"></div>
</body>
</html>"""


class Api:
    """JS-to-Python bridge exposed to the webview context."""

    def __init__(self) -> None:
        self._server: object | None = None

    def close(self) -> None:
        import webview
        webview.windows[0].destroy()

    def open_cache_folder(self) -> None:
        import subprocess
        from karasolve.ui.model_cache import _HF_HUB_BASE
        subprocess.Popen(["explorer", str(_HF_HUB_BASE)])

    def open_karasolve_cache_folder(self) -> None:
        import os
        import subprocess
        from pathlib import Path
        cache_dir = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "KaRaSolve" / "cache"
        cache_dir.mkdir(parents=True, exist_ok=True)
        subprocess.Popen(["explorer", str(cache_dir)])

    def save_srt(self, content: str) -> str:
        import webview
        paths = webview.windows[0].create_file_dialog(
            webview.SAVE_DIALOG,
            save_filename="karasolve-export.srt",
            file_types=("SRT Files (*.srt)", "All Files (*.*)"),
        )
        if not paths:
            return ""
        path = paths[0] if isinstance(paths, (list, tuple)) else paths
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return str(path)


def main(fusion_ref: object) -> None:
    """Entry point — called by Resolve with the `fusion` global object."""
    import webview
    from karasolve.web.server import start

    api = Api()

    # frameless=False gives a standard OS window: native title-bar drag and
    # native resize from all edges/corners with no Win32 hacking required.
    window = webview.create_window(
        "KaRaSolve",
        html=_LOADING_HTML,
        js_api=api,
        frameless=False,
        resizable=True,
        min_size=(480, 400),
    )

    def _bootstrap(win: object) -> None:
        port, server = start()
        api._server = server
        window.load_url(f"http://127.0.0.1:{port}/")

    webview.start(_bootstrap, args=[window], private_mode=False, debug=False)

    # webview.start() returns when the window is closed (native X or any other
    # close trigger).  Shut the FastAPI server down cleanly.
    if api._server is not None:
        try:
            api._server.should_exit = True  # type: ignore[union-attr]
        except Exception:
            pass
