"""Subprocess script: downloads pyannote/speaker-diarization-3.1 to local cache.

Downloads both the pipeline repo and its segmentation sub-model via
huggingface_hub.snapshot_download, then patches config.yaml to use
the local segmentation path so the pipeline loads without a token.

Usage: python _download_diarization.py <hf_token>
"""
from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from karasolve.ui.diarization_cache import diarization_cache_dir
from karasolve.ui._model_info import DIARIZATION_MODEL_ID

_SEGMENTATION_MODEL_ID = "pyannote/segmentation-3.0"


def main() -> None:
    import os
    # Token passed via env var (not argv) so it doesn't appear in process listings.
    token = os.environ.get("KS_HF_TOKEN", "").strip()
    cache_dir = diarization_cache_dir()
    seg_cache_dir = cache_dir.parent / "pyannote-segmentation-3.0"

    try:
        from huggingface_hub import snapshot_download
        import yaml
    except ImportError as e:
        print(f"ERROR: Missing dependency: {e}")
        sys.exit(1)

    print(f"Downloading {DIARIZATION_MODEL_ID}...")
    try:
        snapshot_download(
            repo_id=DIARIZATION_MODEL_ID,
            local_dir=str(cache_dir),
            token=token,
            local_dir_use_symlinks=False,
        )
    except Exception as e:
        print(f"ERROR: {e}")
        sys.exit(1)

    print(f"Downloading {_SEGMENTATION_MODEL_ID}...")
    try:
        seg_cache_dir.mkdir(parents=True, exist_ok=True)
        snapshot_download(
            repo_id=_SEGMENTATION_MODEL_ID,
            local_dir=str(seg_cache_dir),
            token=token,
            local_dir_use_symlinks=False,
        )
    except Exception as e:
        print(f"ERROR: {e}")
        sys.exit(1)

    # Patch config.yaml so the pipeline loads the segmentation model locally
    # without requiring a token or network access at inference time.
    config_path = cache_dir / "config.yaml"
    try:
        with open(config_path) as f:
            config = yaml.safe_load(f)

        params = config.get("pipeline", {}).get("params", {})
        if "segmentation" in params:
            params["segmentation"] = str(seg_cache_dir)
            with open(config_path, "w") as f:
                yaml.dump(config, f, default_flow_style=False, allow_unicode=True)
            print(f"Patched config.yaml -> segmentation: {seg_cache_dir}")
    except Exception as e:
        print(f"WARNING: Could not patch config.yaml: {e}")

    print(f"Saved to {cache_dir}")
    print("OK")


if __name__ == "__main__":
    main()
