"""Tests for config module."""

import pytest
import json
from pathlib import Path
from bim_qa.config import RuleConfig


class TestRuleConfig:
    """Tests for RuleConfig class."""

    def test_load_default_config(self, tmp_path):
        """Test loading default configuration."""
        config_path = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category"],
            "category_rules": {
                "Wall": {
                    "required_fields": ["FireRating"],
                    "valid_fire_ratings": ["1-hour", "2-hour"],
                }
            },
            "severity_levels": {
                "missing_required_field": "Critical",
            },
        }
        with config_path.open("w") as f:
            json.dump(config, f)

        rule_config = RuleConfig(config_path)

        assert rule_config.get_required_fields() == ["ElementID", "Category"]
        assert rule_config.get_category_rules("Wall")["required_fields"] == ["FireRating"]
        assert rule_config.get_valid_fire_ratings("Wall") == ["1-hour", "2-hour"]

    def test_load_custom_config(self, tmp_path):
        """Test loading custom configuration file."""
        config_path = tmp_path / "custom_rules.json"
        config = {
            "required_fields": ["ID", "Name"],
            "category_rules": {
                "Window": {
                    "required_fields": ["Material"],
                    "valid_fire_ratings": [],
                }
            },
            "severity_levels": {
                "missing_required_field": "Warning",
            },
        }
        with config_path.open("w") as f:
            json.dump(config, f)

        rule_config = RuleConfig(config_path)

        assert rule_config.get_required_fields() == ["ID", "Name"]
        assert rule_config.get_category_rules("Window")["required_fields"] == ["Material"]

    def test_missing_config_uses_defaults(self, tmp_path):
        """Test missing config file uses default rules."""
        config_path = tmp_path / "nonexistent.json"

        rule_config = RuleConfig(config_path)

        assert "ElementID" in rule_config.get_required_fields()
        assert "Wall" in rule_config.get_category_rules("Wall") or rule_config.get_category_rules("Wall") == {}

    def test_get_severity(self, tmp_path):
        """Test severity level retrieval."""
        config_path = tmp_path / "rules.json"
        config = {
            "required_fields": [],
            "category_rules": {},
            "severity_levels": {
                "missing_required_field": "Critical",
                "invalid_field_type": "Warning",
            },
        }
        with config_path.open("w") as f:
            json.dump(config, f)

        rule_config = RuleConfig(config_path)

        assert rule_config.get_severity("missing_required_field") == "Critical"
        assert rule_config.get_severity("invalid_field_type") == "Warning"
        assert rule_config.get_severity("unknown_rule") == "Warning"

    def test_get_valid_fire_ratings(self, tmp_path):
        """Test fire rating retrieval."""
        config_path = tmp_path / "rules.json"
        config = {
            "required_fields": [],
            "category_rules": {
                "Wall": {
                    "valid_fire_ratings": ["1-hour", "2-hour", "4-hour"],
                },
                "Door": {
                    "valid_fire_ratings": ["20-minute", "45-minute", "1-hour"],
                },
            },
            "severity_levels": {},
        }
        with config_path.open("w") as f:
            json.dump(config, f)

        rule_config = RuleConfig(config_path)

        assert rule_config.get_valid_fire_ratings("Wall") == ["1-hour", "2-hour", "4-hour"]
        assert rule_config.get_valid_fire_ratings("Door") == ["20-minute", "45-minute", "1-hour"]
        assert rule_config.get_valid_fire_ratings("Window") == []

    def test_get_required_category_fields(self, tmp_path):
        """Test required fields for category."""
        config_path = tmp_path / "rules.json"
        config = {
            "required_fields": [],
            "category_rules": {
                "Wall": {
                    "required_fields": ["FireRating", "Material"],
                },
            },
            "severity_levels": {},
        }
        with config_path.open("w") as f:
            json.dump(config, f)

        rule_config = RuleConfig(config_path)

        assert rule_config.get_required_category_fields("Wall") == ["FireRating", "Material"]
        assert rule_config.get_required_category_fields("Window") == []