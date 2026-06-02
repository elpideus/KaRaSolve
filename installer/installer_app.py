"""KaRaSolve Installer — main window with sidebar + step navigation."""
from __future__ import annotations
import customtkinter as ctk

from steps.welcome import WelcomeStep
from steps.hardware import HardwareStep
from steps.cuda_check import CudaCheckStep
from steps.install import InstallStep
from steps.done import DoneStep

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

_STEP_LABELS = ["Welcome", "Hardware", "System Check", "Installing", "Done"]
_SIDEBAR_WIDTH = 180
_CONTENT_WIDTH = 520
_HEIGHT = 420


class InstallerApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title("KaRaSolve Installer")
        self.geometry(f"{_SIDEBAR_WIDTH + _CONTENT_WIDTH}x{_HEIGHT}")
        self.resizable(False, False)

        self._state: dict = {}
        self._current = 0

        self._sidebar = ctk.CTkFrame(self, width=_SIDEBAR_WIDTH, corner_radius=0, fg_color="#1a1a2e")
        self._sidebar.pack(side="left", fill="y")
        self._sidebar.pack_propagate(False)

        self._content = ctk.CTkFrame(self, corner_radius=0)
        self._content.pack(side="left", fill="both", expand=True)

        self._build_sidebar()
        self._steps = [
            WelcomeStep(self._content, self._state, self._go_next),
            HardwareStep(self._content, self._state, self._go_next, self._go_back),
            CudaCheckStep(self._content, self._state, self._go_next, self._go_back),
            InstallStep(self._content, self._state, self._go_next),
            DoneStep(self._content, self._state, self.destroy),
        ]
        self._show_step(0)

    def _build_sidebar(self) -> None:
        ctk.CTkLabel(
            self._sidebar, text="KaRaSolve", font=ctk.CTkFont(size=16, weight="bold"),
        ).pack(pady=(24, 32))
        self._step_labels: list[ctk.CTkLabel] = []
        for i, label in enumerate(_STEP_LABELS):
            lbl = ctk.CTkLabel(self._sidebar, text=f"  {i + 1}. {label}", anchor="w",
                               font=ctk.CTkFont(size=12))
            lbl.pack(fill="x", padx=12, pady=4)
            self._step_labels.append(lbl)

    def _show_step(self, index: int) -> None:
        for step in self._steps:
            step.pack_forget()
        self._steps[index].pack(fill="both", expand=True, padx=24, pady=24)
        self._steps[index].on_enter()
        self._current = index
        self._update_sidebar()

    def _update_sidebar(self) -> None:
        for i, lbl in enumerate(self._step_labels):
            if i == self._current:
                lbl.configure(text_color="#4fc3f7", font=ctk.CTkFont(size=12, weight="bold"))
            elif i < self._current:
                lbl.configure(text_color="#888888", font=ctk.CTkFont(size=12))
            else:
                lbl.configure(text_color="#555555", font=ctk.CTkFont(size=12))

    def _go_next(self) -> None:
        if self._current < len(self._steps) - 1:
            self._show_step(self._current + 1)

    def _go_back(self) -> None:
        if self._current > 0:
            self._show_step(self._current - 1)


def main() -> None:
    app = InstallerApp()
    app.mainloop()


if __name__ == "__main__":
    main()
