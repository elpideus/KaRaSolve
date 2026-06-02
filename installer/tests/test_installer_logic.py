from __future__ import annotations
import os
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
import installer_logic as logic


def test_find_resolve_scripts_dir_returns_default_if_exists(tmp_path):
    scripts_dir = tmp_path / "Edit"
    scripts_dir.mkdir(parents=True)
    with patch.object(logic, "_resolve_scripts_default", return_value=scripts_dir):
        result = logic.find_resolve_scripts_dir()
    assert result == scripts_dir


def test_find_resolve_scripts_dir_returns_none_if_missing(tmp_path):
    with patch.object(logic, "_resolve_scripts_default", return_value=tmp_path / "nonexistent"):
        with patch.object(logic, "_resolve_scripts_from_registry", return_value=None):
            result = logic.find_resolve_scripts_dir()
    assert result is None


def test_detect_cuda_parses_smi_output():
    smi_csv = "NVIDIA GeForce RTX 3080, 531.14\n"
    smi_plain = "Driver Version: 531.14    CUDA Version: 12.1\n"
    mock_csv = MagicMock(returncode=0, stdout=smi_csv)
    mock_plain = MagicMock(returncode=0, stdout=smi_plain)
    with patch("subprocess.run", side_effect=[mock_csv, mock_plain]):
        info = logic.detect_cuda()
    assert info["gpu"] == "NVIDIA GeForce RTX 3080"
    assert info["cuda_version"] == "12.1"
    assert info["ok"] is True
    assert info["version_ok"] is True


def test_detect_cuda_returns_not_ok_when_smi_fails():
    with patch("subprocess.run", side_effect=FileNotFoundError):
        info = logic.detect_cuda()
    assert info["ok"] is False
    assert info["gpu"] is None


def test_detect_cuda_warns_on_old_version():
    smi_csv = "NVIDIA GPU, 400.00\n"
    smi_plain = "Driver Version: 400.00    CUDA Version: 10.0\n"
    mock_csv = MagicMock(returncode=0, stdout=smi_csv)
    mock_plain = MagicMock(returncode=0, stdout=smi_plain)
    with patch("subprocess.run", side_effect=[mock_csv, mock_plain]):
        info = logic.detect_cuda()
    assert info["ok"] is True
    assert info["version_ok"] is False


def test_karasolve_install_dir_under_localappdata(tmp_path):
    with patch.dict(os.environ, {"LOCALAPPDATA": str(tmp_path)}):
        d = logic.karasolve_install_dir()
    assert d == tmp_path / "KaRaSolve"
