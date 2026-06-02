import json
from pathlib import Path
import pytest
import karasolve.config as config_mod


@pytest.fixture(autouse=True)
def isolated_config(tmp_path, monkeypatch):
    monkeypatch.setattr(config_mod, "_CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config_mod, "_CACHE", None)


def test_load_returns_defaults_when_no_file():
    cfg = config_mod.load()
    assert cfg["cache_enabled"] is True
    assert cfg["last_settings"]["whisper_model"] == "base"
    assert cfg["last_settings"]["max_words_per_line"] == 5
    assert cfg["last_settings"]["max_lines"] == 2
    assert cfg["last_settings"]["strip_punctuation"] is False
    assert cfg["last_settings"]["highlight_spoken_word"] is False
    assert cfg["last_settings"]["speaker_highlight_colors"] == [[1.0, 1.0, 0.0]]


def test_save_and_load_roundtrip():
    cfg = config_mod.load()
    cfg["cache_enabled"] = False
    cfg["last_settings"]["whisper_model"] = "large-v3"
    config_mod.save(cfg)

    loaded = config_mod.load()
    assert loaded["cache_enabled"] is False
    assert loaded["last_settings"]["whisper_model"] == "large-v3"


def test_get_cache_enabled_default():
    assert config_mod.get_cache_enabled() is True


def test_set_cache_enabled():
    config_mod.set_cache_enabled(False)
    assert config_mod.get_cache_enabled() is False


def test_get_last_settings_returns_dict():
    s = config_mod.get_last_settings()
    assert "whisper_model" in s
    assert "max_words_per_line" in s


def test_save_last_settings():
    config_mod.save_last_settings({"whisper_model": "small", "max_words_per_line": 3,
                                    "max_lines": 1, "strip_punctuation": True})
    s = config_mod.get_last_settings()
    assert s["whisper_model"] == "small"
    assert s["strip_punctuation"] is True


def test_load_handles_corrupt_file():
    p = config_mod._config_file()
    p.write_text("not json")
    cfg = config_mod.load()
    assert cfg["cache_enabled"] is True


def test_load_merges_missing_keys():
    p = config_mod._config_file()
    p.write_text(json.dumps({"cache_enabled": False}))
    cfg = config_mod.load()
    assert cfg["cache_enabled"] is False
    assert "last_settings" in cfg
    assert cfg["last_settings"]["whisper_model"] == "base"
    assert cfg["last_settings"]["max_words_per_line"] == 5
    assert cfg["last_settings"]["highlight_spoken_word"] is False
    assert cfg["last_settings"]["speaker_highlight_colors"] == [[1.0, 1.0, 0.0]]

def test_load_replaces_invalid_highlight_color():
    p = config_mod._config_file()
    p.write_text(json.dumps({
        "last_settings": {
            "speaker_highlight_colors": [
                [
                    "####################################################################################################",
                    1.0,
                    0.0,
                ],
            ],
        },
    }))
    cfg = config_mod.load()
    assert cfg["last_settings"]["speaker_highlight_colors"] == [[1.0, 1.0, 0.0]]


def test_save_last_settings_replaces_invalid_highlight_color():
    config_mod.save_last_settings({"speaker_highlight_colors": [[2.0, 1.0, 0.0]]})
    s = config_mod.get_last_settings()
    assert s["speaker_highlight_colors"] == [[1.0, 1.0, 0.0]]



def test_save_creates_directory_when_missing(monkeypatch, tmp_path):
    new_dir = tmp_path / "subdir_that_does_not_exist"
    monkeypatch.setattr(config_mod, "_CONFIG_DIR", new_dir)
    assert not new_dir.exists()
    config_mod.save(config_mod.load())
    assert new_dir.exists()
    assert (new_dir / "config.json").exists()


def test_get_hf_token_default():
    assert config_mod.get_hf_token() == ""


def test_set_and_get_hf_token():
    config_mod.set_hf_token("hf_abc123")
    assert config_mod.get_hf_token() == "hf_abc123"


def test_set_hf_token_empty_string():
    config_mod.set_hf_token("hf_abc123")
    config_mod.set_hf_token("")
    assert config_mod.get_hf_token() == ""


def test_new_speaker_defaults():
    cfg = config_mod.load()
    ls = cfg["last_settings"]
    assert ls["speaker_count"] == 1
    assert ls["speaker_base_colors"] == [[1.0, 1.0, 1.0]]
    assert ls["speaker_highlight_colors"] == [[1.0, 1.0, 0.0]]
    assert "highlight_color" not in ls


def test_highlight_color_migration():
    """Old config with highlight_color but no speaker fields migrates correctly."""
    import json
    p = config_mod._config_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({
        "version": "1.0.0",
        "cache_enabled": True,
        "last_settings": {
            "whisper_model": "base",
            "max_words_per_line": 5,
            "max_lines": 2,
            "strip_punctuation": False,
            "highlight_spoken_word": False,
            "highlight_color": [0.0, 1.0, 0.5],
        }
    }))
    config_mod._CACHE = None
    cfg = config_mod.load()
    ls = cfg["last_settings"]
    assert ls["speaker_highlight_colors"] == [[0.0, 1.0, 0.5]]
    assert "highlight_color" not in ls


def test_normalize_color_list_pads_missing_entries():
    result = config_mod._normalize_color_list([[1.0, 0.0, 0.0]], 3)
    assert len(result) == 3
    assert result[0] == [1.0, 0.0, 0.0]
    assert result[1] == [1.0, 1.0, 1.0]  # base default
    assert result[2] == [1.0, 1.0, 1.0]


def test_normalize_highlight_color_list_pads_missing_entries():
    result = config_mod._normalize_color_list([[1.0, 0.0, 0.0]], 2, default=[1.0, 1.0, 0.0])
    assert len(result) == 2
    assert result[1] == [1.0, 1.0, 0.0]  # highlight default


def test_save_last_settings_persists_speaker_fields():
    config_mod.save_last_settings({
        "speaker_count": 2,
        "speaker_base_colors": [[1.0, 0.0, 0.0], [0.0, 0.0, 1.0]],
        "speaker_highlight_colors": [[1.0, 1.0, 0.0], [0.0, 1.0, 1.0]],
    })
    s = config_mod.get_last_settings()
    assert s["speaker_count"] == 2
    assert s["speaker_base_colors"] == [[1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]
