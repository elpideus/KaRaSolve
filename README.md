# KaRaSolve

> Automatic captioning for DaVinci Resolve Studio — powered by Whisper.

**KaRaSolve is in early development.** Expect rough edges, breaking changes between releases, and incomplete features. Contributions and bug reports are welcome.

KaRaSolve is a DaVinci Resolve Studio plugin that automatically transcribes a timeline audio track and places styled Text+ captions on a destination video track. It handles transcription, speaker diarization, forced alignment, and caption coloring — all from within Resolve's scripting interface.

---

## Requirements

- **DaVinci Resolve Studio 20+** (UIManager is Studio-only; the free version will not work)
- Python 3.11 (embedded copy is bundled by the installer on Windows)
- [ffmpeg](https://ffmpeg.org/) — bundled by the Windows installer; must be on `PATH` for manual installs
- An internet connection on first run to download Whisper model weights

## Installation (Windows)

The recommended way to install KaRaSolve on Windows is via the bundled installer:

1. Download the latest `KaRaSolve-Setup.exe` from the [Releases](../../releases) page.
2. Run the installer and follow the on-screen steps.
3. Restart DaVinci Resolve.
4. The plugin appears under **Workspace → Scripts → KaRaSolve**.

### Manual installation

1. Clone or download this repository.
2. Install dependencies into a Python 3.11 environment:
   ```
   pip install faster-whisper pyannote.audio flask
   ```
3. Copy the `karasolve/` folder into your Resolve scripts directory:
   ```
   %APPDATA%\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts\Edit\
   ```
4. Restart DaVinci Resolve.

## Quick Start

1. Add a styled Text+ clip to the root of your Media Pool — this becomes the caption template.
2. Open your timeline in DaVinci Resolve.
3. Go to **Workspace → Scripts → KaRaSolve → KaRaSolve**.
4. Select your audio track, destination video track, and template clip.
5. Choose a Whisper model size and click **Run**.

On first use, KaRaSolve will download the selected model weights (~150 MB for `base`, ~3 GB for `large-v3`). Subsequent runs use the cached weights.

## Features

| Feature | Status |
|---|---|
| Whisper transcription (all model sizes) | Stable |
| Speaker diarization (pyannote.audio) | Beta |
| Forced alignment correction | Beta |
| Per-speaker caption coloring | Beta |
| Punctuation restoration (Gemma-based) | In progress |
| SRT import / export | In progress |
| Web UI | In progress |

## Cache Manager

**Workspace → Scripts → KaRaSolve → Cache Manager** lets you view, enable, disable, and clear the transcription cache.

## License

GPL v3 — see [LICENSE](LICENSE).
