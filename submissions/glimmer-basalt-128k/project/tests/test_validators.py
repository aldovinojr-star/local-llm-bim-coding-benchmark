"""Tests for bim_qa.validators (pure validation, no file I/O)."""

from __future__ import annotations

import pytest

from bim_qa.config import parse_config
from bim_qa.models import Severity
from bim_qa.validators import validate_elements
from tests.conftest import make_config, make_record


def codes(report) -> list[str]:
    return [v.code for v in report.violations]


def test_compliant_element_has_no_violations():
    report = validate_elements([make_record()], make_config())
    assert report.total_elements == 1
    assert report.compliant_elements == 1
    assert report.compliance_percentage == 100.0
    assert report.violations == []


def test_missing_required_fields_severity():
    report = validate_elements([make_record(ElementID="", Category="", Level="", Family="")], make_config())
    by_field = {v.field: v for v in report.violations if v.code.startswith("missing_")}
    assert by_field["ElementID"].severity is Severity.CRITICAL
    assert by_field["Category"].severity is Severity.CRITICAL
    assert by_field["Level"].severity is Severity.CRITICAL
    assert by_field["Family"].severity is Severity.WARNING
    assert report.compliant_elements == 0


def test_whitespace_only_and_null_values_are_missing():
    report = validate_elements(
        [make_record(Family="   ", Material=None, Type="null", AssetID="  ")],
        make_config(),
    )
    missing = {v.field for v in report.violations if v.code.startswith("missing_")}
    assert {"Family", "Material", "Type", "AssetID"} <= missing


def test_whitespace_trim_is_info_and_still_compliant():
    report = validate_elements([make_record(Level="  L01  ", Material=" Pine ")], make_config())
    assert report.compliant_elements == 1
    assert all(v.severity is Severity.INFO for v in report.violations)
    assert "whitespace_trimmed" in codes(report)


def test_numeric_level_coerced_to_l_form_and_info_only():
    report = validate_elements([make_record(Level=1, AssetID=123)], make_config())
    assert report.compliant_elements == 1
    assert "type_coerced" in codes(report)


def test_duplicate_element_id_flags_second_only():
    report = validate_elements(
        [make_record(), make_record(AssetID="A-002")], make_config()
    )
    assert codes(report).count("duplicate_element_id") == 1
    assert report.violations[0].severity is Severity.CRITICAL
    assert report.compliant_elements == 1


def test_duplicate_asset_id():
    report = validate_elements(
        [make_record(), make_record(ElementID="E-002")], make_config()
    )
    assert "duplicate_asset_id" in codes(report)
    assert report.compliant_elements == 1


def test_empty_ids_are_not_duplicates():
    report = validate_elements(
        [make_record(ElementID="", AssetID=""), make_record(ElementID="", AssetID="")],
        make_config(),
    )
    assert "duplicate_element_id" not in codes(report)
    assert "duplicate_asset_id" not in codes(report)


@pytest.mark.parametrize("rating", ["60 min", "EI 60", "EI60", "90", "45 min", "1 hr", "2 hrs", "NR", "R 120"])
def test_valid_fire_ratings(rating):
    report = validate_elements([make_record(FireRating=rating)], make_config())
    assert "invalid_fire_rating" not in codes(report), rating


@pytest.mark.parametrize("rating", ["fireproof", "999 min", "high", "60 days", "EI 999"])
def test_invalid_fire_ratings_are_critical(rating):
    report = validate_elements([make_record(FireRating=rating)], make_config())
    hit = [v for v in report.violations if v.code == "invalid_fire_rating"]
    assert hit and hit[0].severity is Severity.CRITICAL


def test_missing_fire_rating_critical_for_doors_warning_for_floors():
    doors = validate_elements([make_record(FireRating="")], make_config())
    floors = validate_elements(
        [make_record(Category="Floors", FireRating="")], make_config()
    )
    door_hit = [v for v in doors.violations if v.code == "missing_firerating"]
    floor_hit = [v for v in floors.violations if v.code == "missing_firerating"]
    assert door_hit[0].severity is Severity.CRITICAL
    assert floor_hit[0].severity is Severity.WARNING


def test_invalid_level_against_allowed_list():
    report = validate_elements([make_record(Level="L99")], make_config())
    hit = [v for v in report.violations if v.code == "invalid_level"]
    assert hit and hit[0].severity is Severity.CRITICAL


def test_level_pattern_fallback_when_no_allowed_levels():
    config = parse_config({
        "required_fields": ["ElementID", "Category", "Level"],
        "categories": {},
    })
    assert validate_elements([{"ElementID": "1", "Category": "X", "Level": "Level 3"}], config).violations == []
    assert "invalid_level" in codes(
        validate_elements([{"ElementID": "1", "Category": "X", "Level": "Attic"}], config)
    )


def test_unknown_category_is_warning():
    report = validate_elements([make_record(Category="Underwater Basket")], make_config())
    hit = [v for v in report.violations if v.code == "unknown_category"]
    assert hit and hit[0].severity is Severity.WARNING
    assert report.compliant_elements == 0


def test_category_lookup_is_case_insensitive():
    report = validate_elements([make_record(Category="doors", FireRating="")], make_config())
    hit = [v for v in report.violations if v.code == "missing_firerating"]
    assert hit and hit[0].severity is Severity.CRITICAL


def test_extra_field_is_info_only():
    report = validate_elements([make_record(Description="hello")], make_config())
    assert report.compliant_elements == 1
    assert "extra_field" in codes(report)


def test_key_aliases_are_canonicalised():
    record = {
        "element_id": "E-1", "category": "Doors", "family": "F", "type": "T",
        "level": "L01", "fire_rating": "60 min", "asset_id": "A-1", "material": "Pine",
    }
    assert validate_elements([record], make_config()).violations == []


def test_non_mapping_record_raises():
    with pytest.raises(TypeError):
        validate_elements([["not-a-mapping"]], make_config())


def test_empty_dataset_compliance_is_none():
    report = validate_elements([], make_config())
    assert report.total_elements == 0
    assert report.compliance_percentage is None
    assert report.category_statistics == []
    assert report.to_dict()["compliance_percentage"] is None


def test_compliance_percentage_and_category_statistics():
    records = [
        make_record(),
        make_record(ElementID="E-2", AssetID="A-2", Family=""),  # Warning
        make_record(ElementID="E-3", AssetID="A-3", Category="Walls", Level="L99"),  # Critical
        make_record(ElementID="E-4", AssetID="A-4", Category="Walls"),
    ]
    report = validate_elements(records, make_config())
    assert report.total_elements == 4
    assert report.compliant_elements == 2
    assert report.compliance_percentage == 50.0
    by_cat = {s.category: s for s in report.category_statistics}
    assert by_cat["Doors"].total == 2 and by_cat["Doors"].compliance_percentage == 50.0
    assert by_cat["Walls"].total == 2 and by_cat["Walls"].compliance_percentage == 50.0


def test_missing_category_grouped_as_unknown():
    report = validate_elements([make_record(Category="")], make_config())
    assert [s.category for s in report.category_statistics] == ["Unknown"]


def test_violation_counts_by_severity():
    report = validate_elements([make_record(Level="L99", Material="")], make_config())
    assert report.violation_counts_by_severity == {"Critical": 1, "Warning": 1, "Info": 0}
