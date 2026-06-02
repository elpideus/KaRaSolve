"""Step 5 — Installation result."""
from __future__ import annotations
import os
from pathlib import Path
from typing import Callable
import customtkinter as ctk

import installer_logic as logic


class DoneStep(ctk.CTkFrame):
    def __init__(self, parent, state: dict, on_finish: Callable) -> None:
        super().__init__(parent, fg_color="transparent")
        self._state = state
        self._on_finish = on_finish

        self._icon = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=48))
        self._icon.pack(pady=(16, 8))

        self._title = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=18, weight="bold"))
        self._title.pack()

        self._body = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=12), text_color="#aaaaaa",
                                   justify="center")
        self._body.pack(pady=8)

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(side="bottom", fill="x", pady=(0, 8))
        ctk.CTkButton(btn_frame, text="Open Log", command=self._open_log,
                      fg_color="transparent", border_width=1).pack(side="left")
        self._finish_btn = ctk.CTkButton(btn_frame, text="Finish", command=self._on_finish)
        self._finish_btn.pack(side="right")

    def on_enter(self) -> None:
        error = self._state.get("install_error")
        if error:
            self._icon.configure(text="❌", text_color="#ff5555")
            self._title.configure(text="Installation Failed")
            self._body.configure(text=f"{error}\n\nOpen the log for details.")
        else:
            self._icon.configure(text="✅", text_color="#55ff88")
            self._title.configure(text="KaRaSolve Installed")
            self._body.configure(
                text="Restart DaVinci Resolve to use KaRaSolve.\n\n"
                     "Find it under Workspace → Scripts → KaRaSolve."
            )

    def _open_log(self) -> None:
        log = logic.karasolve_install_dir() / "logs" / "install.log"
        if log.exists():
            os.startfile(str(log))
