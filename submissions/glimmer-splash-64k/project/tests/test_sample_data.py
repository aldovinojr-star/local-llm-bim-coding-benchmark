"""Integration tests against the shipped synthetic sample data."""

from __future__ import annotations

from bim_qaqc.parsers import load_elements
from bim_qaqc.validators import validate_elements
from tests.conftest import RULES_JSON, SAMPLE_CSV, SAMPLE_JSON


def _validate(path, file_config):
    return validate_elements(load_elements(path), file_config, source_file=str(path))


def test_sample_csv_summary(file_config):
    report = _validate(SAMPLE_CSV, file_config)
    assert report.total_elements == 12
    assert report.compliant_elements == 7
    assert report.non_compliant_elements == 5
    assert report.compliance_percentage == 58.33
    assert report.severity_counts == {"Critical": 3, "Warning": 2, "Info": 1}


def test_sample_csv_covers_each_violation_type(file_config):
    codes = {v.code for v in _validate(SAMPLE_CSV, file_config).violations}
    assert codes == {
        "MISSING_REQUIRED",
        "DUPLICATE_ELEMENT_ID",
        "DUPLICATE_ASSET_ID",
        "INVALID_FIRE_RATING",
        "INVALID_LEVEL",
        "GENERIC_MATERIAL",
    }


def test_sample_json_matches_csv_summary(file_config):
    csv_report = _validate(SAMPLE_CSV, file_config)
    json_report = _validate(SAMPLE_JSON, file_config)
    assert json_report.total_elements == csv_report.total_elements
    assert json_report.compliant_elements == csv_report.compliant_elements
    assert json_report.compliance_percentage == csv_report.compliance_percentage
    assert [v.code for v in json_report.violations] == [
        v.code for v in csv_report.violations
    ]


def test_sample_category_stats_include_all_categories(file_config):
    categories = {s.category for s in _validate(SAMPLE_CSV, file_config).category_stats}
    assert categories == {
        "Walls", "Doors", "Windows", "Floors", "Columns", "Beams", "Ducts", "Pipes",
    }
