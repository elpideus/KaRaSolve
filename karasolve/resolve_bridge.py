"""DaVinci Resolve scripting API connection.

Provides connect() to obtain the current project, timeline, and media pool.
"""
from __future__ import annotations
import sys
from dataclasses import dataclass
from typing import Any

_DVR_MODULE_PATH = r"C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting\Modules"


@dataclass
class ResolveContext:
    """Wraps the four key Resolve scripting objects needed by the pipeline."""
    resolve: Any
    project: Any
    timeline: Any
    media_pool: Any


def connect() -> ResolveContext:
    """Connect to the current Resolve session and return a ResolveContext.

    Raises RuntimeError if Resolve is unreachable, no project is open,
    no timeline is open, or the media pool cannot be accessed.
    """
    if _DVR_MODULE_PATH not in sys.path:
        sys.path.append(_DVR_MODULE_PATH)

    resolve = _try_connect()
    if resolve is None:
        raise RuntimeError(
            "Cannot connect to DaVinci Resolve. "
            "Run this script from Workspace > Scripts inside Resolve."
        )

    project = resolve.GetProjectManager().GetCurrentProject()
    if project is None:
        raise RuntimeError("No project is currently open.")

    timeline = project.GetCurrentTimeline()
    if timeline is None:
        raise RuntimeError("No timeline is currently open.")

    media_pool = project.GetMediaPool()
    if media_pool is None:
        raise RuntimeError("Could not retrieve Media Pool for the current project.")

    return ResolveContext(
        resolve=resolve,
        project=project,
        timeline=timeline,
        media_pool=media_pool,
    )


def _try_connect() -> Any | None:
    """Try both DaVinciResolveScript and bmd modules to connect to Resolve."""
    for module_name, app_name in [("DaVinciResolveScript", "Resolve"), ("bmd", "Resolve")]:
        try:
            mod = __import__(module_name)
            return mod.scriptapp(app_name)
        except (ImportError, AttributeError):
            continue
    return None
