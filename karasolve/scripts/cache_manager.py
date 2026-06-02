"""Cache Manager dialog — enable/disable cache and delete cached data.

Launched from Workspace > Scripts > KaRaSolve > Cache Manager in Resolve.
"""
from __future__ import annotations
import os
from pathlib import Path

from karasolve import config as cfg
from karasolve.pipeline.audio import delete_audio_cache as _delete_audio
from karasolve.pipeline.cache import delete_all as _delete_transcription
from karasolve.ui.dialogs import confirm as _confirm_dialog


def show(fusion_ref: object) -> None:
    ui = fusion_ref.UIManager
    disp = bmd.UIDispatcher(ui)

    def _size_mb() -> float:
        base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "KaRaSolve" / "cache"
        if not base.is_dir():
            return 0.0
        return sum(p.stat().st_size for p in base.rglob("*") if p.is_file()) / 1_048_576

    def _status() -> str:
        state = "Enabled" if cfg.get_cache_enabled() else "Disabled"
        return f"Cache: {state}   |   Disk usage: {_size_mb():.1f} MB"

    def _toggle_label() -> str:
        return "Disable Cache" if cfg.get_cache_enabled() else "Enable Cache"

    win = disp.AddWindow(
        {
            "ID": "ksCacheMgr",
            "WindowTitle": "KaRaSolve — Cache Manager",
            "Geometry": [350, 260, 460, 180],
        },
        [
            ui.VGroup({"Spacing": 10}, [
                ui.Label({"ID": "statusLbl", "Text": _status()}),
                ui.HGroup({"Weight": 0}, [
                    ui.Button({"ID": "toggleBtn", "Text": _toggle_label()}),
                    ui.Button({"ID": "deleteBtn", "Text": "Delete All Cached Data"}),
                ]),
                ui.HGap(),
                ui.HGroup({"Weight": 0}, [
                    ui.HGap(),
                    ui.Button({"ID": "closeBtn", "Text": "Close", "MinimumSize": [80, 0]}),
                    ui.HGap(),
                ]),
            ]),
        ],
    )

    def _on_toggle(ev: object) -> None:
        cfg.set_cache_enabled(not cfg.get_cache_enabled())
        win.Find("statusLbl").Text = _status()
        win.Find("toggleBtn").Text = _toggle_label()

    def _on_delete(ev: object) -> None:
        if not _confirm_dialog(fusion_ref, "Delete all cached audio and transcription data?\nThis cannot be undone.", yes_label="Delete"):
            return
        _delete_transcription()
        _delete_audio()
        win.Find("statusLbl").Text = _status()

    def _on_close(ev: object) -> None:
        disp.ExitLoop()

    win.On.toggleBtn.Clicked = _on_toggle
    win.On.deleteBtn.Clicked = _on_delete
    win.On.closeBtn.Clicked = _on_close
    win.On.ksCacheMgr.Close = _on_close

    win.Show()
    disp.RunLoop()
    win.Hide()
