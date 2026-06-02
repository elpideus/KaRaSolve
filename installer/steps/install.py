"""Step 4 — Installation progress."""
from __future__ import annotations
import shutil
import subprocess
import sys
import threading
import zipfile
from pathlib import Path
from typing import Callable

import customtkinter as ctk
import installer_logic as logic


def _asset(name: str) -> Path:
    base = getattr(sys, "_MEIPASS", Path(__file__).parent.parent / "assets")
    return Path(base) / name


_PYTHON_ASSET = _asset("python_embeddable.zip")
_GET_PIP_ASSET = _asset("get-pip.py")
_FFMPEG_ASSET = _asset("ffmpeg")
_PLUGIN_ASSET = _asset("plugin")

# Packages for the bundled Python 3.11 subprocess (ML only)
_PIP_PYPI = [
    "faster-whisper",
    "stable-ts",
    "pyannote.audio",
    "scipy",
    "numpy",
]

# Packages needed in Resolve's Python 3.14 context (web server + UI)
_PIP_PY314 = [
    "pywebview",
    "fastapi",
    "uvicorn[standard]",
    "python-multipart",
    "pydantic",
]
_PIP_TORCH = [
    "torch", "torchvision",
    "--index-url", "https://download.pytorch.org/whl/cu121",
]


