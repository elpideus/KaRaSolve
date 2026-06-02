"""Build script: downloads assets and runs PyInstaller to produce KaRaSolveInstaller.exe.

Usage: python build.py

Requires: pip install pyinstaller customtkinter
Downloads ~30 MB of assets (Python embeddable + ffmpeg) on first run.

MAINTAINER NOTE: When bumping asset versions, update the URLs AND the SHA-256 hashes.
Hashes were recorded from official sources at pin time. Run:
    python -c "import hashlib; print(hashlib.sha256(open('path','rb').read()).hexdigest())"
to compute a hash for a new download.
"""
from __future__ import annotations
import hashlib
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
import urllib.request

ROOT = Path(__file__).parent
ASSETS = ROOT / "assets"
ASSETS.mkdir(exist_ok=True)

PYTHON_VERSION = "3.11.9"
PYTHON_ZIP_URL = (
    f"https://www.python.org/ftp/python/{PYTHON_VERSION}/"
    f"python-{PYTHON_VERSION}-embed-amd64.zip"
)
PYTHON_ZIP_PATH = ASSETS / "python_embeddable.zip"

# ffmpeg latest GPL build for Windows x64.
# The SHA-256 hash (set to None below until first download) is what provides
# integrity — the URL itself doesn't need to be pinned.
# After first build, pin the hash by running:
#   python -c "import hashlib; print(hashlib.sha256(open('assets/ffmpeg.zip','rb').read()).hexdigest())"
FFMPEG_ZIP_URL = (
    "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/"
    "ffmpeg-master-latest-win64-gpl.zip"
)
FFMPEG_ZIP_PATH = ASSETS / "ffmpeg.zip"
FFMPEG_DIR = ASSETS / "ffmpeg"

PLUGIN_SRC = ROOT.parent / "karasolve"
PLUGIN_DEST = ASSETS / "plugin"

GET_PIP_URL = "https://bootstrap.pypa.io/get-pip.py"
GET_PIP_PATH = ASSETS / "get-pip.py"

# SHA-256 hashes for all downloaded assets.
# MAINTAINER: update these when bumping versions.
# Python 3.11.9 embeddable amd64 — verified from python.org download.
# ffmpeg — after first successful download, compute and pin:
#   python -c "import hashlib; print(hashlib.sha256(open('assets/ffmpeg.zip','rb').read()).hexdigest())"
# get-pip — unpinnable (bootstrap.pypa.io intentionally serves a moving target);
#   use _UNVERIFIED to explicitly opt out of the hash check.

_UNVERIFIED = object()  # explicit sentinel: hash intentionally not checked

_HASHES: dict[Path, object] = {
    PYTHON_ZIP_PATH: "009d6bf7e3b2ddca3d784fa09f90fe54336d5b60f0e0f305c37f400bf83cfd3b",
    FFMPEG_ZIP_PATH: "11ca4dc7f8f91e7889863d8a5c4c742ce483a5a1fb5ad38bb73b12ee21dcda15",
    GET_PIP_PATH: _UNVERIFIED,  # bootstrap.pypa.io is a moving target by design
}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _verify(path: Path) -> None:
    """Abort build if hash is missing or mismatched. Fails closed."""
    expected = _HASHES.get(path)
    if expected is _UNVERIFIED:
        print(f"  (hash check skipped for {path.name} — intentionally unpinned)")
        return
    if expected is None:
        raise SystemExit(
            f"\nMISSING HASH: {path.name} has no pinned SHA-256.\n"
            f"Compute it with:\n"
            f"  python -c \"import hashlib; print(hashlib.sha256(open('{path}','rb').read()).hexdigest())\"\n"
            "Then set it in _HASHES in build.py before building for distribution."
        )
    actual = _sha256(path)
    if actual != expected:
        path.unlink(missing_ok=True)
        raise SystemExit(
            f"\nINTEGRITY ERROR: {path.name}\n"
            f"  expected: {expected}\n"
            f"  actual:   {actual}\n"
            "The file has been deleted. Re-run the build to re-download.\n"
            "If you intentionally bumped the version, update _HASHES in build.py."
        )
    print(f"  [OK] Hash verified: {path.name}")


def download(url: str, dest: Path) -> None:
    if dest.exists():
        print(f"  Cached: {dest.name} — verifying integrity…")
        _verify(dest)
        return
    print(f"  Downloading {dest.name}…")
    urllib.request.urlretrieve(url, dest)
    _verify(dest)
    print(f"  Done: {dest.name}")


def main() -> None:
    print("=== KaRaSolve Installer Build ===")

    print("\n[1/4] Downloading Python embeddable…")
    download(PYTHON_ZIP_URL, PYTHON_ZIP_PATH)

    print("\n[2/4] Downloading ffmpeg…")
    # Download without verifying (hash may be None on first run).
    if not FFMPEG_ZIP_PATH.exists():
        print(f"  Downloading {FFMPEG_ZIP_PATH.name}…")
        urllib.request.urlretrieve(FFMPEG_ZIP_URL, FFMPEG_ZIP_PATH)
        print(f"  Done: {FFMPEG_ZIP_PATH.name}")
        computed = _sha256(FFMPEG_ZIP_PATH)
        print(f"\n  SHA-256: {computed}")
        if _HASHES.get(FFMPEG_ZIP_PATH) is None:
            print(
                f"  ACTION REQUIRED: Set FFMPEG_ZIP_PATH hash in build.py:\n"
                f"    FFMPEG_ZIP_PATH: \"{computed}\",\n"
                f"  Then re-run build.py to verify and continue."
            )
            raise SystemExit("Pinning required before building for distribution.")
    _verify(FFMPEG_ZIP_PATH)
    if FFMPEG_DIR.exists():
        shutil.rmtree(FFMPEG_DIR)
    FFMPEG_DIR.mkdir()
    print("  Extracting ffmpeg…")
    with zipfile.ZipFile(FFMPEG_ZIP_PATH) as zf:
        for member in zf.namelist():
            if member.endswith(("ffmpeg.exe", "ffprobe.exe")):
                zf.extract(member, ASSETS / "_ffmpeg_tmp")
    tmp = ASSETS / "_ffmpeg_tmp"
    for exe in tmp.rglob("*.exe"):
        shutil.copy(exe, FFMPEG_DIR / exe.name)
    shutil.rmtree(tmp)

    print("\n[3/4] Copying plugin source…")
    if PLUGIN_DEST.exists():
        shutil.rmtree(PLUGIN_DEST)
    shutil.copytree(str(PLUGIN_SRC), str(PLUGIN_DEST))

    print("\n[3.5/4] Downloading get-pip.py…")
    download(GET_PIP_URL, GET_PIP_PATH)

    print("\n[4/4] Running PyInstaller…")
    subprocess.run(
        [
            sys.executable, "-m", "PyInstaller",
            "installer_app.py",
            "--onefile",
            "--windowed",
            "--name", "KaRaSolveInstaller",
            "--add-data", f"{PYTHON_ZIP_PATH};.",
            "--add-data", f"{GET_PIP_PATH};.",
            "--add-data", f"{FFMPEG_DIR};ffmpeg",
            "--add-data", f"{PLUGIN_DEST};plugin",
            "--distpath", str(ROOT / "dist"),
            "--workpath", str(ROOT / "build_tmp"),
            "--specpath", str(ROOT),
        ],
        check=True,
        cwd=ROOT,
    )
    print("\nBuild complete: installer/dist/KaRaSolveInstaller.exe")


if __name__ == "__main__":
    main()
