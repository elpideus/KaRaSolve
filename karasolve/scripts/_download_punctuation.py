"""Subprocess script: downloads oliverguhr/fullstop-punctuation-multilang-large."""
from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from karasolve.ui.punctuation_cache import punctuation_cache_dir
from karasolve.ui._model_info import PUNCTUATION_MODEL_ID


def main() -> None:
    cache_dir = punctuation_cache_dir()
    try:
        from huggingface_hub import snapshot_download
    except ImportError as e:
        print(f"ERROR: Missing dependency: {e}")
        sys.exit(1)

    print(f"Downloading {PUNCTUATION_MODEL_ID}...")
    try:
        snapshot_download(
            repo_id=PUNCTUATION_MODEL_ID,
            local_dir=str(cache_dir),
            local_dir_use_symlinks=False,
        )
    except Exception as e:
        print(f"ERROR: {e}")
        sys.exit(1)

    print(f"Saved to {cache_dir}")
    print("OK")


if __name__ == "__main__":
    main()