class InstallStep(ctk.CTkFrame):
    def __init__(self, parent, state: dict, on_next: Callable) -> None:
        super().__init__(parent, fg_color="transparent")
        self._state = state
        self._on_next = on_next

        ctk.CTkLabel(self, text="Installing", font=ctk.CTkFont(size=18, weight="bold")).pack(pady=(8, 4))

        self._status = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=12), text_color="#aaaaaa")
        self._status.pack(pady=4)

        self._progress = ctk.CTkProgressBar(self, width=400)
        self._progress.set(0)
        self._progress.pack(pady=12)

        self._log_box = ctk.CTkTextbox(self, height=140, font=ctk.CTkFont(family="Courier", size=11),
                                        state="disabled")
        self._log_box.pack(fill="x", padx=0, pady=4)

    def on_enter(self) -> None:
        threading.Thread(target=self._run_install, daemon=True).start()

    def _log(self, msg: str) -> None:
        self.after(0, lambda: self._append_log(msg))

    def _append_log(self, msg: str) -> None:
        self._log_box.configure(state="normal")
        self._log_box.insert("end", msg + "\n")
        self._log_box.see("end")
        self._log_box.configure(state="disabled")
        log_path = logic.karasolve_install_dir() / "logs" / "install.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8") as f:
            f.write(msg + "\n")

    def _set_progress(self, fraction: float, status: str) -> None:
        self.after(0, lambda: (self._progress.set(fraction), self._status.configure(text=status)))

    def _run_install(self) -> None:
        try:
            install_dir = logic.karasolve_install_dir()

            self._set_progress(0.05, "Extracting Python runtime…")
            self._log("Extracting Python 3.11 embeddable…")
            python_dir = install_dir / "python"
            python_dir.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(_PYTHON_ASSET) as zf:
                zf.extractall(python_dir)
            # Enable site-packages so pip and installed packages are importable
            for pth_file in python_dir.glob("python*._pth"):
                content = pth_file.read_text(encoding="utf-8")
                patched = content.replace("#import site", "import site")
                pth_file.write_text(patched, encoding="utf-8")
            python_exe = python_dir / "python.exe"
            if _GET_PIP_ASSET.exists():
                subprocess.run([str(python_exe), str(_GET_PIP_ASSET)], check=True, capture_output=True)
            self._log("Python runtime ready.")

            self._set_progress(0.20, "Extracting ffmpeg…")
            self._log("Extracting ffmpeg…")
            ffmpeg_dir = install_dir / "ffmpeg"
            if ffmpeg_dir.exists():
                shutil.rmtree(ffmpeg_dir)
            shutil.copytree(str(_FFMPEG_ASSET), str(ffmpeg_dir))
            self._log("ffmpeg ready.")

            self._set_progress(0.30, "Installing faster-whisper…")
            self._log("Installing faster-whisper from PyPI…")
            with subprocess.Popen(
                [str(python_exe), "-m", "pip", "install", "--no-warn-script-location"] + _PIP_PYPI,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            ) as proc:
                for line in proc.stdout:
                    self._log(line.rstrip())
            if proc.returncode != 0:
                raise RuntimeError("pip install faster-whisper failed — see log for details.")

            self._set_progress(0.50, "Installing PyTorch (CUDA) — this may take several minutes…")
            self._log("Installing torch+CUDA from PyTorch index…")
            with subprocess.Popen(
                [str(python_exe), "-m", "pip", "install", "--no-warn-script-location"] + _PIP_TORCH,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            ) as proc:
                for line in proc.stdout:
                    self._log(line.rstrip())
            if proc.returncode != 0:
                raise RuntimeError("pip install torch failed — see log for details.")
            self._log("ML packages installed.")

            self._set_progress(0.72, "Installing web server packages for Python 3.14…")
            py314 = logic.find_python314()
            if py314 is None:
                raise RuntimeError(
                    "Could not find Python 3.14 on this system. "
                    "Please install Python 3.14 from python.org or the Microsoft Store."
                )
            self._log(f"Found Python 3.14: {py314}")
            py314_site = install_dir / "py314site"
            py314_site.mkdir(parents=True, exist_ok=True)
            with subprocess.Popen(
                [
                    str(py314), "-m", "pip", "install",
                    "--no-warn-script-location",
                    "--target", str(py314_site),
                ] + _PIP_PY314,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            ) as proc:
                for line in proc.stdout:
                    self._log(line.rstrip())
            if proc.returncode != 0:
                raise RuntimeError("pip install web server packages failed — see log for details.")
            self._log("Web server packages installed.")

            self._set_progress(0.85, "Copying plugin files to DaVinci Resolve…")
            self._log("Copying plugin to DaVinci Resolve scripts directory…")
            plugin_dest = logic.find_resolve_scripts_dir()
            if plugin_dest is None:
                raise RuntimeError(
                    "Could not locate DaVinci Resolve scripts directory. "
                    "Is DaVinci Resolve Studio installed?"
                )
            # Copy plugin package to LOCALAPPDATA/KaRaSolve/karasolve/
            ref_dest = install_dir / "karasolve"
            if ref_dest.exists():
                shutil.rmtree(ref_dest)
            shutil.copytree(str(_PLUGIN_ASSET), str(ref_dest))

            # Write a single KaRaSolve.py launcher into Scripts/Edit/.
            # Runs in Resolve's Python 3.14 context — adds py314site (web packages)
            # and the karasolve package dir to sys.path, then calls main(fusion).
            # Python 3.11 is only used by ML subprocess calls inside the pipeline.
            launcher_dest = plugin_dest / "KaRaSolve.py"
            launcher_dest.write_text(
                "import sys, os\n"
                "from pathlib import Path\n"
                "\n"
                "_install = Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'KaRaSolve'\n"
                "sys.path.insert(0, str(_install / 'py314site'))\n"
                "sys.path.insert(0, str(_install))\n"
                "\n"
                "from karasolve.main import main\n"
                "main(fusion)\n",
                encoding="utf-8",
            )
            # Remove any leftover KaRaSolve folder from a previous install
            old_folder = plugin_dest / "KaRaSolve"
            if old_folder.exists():
                shutil.rmtree(old_folder)
            self._log(f"Launcher written to {launcher_dest}")

            self._set_progress(1.0, "Installation complete.")
            self._log("Installation successful.")
            self._state["install_error"] = None
        except Exception as exc:
            self._log(f"ERROR: {exc}")
            self._state["install_error"] = str(exc)
            self.after(0, lambda e=str(exc): self._status.configure(text=f"Failed: {e}"))
        finally:
            self.after(500, self._on_next)
