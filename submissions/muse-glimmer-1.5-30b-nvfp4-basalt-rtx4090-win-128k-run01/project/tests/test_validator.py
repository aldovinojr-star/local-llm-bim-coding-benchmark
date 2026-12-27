"""Validator tests: rules, severities, duplicates, compliance maths."""

from __future__ import annotations

from conftest import make_element

from bim_qa.models import Severity
from bim_qa.validator import calculate_compliance, validate_elements


def _rules(result, rule=None):
    return [v for v in result.violations if rule is None or v.rule == rule]


def test_compliant_element_has_no_violations(sample_config):
    result = validate_elements([make_element()], sample_config)
    assert result.summary.compliance_percentage == 100.0
    assert result.summary.total_elements == 1
    assert result.violations == ()


def test_missing_required_field_is_critical(sample_config):
    result = validate_elements([make_element(material=None)], sample_config)
    assert [v.rule for v in result.violations] == ["MISSING_REQUIRED_FIELD"]
    assert result.violations[0].severity is Severity.CRITICAL
    assert result.element_results[0].compliant is False


def test_all_missing_fields_report_each_field(sample_config):
    result = validate_elements([make_element(
        element_id=None, category=None, family=None, type=None,
        level=None, fire_rating=None, asset_id=None, material=None,
    )], sample_config)
    assert len(_rules(result, "MISSING_REQUIRED_FIELD")) == 8


def test_whitespace_only_value_treated_as_missing(sample_config):
    result = validate_elements([make_element(level="   ")], sample_config)
    assert any(v.rule == "MISSING_REQUIRED_FIELD" and v.field == "Level"
               for v in result.violations)


def test_duplicate_element_id_flags_only_second_occurrence(sample_config):
    result = validate_elements(
        [make_element(row=2), make_element(row=3, asset_id="AST-002")], sample_config
    )
    duplicates = _rules(result, "DUPLICATE_ELEMENT_ID")
    assert len(duplicates) == 1
    assert duplicates[0].row == 3
    assert duplicates[0].severity is Severity.CRITICAL
    assert result.element_results[0].compliant is True
    assert result.element_results[1].compliant is False


def test_duplicate_asset_id_is_critical(sample_config):
    result = validate_elements(
        [make_element(row=2), make_element(row=3, element_id="EL-002")], sample_config
    )
    duplicates = _rules(result, "DUPLICATE_ASSET_ID")
    assert len(duplicates) == 1
    assert duplicates[0].severity is Severity.CRITICAL


def test_invalid_fire_rating_is_critical(sample_config):
    result = validate_elements([make_element(fire_rating="999")], sample_config)
    assert _rules(result, "INVALID_FIRE_RATING")[0].severity is Severity.CRITICAL


def test_category_specific_fire_rating_rejected(sample_config):
    # 30 is globally valid, but Walls only allow 0/60/90/120/180.
    result = validate_elements([make_element(fire_rating="30")], sample_config)
    assert len(_rules(result, "INVALID_FIRE_RATING")) == 1


def test_category_specific_fire_rating_allowed(sample_config):
    # 30 is valid for Doors, even though Walls forbid it.
    result = validate_elements(
        [make_element(category="Doors", fire_rating="30")], sample_config
    )
    assert result.violations == ()


def test_invalid_level_is_warning(sample_config):
    result = validate_elements([make_element(level="Penthouse")], sample_config)
    violations = _rules(result, "INVALID_LEVEL")
    assert len(violations) == 1
    assert violations[0].severity is Severity.WARNING
    assert result.element_results[0].compliant is False


def test_unknown_category_is_warning(sample_config):
    result = validate_elements([make_element(category="Ceilings")], sample_config)
    violations = _rules(result, "UNKNOWN_CATEGORY")
    assert len(violations) == 1
    assert violations[0].severity is Severity.WARNING


def test_info_violation_does_not_affect_compliance(sample_config):
    result = validate_elements([make_element(material="Generic")], sample_config)
    assert len(_rules(result, "GENERIC_MATERIAL")) == 1
    assert result.violations[0].severity is Severity.INFO
    assert result.element_results[0].compliant is True
    assert result.summary.compliance_percentage == 100.0


def test_compliance_percentage_mixed_dataset(sample_config):
    result = validate_elements(
        [make_element(row=2),
         make_element(row=3, element_id="EL-002", asset_id="AST-002", level="BAD"),
         make_element(row=4, element_id="EL-003", asset_id="AST-003")],
        sample_config,
    )
    assert result.summary.compliance_percentage == 66.67
    assert result.summary.non_compliant_elements == 1


def test_empty_dataset_compliance_is_none(sample_config):
    result = validate_elements([], sample_config)
    assert result.summary.total_elements == 0
    assert result.summary.compliance_percentage is None
    assert result.category_statistics == ()


def test_category_statistics(sample_config):
    result = validate_elements(
        [make_element(row=2),
         make_element(row=3, element_id="EL-002", asset_id="AST-002", fire_rating="999"),
         make_element(row=4, element_id="EL-003", asset_id="AST-003", category="Doors", fire_rating="30")],
        sample_config,
    )
    by_category = {s.category: s for s in result.category_statistics}
    assert by_category["Walls"].total_elements == 2
    assert by_category["Walls"].compliance_percentage == 50.0
    assert by_category["Doors"].compliance_percentage == 100.0


def test_calculate_compliance_helper():
    assert calculate_compliance(3, 4) == 75.0
    assert calculate_compliance(0, 0) is None
    assert calculate_compliance(1, 3) == 33.33


def test_violations_by_severity_counts(sample_config):
    result = validate_elements(
        [make_element(material="Generic", level="BAD")], sample_config
    )
    assert result.summary.violations_by_severity == {
        "Critical": 0, "Warning": 1, "Info": 1,
    }
