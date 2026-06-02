"""Step 2 — Hardware acceleration selection."""
from __future__ import annotations
from typing import Callable
import customtkinter as ctk

_OPTIONS = [
    ("NVIDIA CUDA", True),
    ("AMD ROCm", False),
    ("Apple Silicon", False),
    ("CPU Only", False),
]


class HardwareStep(ctk.CTkFrame):
    def __init__(self, parent, state: dict, on_next: Callable, on_back: Callable) -> None:
        super().__init__(parent, fg_color="transparent")
        self._state = state
        self._on_next = on_next
        self._on_back = on_back
        self._var = ctk.StringVar(value="NVIDIA CUDA")

        ctk.CTkLabel(self, text="Hardware Acceleration", font=ctk.CTkFont(size=18, weight="bold")).pack(pady=(8, 4))
        ctk.CTkLabel(
            self,
            text="Select the compute backend for transcription.",
            font=ctk.CTkFont(size=12),
            text_color="#aaaaaa",
        ).pack(pady=(0, 16))

        radio_frame = ctk.CTkFrame(self, fg_color="transparent")
        radio_frame.pack(fill="x", padx=16)

        for label, enabled in _OPTIONS:
            row = ctk.CTkFrame(radio_frame, fg_color="transparent")
            row.pack(fill="x", pady=4)
            rb = ctk.CTkRadioButton(
                row, text=label, variable=self._var, value=label,
                state="normal" if enabled else "disabled",
            )
            rb.pack(side="left")
            if not enabled:
                ctk.CTkLabel(row, text="Coming soon", font=ctk.CTkFont(size=11),
                             text_color="#555555").pack(side="left", padx=8)

        ctk.CTkLabel(
            self,
            text="Only CUDA is supported in this release.\nOther backends are coming in a future update.",
            font=ctk.CTkFont(size=11),
            text_color="#666666",
            justify="left",
        ).pack(anchor="w", padx=16, pady=(16, 0))

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(side="bottom", fill="x", pady=(0, 8))
        ctk.CTkButton(btn_frame, text="← Back", command=self._go_back, fg_color="transparent",
                      border_width=1).pack(side="left")
        ctk.CTkButton(btn_frame, text="Next →", command=self._go_next).pack(side="right")

    def on_enter(self) -> None:
        self._state["hardware"] = "NVIDIA CUDA"

    def _go_next(self) -> None:
        self._state["hardware"] = self._var.get()
        self._on_next()

    def _go_back(self) -> None:
        self._on_back()
