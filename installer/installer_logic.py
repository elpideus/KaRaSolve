"""Pure installer operations — no GUI dependencies."""
from __future__ import annotations
import os
import re
import subprocess
from pathlib import Path


def karasolve_install_dir() -> Path:
    local_app = Path(os.environ.get("LOCALAPPDATA", Path.home()))
    return local_app / "KaRaSolve"


def find_resolve_scripts_dir() -> Path | None:
    """Return the DaVinci Resolve Edit scripts directory, or None if not found."""
    registry_path = _resolve_scripts_from_registry()
    if registry_path and registry_path.is_dir():
        return registry_path
    default = _resolve_scripts_default()
    if default.is_dir():
        return default
    return None


def _resolve_scripts_from_registry() -> Path | None:
    try:
        import winreg
        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                key = winreg.OpenKey(hive, r"Software\Blackmagic Design\DaVinci Resolve")
                value, _ = winreg.QueryValueEx(key, "InstallDir")
                winreg.CloseKey(key)
                return Path(value) / "Fusion" / "Scripts" / "Edit"
            except OSError:
                continue
    except Exception:
        pass
    return None


def _resolve_scripts_default() -> Path:
    appdata = Path(os.environ.get("APPDATA", Path.home()))
    return (
        appdata
        / "Blackmagic Design"
        / "DaVinci Resolve"
        / "Support"
        / "Fusion"
        / "Scripts"
        / "Edit"
    )


def find_python314() -> Path | None:
    """Return a path to a real CPython 3.14 interpreter, or None."""
    import subprocess as _sp

    # 1. py launcher
    try:
        r = _sp.run(["py", "-3.14", "-c", "import sys; print(sys.executable)"],
                    capture_output=True, text=True, timeout=10)
        if r.returncode == 0 and r.stdout.strip():
            p = Path(r.stdout.strip())
            if p.exists():
                return p
    except Exception:
        pass

    # 2. Windows Store / pythoncore
    local_app = Path(os.environ.get("LOCALAPPDATA", Path.home()))
    for candidate in [
        local_app / "Python" / "pythoncore-3.14-64" / "python.exe",
        local_app / "Programs" / "Python" / "Python314" / "python.exe",
        Path(r"C:\Python314\python.exe"),
    ]:
        if candidate.exists():
            return candidate

    return None


def detect_cuda() -> dict:
    """Run nvidia-smi and parse GPU/driver/CUDA info.

    Returns dict with keys: ok (bool), gpu (str|None), driver_version (str|None),
    cuda_version (str|None), version_ok (bool).
    """
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=10,
        )
        smi_plain = subprocess.run(
            ["nvidia-smi"], capture_output=True, text=True, timeout=10,
        )
        if result.returncode != 0:
            return _no_cuda()
        gpu_line = result.stdout.strip().splitlines()[0] if result.stdout.strip() else ""
        parts = [p.strip() for p in gpu_line.split(",")]
        gpu = parts[0] if parts else None
        driver = parts[1] if len(parts) > 1 else None
        cuda_match = re.search(r"CUDA Version:\s*([\d.]+)", smi_plain.stdout)
        cuda_ver = cuda_match.group(1) if cuda_match else None
        version_ok = _cuda_version_ok(cuda_ver)
        return {
            "ok": True,
            "gpu": gpu,
            "driver_version": driver,
            "cuda_version": cuda_ver,
            "version_ok": version_ok,
        }
    except Exception:
        return _no_cuda()


def _no_cuda() -> dict:
    return {"ok": False, "gpu": None, "driver_version": None, "cuda_version": None, "version_ok": False}


def _cuda_version_ok(version: str | None) -> bool:
    if not version:
        return False
    try:
        major, minor = (int(x) for x in version.split(".")[:2])
        return (major, minor) >= (11, 8)
    except ValueError:
        return False
