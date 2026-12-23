"""Tests for models (normalisation) and configuration loading."""

import json

import pytest

from bim_qa import BimElement, ConfigError, Severity, config_from_dict, load_config
from bim_qa.validator import canonical_fire_rating
from tests.conftest import make_element


def test_from_mapping_strips_whitespace():
    element = make_element(ElementID="  E-9  ", Material=" Concrete ")
    assert element.element_id == "E-9"
    assert element.material == "Concrete"


def test_from_mapping_whitespace_only_becomes_none():
    assert make_element(Material="   ").material is None


def test_from_mapping_null_becomes_none():
    assert make_element(FireRating=None).fire_rating is None


def test_from_mapping_numeric_becomes_string():
    assert make_element(ElementID=42).element_id == "42"


def test_from_mapping_bool_is_invalid_type():
    element = make_element(Material=True)
    assert element.material is None
    assert "Material" in element.invalid_type_fields


def test_from_mapping_list_is_invalid_type():
    element = make_element(Family=["Wall"])
    assert element.family is None
    assert "Family" in element.invalid_type_fields


def test_from_mapping_header_whitespace_and_extra_fields():
    element = BimElement.from_mapping({" ElementID ": "E-1", "Comment": "keep me"})
    assert element.element_id == "E-1"
    assert element.extra == {"Comment": "keep me"}


def test_canonical_fire_ratings():
    assert canonical_fire_rating("60 min") == "60 min"
    assert canonical_fire_rating("60 minutes") == "60 min"
    assert canonical_fire_rating("1 hr") == "60 min"
    assert canonical_fire_rating("2 hours") == "120 min"
    assert canonical_fire_rating("90") == "90 min"
    assert canonical_fire_rating("None") == "None"
    assert canonical_fire_rating("flammable") is None
    assert canonical_fire_rating("45.5 min") is None


def test_config_defaults_when_empty():
    config = config_from_dict({})
    assert "L1" in config.valid_levels
    assert config.duplicate_element_id_severity == Severity.CRITICAL
    assert config.duplicate_asset_id_severity == Severity.WARNING


def test_load_real_config_has_category_rules(config):
    assert config.rule_for("walls") is not None  # case-insensitive
    assert config.rule_for("Walls").fire_rating_required is True  # type: ignore[union-attr]
    assert config.rule_for("Nope") is None


def test_load_config_missing_file(tmp_path):
    with pytest.raises(ConfigError):
        load_config(tmp_path / "missing.json")


def test_load_config_malformed_json(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(bad)


def test_config_invalid_severity_rejected():
    with pytest.raises(ConfigError):
        config_from_dict({"severities": {"invalid_level": "Fatal"}})


def test_config_invalid_valid_levels_rejected():
    with pytest.raises(ConfigError):
        config_from_dict({"valid_levels": "L1"})


def test_severity_from_string_case_insensitive():
    assert Severity.from_string("critical") == Severity.CRITICAL
    with pytest.raises(ValueError):
        Severity.from_string("Fatal")


def test_category_rule_material_check_case_insensitive(config):
    rule = config.rule_for("Walls")
    assert rule is not None and rule.is_material_allowed("concrete")
    assert not rule.is_material_allowed("Plastic")
