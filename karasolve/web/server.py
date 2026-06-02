from __future__ import annotations
import logging
import socket
import threading
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from karasolve.web.state import State
from karasolve.web.routes import settings as settings_routes
from karasolve.web.routes import models as models_routes
from karasolve.web.routes import captions as captions_routes
from karasolve.web.routes import server as server_routes

_STATIC_DIR = Path(__file__).parent / "static"
_active_port: int | None = None


def find_free_port() -> int:
    """Bind to port 0 to get an OS-assigned free port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def create_app() -> FastAPI:
    state = State()
    app = FastAPI(title="KaRaSolve")

    app.include_router(settings_routes.router)
    app.include_router(models_routes.make_router(state))
    app.include_router(captions_routes.make_router(state))
    app.include_router(server_routes.make_router(lambda: _active_port))

    if _STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")

    @app.get("/")
    def serve_spa() -> FileResponse:
        return FileResponse(str(_STATIC_DIR / "index.html"))

    @app.post("/api/play_pause")
    def play_pause() -> dict:
        _resolve_play_pause()
        return {}

    return app


def _resolve_play_pause() -> None:
    """Send a Space keypress to DaVinci Resolve to toggle playback.

    Uses AttachThreadInput to find Resolve's focused child widget, then
    posts the key directly there — no focus steal required.
    """
    import ctypes

    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    hwnd = user32.FindWindowW(None, "DaVinci Resolve")
    if not hwnd:
        return

    # Attach to Resolve's message thread so GetFocus() returns its focused widget
    pid = ctypes.c_ulong(0)
    tid_resolve = user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    tid_self = kernel32.GetCurrentThreadId()

    attached = False
    if tid_resolve and tid_resolve != tid_self:
        attached = bool(user32.AttachThreadInput(tid_self, tid_resolve, True))

    try:
        target = user32.GetFocus() or hwnd
    finally:
        if attached:
            user32.AttachThreadInput(tid_self, tid_resolve, False)

    VK_SPACE  = 0x20
    WM_KEYDOWN = 0x0100
    WM_KEYUP   = 0x0101
    user32.PostMessageW(target, WM_KEYDOWN, VK_SPACE, 0x00390001)
    user32.PostMessageW(target, WM_KEYUP,   VK_SPACE, 0xC0390001)


def _patch_resolve_stdio() -> None:
    """Resolve replaces sys.stdout/stderr with fu_stdout/fu_stderr objects that
    lack isatty().  Uvicorn's logging setup calls isatty() during Config.__init__
    and crashes.  Patch both streams before creating the Config object.
    """
    import sys
    for attr in ("stdout", "stderr"):
        stream = getattr(sys, attr, None)
        if stream is not None and not callable(getattr(stream, "isatty", None)):
            stream.isatty = lambda: False  # type: ignore[attr-defined]


_LOG_FILE = Path.home() / "karasolve.log"


def _setup_logging() -> None:
    log_dir = _LOG_FILE.parent
    log_dir.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    root = logging.getLogger()
    if not root.handlers:
        root.setLevel(logging.DEBUG)
        fh = logging.FileHandler(_LOG_FILE, encoding="utf-8")
        fh.setFormatter(fmt)
        root.addHandler(fh)
        sh = logging.StreamHandler()  # goes to Resolve's console via _SafeStream
        sh.setFormatter(fmt)
        root.addHandler(sh)


def start(port: int | None = None, timeout: float = 10.0) -> tuple[int, uvicorn.Server]:
    """Start uvicorn in a daemon thread. Returns (port, server)."""
    _patch_resolve_stdio()
    _setup_logging()
    if port is None:
        port = find_free_port()
    global _active_port
    _active_port = port
    app = create_app()
    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
        # Disable colour formatting — avoids a second isatty() call inside
        # uvicorn's DefaultFormatter and keeps Resolve's console clean.
        use_colors=False,
    )
    server = uvicorn.Server(config)
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    # Wait until uvicorn signals it has bound the port (up to timeout seconds)
    deadline = timeout
    while not server.started and deadline > 0:
        threading.Event().wait(0.1)
        deadline -= 0.1
    if not server.started:
        _active_port = None
    return port, server
