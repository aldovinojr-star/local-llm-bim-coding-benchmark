"""Tests for configuration loading and validation (bim_qc.config)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bim_qc.config import ConfigError, load_config, parse_config_dict
from bim_qc.models import Severity


def test_load_valid_config_file(tmp_path: Path, base_config_dict) -> None:
    path = tmp_path / "rules.json"
    path.write_text(json.dumps(base_config_dict), encoding="utf-8")
    config = load_config(path)
    assert "ElementID" in config.required_fields
    assert config.duplicate_severities["ElementID"] is Severity.CRITICAL
    assert config.duplicate_severities["AssetID"] is Severity.WARNING
    assert "2h" in config.allowed_fire_ratings
    assert config.category_rules["Wall"].fire_rating_required is True


def test_load_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "nope.json")


def test_load_malformed_json_raises(tmp_path: Path) -> None:
    path = tmp_path / "rules.json"
    path.write_text("{broken", encoding="utf-8")
    with pytest.raises(ConfigError, match="not valid JSON"):
        load_config(path)


def test_load_root_not_object_raises(tmp_path: Path) -> None:
    path = tmp_path / "rules.json"
    path.write_text("[1, 2, 3]", encoding="utf-8")
    with pytest.raises(ConfigError, match="JSON object"):
        load_config(path)


def test_invalid_severity_raises(base_config_dict) -> None:
    base_config_dict["duplicate_severities"]["ElementID"] = "Severe"
    with pytest.raises(ConfigError, match="Invalid severity"):
        parse_config_dict(base_config_dict)


def test_empty_required_fields_raises(base_config_dict) -> None:
    base_config_dict["required_fields"] = []
    with pytest.raises(ConfigError, match="must not be empty"):
        parse_config_dict(base_config_dict)


def test_category_rules_must_be_objects(base_config_dict) -> None:
    base_config_dict["category_rules"]["Wall"] = "strict"
    with pytest.raises(ConfigError, match="category names to objects"):
        parse_config_dict(base_config_dict)


def test_allowed_materials_parsed(base_config_dict) -> None:
    config = parse_config_dict(base_config_dict)
    assert config.category_rules["Wall"].allowed_materials == frozenset(
        {"Concrete", "Brick"}
    )


def test_defaults_when_sections_omitted() -> None:
    config = parse_config_dict({"required_fields": ["ElementID"]})
    assert config.required_fields == ("ElementID",)
    assert config.allowed_fire_ratings == frozenset()
    assert config.category_rules == {}


def test_project_rules_config_is_valid() -> None:
    """The shipped config/rules.json must load cleanly."""
    project_root = Path(__file__).resolve().parent.parent
    config = load_config(project_root / "config" / "rules.json")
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
