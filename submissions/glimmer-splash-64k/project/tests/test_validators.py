"""Tests for pure validation logic (no file I/O)."""

from __future__ import annotations

from collections import Counter

import pytest

from bim_qaqc.models import Severity
from bim_qaqc.validators import validate_element, validate_elements
from tests.conftest import make_element


def codes(violations):
    return [v.code for v in violations]


def test_compliant_element_has_no_violations(config):
    assert validate_element(make_element(), config) == []


def test_missing_required_field_is_critical(config):
    violations = validate_element(make_element(material=""), config)
    assert codes(violations) == ["MISSING_REQUIRED"]
    assert violations[0].severity is Severity.CRITICAL
    assert violations[0].field == "Material"


def test_multiple_missing_fields_each_reported(config):
    violations = validate_element(make_element(category="", level="", asset_id=""), config)
    assert codes(violations).count("MISSING_REQUIRED") == 3


def test_duplicate_element_id_flags_only_later_occurrence(config):
    report = validate_elements(
        [make_element(source_index=0), make_element(asset_id="A-002", source_index=1)], config
    )
    assert codes(report.violations) == ["DUPLICATE_ELEMENT_ID"]
    assert report.violations[0].source_index == 1
    assert report.compliant_elements == 1


def test_duplicate_asset_id_is_warning(config):
    report = validate_elements(
        [make_element(source_index=0), make_element(element_id="E-002", source_index=1)], config
    )
    assert codes(report.violations) == ["DUPLICATE_ASSET_ID"]
    assert report.violations[0].severity is Severity.WARNING


def test_empty_ids_are_not_duplicates(config):
    report = validate_elements(
        [make_element(element_id="", asset_id="", source_index=0),
         make_element(element_id="", asset_id="", source_index=1)], config
    )
    assert "DUPLICATE_ELEMENT_ID" not in codes(report.violations)
    assert "DUPLICATE_ASSET_ID" not in codes(report.violations)


def test_validate_element_with_explicit_seen_counters(config):
    seen = Counter({"E-001": 1})
    assert codes(validate_element(make_element(), config, seen)) == ["DUPLICATE_ELEMENT_ID"]


def test_invalid_level_is_warning(config):
    violations = validate_element(make_element(level="L9"), config)
    assert codes(violations) == ["INVALID_LEVEL"]
    assert violations[0].severity is Severity.WARNING


def test_level_match_is_case_insensitive(config):
    assert validate_element(make_element(level="l1"), config) == []


def test_missing_level_is_not_also_invalid_level(config):
    assert codes(validate_element(make_element(level=""), config)) == ["MISSING_REQUIRED"]


def test_invalid_fire_rating_critical_for_fire_required_category(config):
    violations = validate_element(make_element(category="Doors", fire_rating="45 min"), config)
    assert codes(violations) == ["INVALID_FIRE_RATING"]
    assert violations[0].severity is Severity.CRITICAL


def test_invalid_fire_rating_warning_for_other_categories(config):
    # 120 min is globally valid but not allowed for Windows.
    violations = validate_element(make_element(category="Windows", fire_rating="120 min"), config)
    assert codes(violations) == ["INVALID_FIRE_RATING"]
    assert violations[0].severity is Severity.WARNING


def test_valid_category_specific_fire_rating_passes(config):
    assert validate_element(make_element(category="Doors", fire_rating="90 min"), config) == []


def test_unknown_category_is_warning(config):
    violations = validate_element(make_element(category="Furniture"), config)
    assert codes(violations) == ["UNKNOWN_CATEGORY"]
    assert violations[0].severity is Severity.WARNING


def test_generic_material_is_info_only_and_stays_compliant(config):
    report = validate_elements([make_element(material="TBD")], config)
    assert codes(report.violations) == ["GENERIC_MATERIAL"]
    assert report.violations[0].severity is Severity.INFO
    assert report.compliance_percentage == 100.0
    assert report.compliant_elements == 1


def test_compliance_percentage_and_category_stats(config):
    report = validate_elements(
        [make_element(source_index=0),
         make_element(element_id="E-2", asset_id="A-002", level="L9", source_index=1),
         make_element(element_id="E-3", asset_id="A-003", category="Doors", source_index=2)],
        config,
    )
    assert report.total_elements == 3
    assert report.compliant_elements == 2
    assert report.non_compliant_elements == 1
    assert report.compliance_percentage == pytest.approx(66.67)
    walls = next(s for s in report.category_stats if s.category == "Walls")
    assert (walls.total_elements, walls.compliant_elements) == (2, 1)
    assert walls.compliance_percentage == pytest.approx(50.0)
    doors = next(s for s in report.category_stats if s.category == "Doors")
    assert doors.compliance_percentage == 100.0


def test_empty_dataset_compliance_is_none(config):
    report = validate_elements([], config)
    assert report.total_elements == 0
    assert report.compliance_percentage is None
    assert report.category_stats == []
    assert report.severity_counts == {"Critical": 0, "Warning": 0, "Info": 0}


def test_category_rule_can_override_required_fields(config):
    from bim_qaqc.config import CategoryRule, ValidationConfig

    custom = ValidationConfig(category_rules={
        "Walls": CategoryRule(name="Walls", required_fields=("ElementID", "Category")),
    })
    # Missing Material is fine under the custom category rule.
    assert validate_element(make_element(material=""), custom) == []
