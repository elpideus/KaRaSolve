"""Step 1 — Welcome screen."""
from __future__ import annotations
from typing import Callable
import customtkinter as ctk


class WelcomeStep(ctk.CTkFrame):
    def __init__(self, parent, state: dict, on_next: Callable) -> None:
        super().__init__(parent, fg_color="transparent")
        self._on_next = on_next

        ctk.CTkLabel(self, text="Welcome to KaRaSolve", font=ctk.CTkFont(size=22, weight="bold")).pack(pady=(8, 4))
        ctk.CTkLabel(
            self,
            text="This wizard will install KaRaSolve and all required\ncomponents onto your computer.",
            justify="center",
            font=ctk.CTkFont(size=13),
            text_color="#aaaaaa",
        ).pack(pady=(4, 24))

        ctk.CTkLabel(
            self,
            text="Requirements:\n• DaVinci Resolve Studio 20+\n• NVIDIA GPU with CUDA support",
            justify="left",
            font=ctk.CTkFont(size=12),
        ).pack(anchor="w", padx=16)

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(side="bottom", fill="x", pady=(0, 8))
        ctk.CTkButton(btn_frame, text="Next →", command=self._on_next).pack(side="right")

    def on_enter(self) -> None:
        pass
