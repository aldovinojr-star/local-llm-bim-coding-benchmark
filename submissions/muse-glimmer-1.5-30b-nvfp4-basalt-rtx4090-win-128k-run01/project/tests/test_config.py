"""Configuration loading tests."""

from __future__ import annotations

import json
import pytest

from bim_qa.config import ConfigError, load_config


def _write(tmp_path, payload, name="rules.json"):
    path = tmp_path / name
    path.write_text(payload if isinstance(payload, str) else json.dumps(payload), encoding="utf-8")
    return path


def test_load_default_config(default_config_path):
    config = load_config(default_config_path)
    assert "Walls" in config.categories
    assert "90" in config.valid_fire_ratings
    assert config.allowed_fire_ratings_for("Walls") == ("0", "60", "90", "120", "180")
    assert config.allowed_fire_ratings_for("Nope") == config.valid_fire_ratings
    assert config.rule_for("Nope") is None


def test_load_config_normalises_numeric_ratings(tmp_path):
    path = _write(tmp_path, {"valid_fire_ratings": [60, 90.0], "valid_levels": ["L1"]})
    config = load_config(path)
    assert config.valid_fire_ratings == ("60", "90")


def test_load_config_missing_file_raises(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "missing.json")


def test_load_config_malformed_json_raises(tmp_path):
    with pytest.raises(ConfigError, match="Malformed JSON"):
        load_config(_write(tmp_path, "{oops"))


def test_load_config_top_level_must_be_object(tmp_path):
    with pytest.raises(ConfigError, match="JSON object"):
        load_config(_write(tmp_path, [1, 2, 3]))


def test_load_config_empty_required_fields_raises(tmp_path):
    with pytest.raises(ConfigError, match="must not be empty"):
        load_config(_write(tmp_path, {"required_fields": []}))


def test_load_config_invalid_category_rule_raises(tmp_path):
    with pytest.raises(ConfigError, match="expected a JSON object"):
        load_config(_write(tmp_path, {"categories": {"Walls": "not-an-object"}}))
