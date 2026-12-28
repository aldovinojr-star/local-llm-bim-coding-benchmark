"""Tests for bim_qa.config."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bim_qa.config import ConfigError, default_config, load_config, parse_config

ROOT = Path(__file__).resolve().parents[1]


def test_load_bundled_default_rules():
    config = load_config(ROOT / "config" / "default_rules.json")
    assert "ElementID" in config.required_fields
    assert config.get_category_rule("doors") is not None  # case-insensitive
    assert config.fire_rating_required_for("Doors") is True
    assert config.fire_rating_required_for("Floors") is False
    assert "L01" in config.allowed_levels_for("Floors")


def test_default_config_matches_bundled_categories():
    config = default_config()
    assert set(config.categories) >= {"Doors", "Walls", "Floors", "Columns"}
    assert config.required_fields_for("Doors") == tuple(config.required_fields)


def test_category_override_wins_over_global():
    config = parse_config({
        "required_fields": ["ElementID", "Category", "Level"],
        "global": {"allowed_levels": ["L01", "L02"], "valid_fire_ratings": ["60 min"]},
        "categories": {
            "Doors": {"allowed_levels": ["L01"], "valid_fire_ratings": ["90 min"]},
        },
    })
    assert config.allowed_levels_for("Doors") == ("L01",)
    assert config.allowed_levels_for("Walls") == ("L01", "L02")
    assert config.valid_fire_ratings_for("Doors") == ("90 min",)


def test_parse_config_rejects_non_object():
    with pytest.raises(ConfigError):
        parse_config(["not", "a", "dict"])


def test_parse_config_rejects_missing_required_fields():
    with pytest.raises(ConfigError):
        parse_config({"categories": {}})


def test_parse_config_rejects_bad_types():
    with pytest.raises(ConfigError):
        parse_config({"required_fields": "ElementID"})
    with pytest.raises(ConfigError):
        parse_config({
            "required_fields": ["ElementID"],
            "categories": {"Doors": {"fire_rating_required": "yes"}},
        })


def test_load_config_missing_and_malformed(tmp_path):
    with pytest.raises(ConfigError):
        load_config(tmp_path / "missing.json")
    bad = tmp_path / "bad.json"
    bad.write_text("{oops", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(bad)


def test_load_config_round_trip(tmp_path):
    path = tmp_path / "rules.json"
    path.write_text(json.dumps({
        "required_fields": ["ElementID"],
        "categories": {"Doors": {"fire_rating_required": True}},
    }), encoding="utf-8")
    config = load_config(path)
    assert config.required_fields == ("ElementID",)
    assert config.fire_rating_required_for("Doors") is True
