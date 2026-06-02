"""Step 3 — CUDA detection and display."""
from __future__ import annotations
import threading
from typing import Callable
import customtkinter as ctk

import installer_logic as logic


class CudaCheckStep(ctk.CTkFrame):
    def __init__(self, parent, state: dict, on_next: Callable, on_back: Callable) -> None:
        super().__init__(parent, fg_color="transparent")
        self._state = state
        self._on_next = on_next
        self._on_back = on_back

        ctk.CTkLabel(self, text="System Check", font=ctk.CTkFont(size=18, weight="bold")).pack(pady=(8, 4))

        self._status_label = ctk.CTkLabel(self, text="Checking NVIDIA GPU…", font=ctk.CTkFont(size=13))
        self._status_label.pack(pady=8)

        self._detail_label = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=12), text_color="#aaaaaa",
                                          justify="left")
        self._detail_label.pack(pady=4)

        self._warn_label = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=11), text_color="#ffcc00",
                                        wraplength=400, justify="left")
        self._warn_label.pack(pady=4)

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(side="bottom", fill="x", pady=(0, 8))
        ctk.CTkButton(btn_frame, text="← Back", command=self._on_back, fg_color="transparent",
                      border_width=1).pack(side="left")
        self._next_btn = ctk.CTkButton(btn_frame, text="Next →", command=self._go_next, state="disabled")
        self._next_btn.pack(side="right")
        self._continue_btn = ctk.CTkButton(btn_frame, text="Continue Anyway →",
                                           command=self._go_next, fg_color="#cc7700")

    def on_enter(self) -> None:
        self._status_label.configure(text="Checking NVIDIA GPU…", text_color="white")
        self._detail_label.configure(text="")
        self._warn_label.configure(text="")
        self._next_btn.configure(state="disabled")
        self._continue_btn.pack_forget()
        threading.Thread(target=self._run_check, daemon=True).start()

    def _run_check(self) -> None:
        info = logic.detect_cuda()
        self.after(0, lambda: self._apply_result(info))

    def _apply_result(self, info: dict) -> None:
        self._state["cuda_info"] = info
        if not info["ok"]:
            self._status_label.configure(text="❌  No NVIDIA GPU detected", text_color="#ff5555")
            self._warn_label.configure(
                text="KaRaSolve requires an NVIDIA GPU with CUDA support.\n"
                     "CPU-only mode is not yet available.",
            )
            return

        gpu = info.get("gpu") or "Unknown GPU"
        driver = info.get("driver_version") or "?"
        cuda = info.get("cuda_version") or "?"
        self._detail_label.configure(text=f"GPU: {gpu}\nDriver: {driver}    CUDA: {cuda}")

        if info.get("version_ok"):
            self._status_label.configure(text="✅  NVIDIA GPU detected", text_color="#55ff88")
            self._next_btn.configure(state="normal")
        else:
            self._status_label.configure(text="⚠️  GPU detected — CUDA version may be incompatible",
                                         text_color="#ffcc00")
            self._warn_label.configure(
                text=f"CUDA {cuda} detected. KaRaSolve recommends CUDA 11.8 or later.\n"
                     "You may continue, but transcription might fail.",
            )
            self._continue_btn.pack(side="right", padx=(8, 0))

    def _go_next(self) -> None:
        self._on_next()
