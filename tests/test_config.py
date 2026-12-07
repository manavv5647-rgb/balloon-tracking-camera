from pathlib import Path

import pytest

from balloon_tracker.config import Config, ConfigError, load_config

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_defaults_load_without_a_file():
    cfg = load_config(None)
    assert isinstance(cfg, Config)
    assert cfg.camera.width > 0
    assert cfg.servos.pan_min < cfg.servos.pan_center < cfg.servos.pan_max


def test_yaml_overrides_only_the_values_given(tmp_path):
    f = tmp_path / "c.yaml"
    f.write_text("camera:\n  index: 2\nservos:\n  invert_pan: true\n")
    cfg = load_config(f)
    assert cfg.camera.index == 2
    assert cfg.servos.invert_pan is True
    assert cfg.camera.width == Config().camera.width


def test_misspelled_setting_gives_a_clear_error(tmp_path):
    f = tmp_path / "c.yaml"
    f.write_text("camera:\n  widht: 800\n")
    with pytest.raises(ConfigError, match="widht"):
        load_config(f)


def test_unknown_section_gives_a_clear_error(tmp_path):
    f = tmp_path / "c.yaml"
    f.write_text("camra:\n  index: 1\n")
    with pytest.raises(ConfigError, match="camra"):
        load_config(f)


def test_wrong_type_gives_a_clear_error(tmp_path):
    f = tmp_path / "c.yaml"
    f.write_text("camera:\n  index: one\n")
    with pytest.raises(ConfigError, match="index"):
        load_config(f)


def test_project_config_file_is_valid():
    cfg = load_config(PROJECT_ROOT / "config.yaml")
    assert cfg.detector.mode in ("auto", "yolo", "classical")
