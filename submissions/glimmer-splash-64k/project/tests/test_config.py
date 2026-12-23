"""Tests for external JSON rule configuration."""

from __future__ import annotations

import json

import pytest

from bim_qaqc.config import default_config, load_config
from bim_qaqc.errors import BIMConfigError, BIMInputError
from bim_qaqc.models import REQUIRED_FIELDS
from tests.conftest import RULES_JSON


def write(tmp_path, name, payload):
    path = tmp_path / name
    path.write_text(payload if isinstance(payload, str) else json.dumps(payload), encoding="utf-8")
    return path


def test_load_shipped_rules(file_config):
    assert file_config.required_parameters == REQUIRED_FIELDS
    assert "L1" in file_config.valid_levels
    assert file_config.category_rules["Doors"].fire_rating_required is True
    assert file_config.category_rules["Doors"].valid_fire_ratings == ("30 min", "60 min", "90 min")


def test_default_config_matches_shipped_rules():
    defaults = default_config()
    shipped = load_config(RULES_JSON)
    assert defaults.valid_levels == shipped.valid_levels
    assert defaults.valid_fire_ratings == shipped.valid_fire_ratings
    assert set(defaults.category_rules) == set(shipped.category_rules)


def test_load_config_missing_file(tmp_path):
    with pytest.raises(BIMInputError):
        load_config(tmp_path / "nope.json")


def test_load_config_malformed_json(tmp_path):
    with pytest.raises(BIMConfigError):
        load_config(write(tmp_path, "bad.json", "{oops"))


def test_load_config_non_object_root(tmp_path):
    with pytest.raises(BIMConfigError):
        load_config(write(tmp_path, "bad.json", json.dumps([1, 2])))


def test_load_config_empty_list_value_rejected(tmp_path):
    with pytest.raises(BIMConfigError):
        load_config(write(tmp_path, "bad.json", {"valid_levels": []}))


def test_load_config_non_string_value_rejected(tmp_path):
    with pytest.raises(BIMConfigError):
        load_config(write(tmp_path, "bad.json", {"valid_levels": [1, 2]}))


def test_load_config_non_bool_fire_rating_required(tmp_path):
    payload = {"category_rules": {"Walls": {"fire_rating_required": "yes"}}}
    with pytest.raises(BIMConfigError):
        load_config(write(tmp_path, "bad.json", payload))


def test_load_config_partial_file_uses_defaults(tmp_path):
    cfg = load_config(write(tmp_path, "partial.json", {"valid_levels": ["L0", "L1"]}))
    assert cfg.valid_levels == ("L0", "L1")
    assert cfg.required_parameters == REQUIRED_FIELDS
    assert cfg.category_rules == {}
