"""Persistent JSON configuration management.

Stored at %LOCALAPPDATA%/KaRaSolve/config.json.
"""
from __future__ import annotations
import copy
import json
import os
from pathlib import Path
from typing import Any

_CONFIG_DIR: Path = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "KaRaSolve"
_CACHE: dict[str, Any] | None = None

_DEFAULTS: dict[str, Any] = {
    "version": "1.0.0",
    "cache_enabled": True,
    "hf_token": "",
    "last_settings": {
        "whisper_model": "base",
        "max_words_per_line": 5,
        "max_lines": 2,
        "strip_punctuation": False,
        "highlight_spoken_word": False,
        "speaker_count": 1,
        "speaker_base_colors": [[1.0, 1.0, 1.0]],
        "speaker_highlight_colors": [[1.0, 1.0, 0.0]],
    },
}

_DEFAULT_BASE_COLOR = [1.0, 1.0, 1.0]
_DEFAULT_HIGHLIGHT_COLOR = [1.0, 1.0, 0.0]


def _config_file() -> Path:
    return _CONFIG_DIR / "config.json"


def load() -> dict[str, Any]:
    """Return a deep copy of the current config, loading from disk on first call."""
    global _CACHE
    if _CACHE is not None:
        return _copy(_CACHE)
    if not _config_file().exists():
        _CACHE = _copy_defaults()
        return _copy(_CACHE)
    try:
        with _config_file().open("r", encoding="utf-8") as f:
            data = json.load(f)
        merged = _copy_defaults()
        merged.update({k: v for k, v in data.items() if k != "last_settings"})
        raw_ls = data.get("last_settings", {})
        merged_ls = {**_DEFAULTS["last_settings"], **raw_ls}

        # Migrate legacy highlight_color → speaker_highlight_colors
        if "highlight_color" in merged_ls and "speaker_highlight_colors" not in raw_ls:
            merged_ls["speaker_highlight_colors"] = [merged_ls["highlight_color"]]
        merged_ls.pop("highlight_color", None)

        count = int(merged_ls.get("speaker_count", 1))
        merged_ls["speaker_count"] = max(1, count)
        merged_ls["speaker_base_colors"] = _normalize_color_list(
            merged_ls.get("speaker_base_colors"), merged_ls["speaker_count"],
            default=_DEFAULT_BASE_COLOR,
        )
        merged_ls["speaker_highlight_colors"] = _normalize_color_list(
            merged_ls.get("speaker_highlight_colors"), merged_ls["speaker_count"],
            default=_DEFAULT_HIGHLIGHT_COLOR,
        )
        merged["last_settings"] = merged_ls
        _CACHE = merged
        return _copy(_CACHE)
    except json.JSONDecodeError:
        _CACHE = _copy_defaults()
        return _copy(_CACHE)


def save(cfg: dict[str, Any]) -> None:
    """Persist config to disk and update in-memory cache."""
    global _CACHE
    _CACHE = copy.deepcopy(cfg)
    _CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with _config_file().open("w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


def get_cache_enabled() -> bool:
    return bool(load().get("cache_enabled", True))


def set_cache_enabled(enabled: bool) -> None:
    cfg = load()
    cfg["cache_enabled"] = enabled
    save(cfg)


def get_last_settings() -> dict[str, Any]:
    return load().get("last_settings", dict(_DEFAULTS["last_settings"]))


def save_last_settings(settings_dict: dict[str, Any]) -> None:
    cfg = load()
    merged = {**_DEFAULTS["last_settings"], **cfg.get("last_settings", {}), **settings_dict}
    merged.pop("highlight_color", None)
    count = max(1, int(merged.get("speaker_count", 1)))
    merged["speaker_count"] = count
    merged["speaker_base_colors"] = _normalize_color_list(
        merged.get("speaker_base_colors"), count, default=_DEFAULT_BASE_COLOR,
    )
    merged["speaker_highlight_colors"] = _normalize_color_list(
        merged.get("speaker_highlight_colors"), count, default=_DEFAULT_HIGHLIGHT_COLOR,
    )
    cfg["last_settings"] = merged
    save(cfg)


def _copy_defaults() -> dict[str, Any]:
    return copy.deepcopy(_DEFAULTS)


def _copy(cfg: dict[str, Any]) -> dict[str, Any]:
    return copy.deepcopy(cfg)


def _normalize_color_list(
    value: Any,
    count: int,
    default: list[float] | None = None,
) -> list[list[float]]:
    """Validate and return a list of exactly `count` RGB triples.

    Missing or invalid entries are replaced with `default`.
    """
    if default is None:
        default = _DEFAULT_BASE_COLOR
    base = list(value) if isinstance(value, (list, tuple)) else []
    result: list[list[float]] = []
    for i in range(count):
        entry = base[i] if i < len(base) else None
        result.append(_normalize_single_color(entry, default))
    return result


def _normalize_single_color(value: Any, default: list[float]) -> list[float]:
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        return list(default)
    normalized: list[float] = []
    try:
        for channel in value:
            ch = float(channel)
            if ch < 0.0 or ch > 1.0:
                return list(default)
            normalized.append(ch)
    except (TypeError, ValueError):
        return list(default)
    return normalized



def get_hf_token() -> str:
    return str(load().get("hf_token", ""))


def set_hf_token(token: str) -> None:
    cfg = load()
    cfg["hf_token"] = token
    save(cfg)
