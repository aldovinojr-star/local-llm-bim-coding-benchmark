"""Tests for rule-configuration loading and validation."""

from __future__ import annotations

import json

import pytest

from bim_qaqc.config import ConfigError, load_rule_config
from bim_qaqc.models import Severity
from conftest import DEFAULT_RULES

MINIMAL_CONFIG = {
    "required_fields": ["ElementID"],
    "valid_fire_ratings": ["1HR"],
    "valid_levels": ["L01"],
}


def _write_config(tmp_path, payload, name: str = "rules.json"):
    path = tmp_path / name
    if isinstance(payload, str):
        path.write_text(payload, encoding="utf-8")
    else:
        path.write_text(json.dumps(payload), encoding="utf-8")
    return path


class TestDefaultConfiguration:
    """The shipped default_rules.json must be loadable and sane."""

    def test_default_config_loads_with_all_core_fields(self):
        config = load_rule_config(DEFAULT_RULES)
        assert set(config.required_fields) >= {
            "ElementID",
            "Category",
            "Family",
            "Type",
            "Level",
            "FireRating",
            "AssetID",
            "Material",
        }

    def test_default_config_category_rules(self):
        config = load_rule_config(DEFAULT_RULES)
        assert config.categories["Door"].valid_fire_ratings == ("1HR", "2HR", "90MIN")
        assert config.categories["Equipment"].required_fields == ("PowerRating",)
        assert config.categories["Wall"].valid_fire_ratings == ("1HR", "2HR", "4HR")

    def test_default_config_patterns_compiled(self):
        config = load_rule_config(DEFAULT_RULES)
        assert config.id_patterns["ElementID"].fullmatch("DOOR-00001")
        assert not config.id_patterns["AssetID"].fullmatch("AST-1")

    def test_default_severities_merged(self):
        config = load_rule_config(DEFAULT_RULES)
        assert config.severity_for("duplicate_asset_id") is Severity.WARNING
        assert config.severity_for("unknown_category") is Severity.INFO
        assert config.severity_for("invalid_fire_rating") is Severity.CRITICAL


class TestConfigErrors:
    """Structural problems in the configuration must raise ConfigError."""

    def test_missing_file_raises(self, tmp_path):
        with pytest.raises(ConfigError, match="not found"):
            load_rule_config(tmp_path / "nope.json")

    def test_invalid_json_raises(self, tmp_path):
        with pytest.raises(ConfigError, match="Invalid JSON"):
            load_rule_config(_write_config(tmp_path, "{oops"))

    def test_root_must_be_object(self, tmp_path):
        with pytest.raises(ConfigError, match="JSON object"):
            load_rule_config(_write_config(tmp_path, []))

    def test_missing_required_key_raises(self, tmp_path):
        payload = {k: v for k, v in MINIMAL_CONFIG.items() if k != "valid_levels"}
        with pytest.raises(ConfigError, match="valid_levels"):
            load_rule_config(_write_config(tmp_path, payload))

    def test_empty_list_raises(self, tmp_path):
        payload = dict(MINIMAL_CONFIG, required_fields=[])
        with pytest.raises(ConfigError, match="must not be empty"):
            load_rule_config(_write_config(tmp_path, payload))

    def test_invalid_severity_value_raises(self, tmp_path):
        payload = dict(MINIMAL_CONFIG, severities={"duplicate_asset_id": "Bogus"})
        with pytest.raises(ConfigError, match="must be one of"):
            load_rule_config(_write_config(tmp_path, payload))

    def test_unknown_rule_id_in_severities_raises(self, tmp_path):
        payload = dict(MINIMAL_CONFIG, severities={"not_a_rule": "Info"})
        with pytest.raises(ConfigError, match="not a known rule"):
            load_rule_config(_write_config(tmp_path, payload))

    def test_invalid_regex_raises(self, tmp_path):
        payload = dict(MINIMAL_CONFIG, id_patterns={"ElementID": "[unclosed"})
        with pytest.raises(ConfigError, match="regular expression"):
            load_rule_config(_write_config(tmp_path, payload))

    def test_unknown_category_key_raises(self, tmp_path):
        payload = dict(MINIMAL_CONFIG, categories={"Door": {"bogus": True}})
        with pytest.raises(ConfigError, match="unknown key"):
            load_rule_config(_write_config(tmp_path, payload))

    def test_severity_override_is_applied(self, tmp_path):
        payload = dict(
            MINIMAL_CONFIG, severities={"duplicate_asset_id": "Critical"}
        )
        config = load_rule_config(_write_config(tmp_path, payload))
        assert config.severity_for("duplicate_asset_id") is Severity.CRITICAL
        # untouched rules keep their defaults
        assert config.severity_for("unknown_category") is Severity.INFO
