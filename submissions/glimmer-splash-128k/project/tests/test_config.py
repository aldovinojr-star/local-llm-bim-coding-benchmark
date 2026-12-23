"""Tests for rules configuration loading and effective rules."""

import pytest

from bim_qa.config import ConfigError, default_config, load_config
from bim_qa.models import REQUIRED_FIELDS


def test_default_config_contains_expected_categories():
    cfg = default_config()
    for name in ("Walls", "Doors", "Windows", "Floors", "Ceilings", "Ducts", "Pipes"):
        assert cfg.get_category_rules(name) is not None


def test_default_config_effective_required_fields():
    cfg = default_config()
    assert "Hardware" in cfg.effective_required_fields("Doors")
    assert "FireRating" in cfg.effective_required_fields("Walls")
    # Windows declares fire_rating_required=False.
    assert "FireRating" not in cfg.effective_required_fields("Windows")
    assert set(REQUIRED_FIELDS) <= set(cfg.effective_required_fields("UnknownCat"))


def test_default_config_effective_values():
    cfg = default_config()
    assert "L1" in cfg.effective_valid_levels("Walls")
    assert "120 min" in cfg.effective_valid_fire_ratings("Walls")
    # Windows only accepts N/A, 30, 60.
    assert cfg.effective_valid_fire_ratings("Windows") == ("N/A", "30 min", "60 min")


def test_load_bundled_rules(root):
    cfg = load_config(root / "config" / "rules.json")
    assert cfg.version == "1.0"
    assert cfg.get_category_rules("Doors") is not None
    assert "DuctSize" in cfg.effective_required_fields("Ducts")


def test_load_config_missing_file(tmp_path):
    with pytest.raises(ConfigError):
        load_config(tmp_path / "missing.json")


def test_load_config_malformed_json(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{oops", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(path)


def test_load_config_wrong_types(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text('{"required_fields": "ElementID"}', encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(path)


def test_load_config_custom_valid_levels(tmp_path):
    path = tmp_path / "custom.json"
    path.write_text(
        '{"version": "2.0", "valid_levels": ["G", "1", "2"], '
        '"categories": {"Walls": {"valid_levels": ["G"]}}}',
        encoding="utf-8",
    )
    cfg = load_config(path)
    assert cfg.version == "2.0"
    assert cfg.effective_valid_levels("Walls") == ("G",)
    assert cfg.effective_valid_levels("Doors") == ("G", "1", "2")
