from __future__ import annotations
from pathlib import Path
from typing import Any, Callable
from fastapi import APIRouter

_DEFAULT_LOG = Path.home() / "karasolve.log"
_LOG_TAIL = 100


def make_router(
    port_getter: Callable[[], int | None],
    log_path: Path = _DEFAULT_LOG,
) -> APIRouter:
    router = APIRouter()

    @router.get("/api/server/status")
    def status() -> dict[str, Any]:
        port = port_getter()
        return {"running": port is not None, "port": port}

    @router.get("/api/server/logs")
    def logs() -> dict[str, list[str]]:
        if not log_path.exists():
            return {"lines": []}
        lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        return {"lines": lines[-_LOG_TAIL:]}

    return router
