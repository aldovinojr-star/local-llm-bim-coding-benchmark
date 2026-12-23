"""Tests for the pure validation engine (no file I/O)."""

from bim_qa import Severity, Validator
from tests.conftest import make_element


def rules(result, element_index=0):
    return {v.rule for v in result.element_results[element_index].violations}


def test_compliant_element_has_no_violations(config):
    result = Validator(config).validate([make_element()])
    assert result.element_results[0].compliant
    assert result.violations == []
    assert result.compliance_percentage == 100.0


def test_empty_dataset_compliance_is_none(config):
    result = Validator(config).validate([])
    assert result.total_elements == 0
    assert result.compliance_percentage is None
    assert result.category_statistics == {}


def test_missing_element_id_is_critical(config):
    result = Validator(config).validate([make_element(ElementID=None)])
    assert result.element_results[0].violations[0].severity == Severity.CRITICAL
    assert "missing_required" in rules(result)
    assert not result.element_results[0].compliant


def test_missing_material_is_warning(config):
    result = Validator(config).validate([make_element(Material=None)])
    assert result.count_by_severity(Severity.WARNING) == 1
    assert not result.element_results[0].compliant


def test_duplicate_element_id_critical_only_on_second(config):
    result = Validator(config).validate([make_element(), make_element()])
    assert result.element_results[0].compliant
    assert not result.element_results[1].compliant
    assert "duplicate_element_id" in rules(result, 1)
    assert result.count_by_severity(Severity.CRITICAL) == 1


def test_duplicate_asset_id_is_warning(config):
    second = make_element(ElementID="E-2")  # same AssetID A-1
    result = Validator(config).validate([make_element(), second])
    assert "duplicate_asset_id" in rules(result, 1)
    assert result.count_by_severity(Severity.CRITICAL) == 0


def test_missing_ids_not_counted_as_duplicates(config):
    result = Validator(config).validate([make_element(ElementID=None), make_element(ElementID=None)])
    assert "duplicate_element_id" not in rules(result, 1)


def test_invalid_fire_rating_critical(config):
    result = Validator(config).validate([make_element(FireRating="45 min")])
    assert "invalid_fire_rating" in rules(result)
    assert result.count_by_severity(Severity.CRITICAL) == 1


def test_fire_rating_alias_forms_accepted_as_info_only(config):
    result = Validator(config).validate([make_element(FireRating="1 hr")])
    assert result.element_results[0].compliant  # Info only
    assert result.count_by_severity(Severity.INFO) == 1


def test_missing_fire_rating_critical_for_fire_rated_category(config):
    result = Validator(config).validate([make_element(FireRating=None)])
    assert result.count_by_severity(Severity.CRITICAL) == 1
    assert result.count_by_severity(Severity.WARNING) == 0  # reported once


def test_missing_fire_rating_warning_for_non_fire_category(config):
    element = make_element(
        Category="Windows", FireRating=None, Material="Aluminium"
    )
    result = Validator(config).validate([element])
    assert result.count_by_severity(Severity.CRITICAL) == 0
    assert result.count_by_severity(Severity.WARNING) == 1


def test_invalid_level_warning_and_case_info(config):
    invalid = Validator(config).validate([make_element(Level="L99")])
    assert "invalid_level" in rules(invalid)
    assert invalid.count_by_severity(Severity.WARNING) == 1

    lower = Validator(config).validate([make_element(Level="l1")])
    assert lower.element_results[0].compliant  # Info only
    assert lower.count_by_severity(Severity.INFO) == 1


def test_unknown_category_warning(config):
    result = Validator(config).validate([make_element(Category="Roof Access")])
    assert "unknown_category" in rules(result)
    assert result.count_by_severity(Severity.WARNING) == 1


def test_material_not_allowed_for_category(config):
    result = Validator(config).validate([make_element(Material="Plastic")])
    assert "material_not_allowed" in rules(result)


def test_invalid_type_flagged(config):
    result = Validator(config).validate([make_element(Material=True)])
    assert "invalid_type" in rules(result)


def test_compliance_percentage_and_category_stats(config):
    elements = [
        make_element(),
        make_element(ElementID="E-2", AssetID="A-2", Level="L99"),  # Warning
        make_element(ElementID="E-3", AssetID="A-3", Category="Windows", Material="Aluminium"),
    ]
    result = Validator(config).validate(elements)
    assert result.total_elements == 3
    assert result.compliant_elements == 2
    assert result.compliance_percentage == 66.67
    walls = result.category_statistics["Walls"]
    assert walls.total == 2 and walls.compliant == 1 and walls.compliance_percentage == 50.0
    assert result.category_statistics["Windows"].compliance_percentage == 100.0


def test_missing_category_buckets_as_unknown(config):
    result = Validator(config).validate([make_element(Category=None)])
    assert "Unknown" in result.category_statistics
