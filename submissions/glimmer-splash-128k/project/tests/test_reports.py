"""Tests for JSON and CSV report generation."""

import csv
import json

from bim_qa.config import default_config
from bim_qa.models import calculate_compliance
from bim_qa.reports import write_csv_report, write_json_report
from bim_qa.validators import validate_elements

from tests.conftest import make_element


def _read_csv_sections(path):
    rows = list(csv.reader(path.open(encoding="utf-8", newline="")))
    return rows


def test_calculate_compliance_empty_is_none():
    assert calculate_compliance(0, 0) is None
    assert calculate_compliance(2, 3) == 66.67


def test_json_report_compliance_and_violations(tmp_path):
    result = validate_elements(
        [make_element(), make_element(ElementID="E-002", AssetID="AST-002", Level="L9")],
        default_config(),
    )
    out = write_json_report(result, tmp_path / "report.json")
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["total_elements"] == 2
    assert data["compliance_percentage"] == 50.0
    assert data["severity_counts"]["Warning"] == 1
    assert "Walls" in data["category_statistics"]
    assert data["violations"][0]["code"] == "INVALID_LEVEL"


def test_json_report_empty_dataset_compliance_null(tmp_path):
    result = validate_elements([], default_config())
    out = write_json_report(result, tmp_path / "report.json")
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["compliance_percentage"] is None
    assert data["total_elements"] == 0
    assert data["violations"] == []


def test_json_report_creates_parent_directories(tmp_path):
    result = validate_elements([], default_config())
    out = write_json_report(result, tmp_path / "nested" / "deep" / "report.json")
    assert out.exists()


def test_csv_report_sections_and_compliance(tmp_path):
    result = validate_elements(
        [make_element(), make_element(Level="L9")], default_config()
    )
    out = write_csv_report(result, tmp_path / "report.csv")
    rows = _read_csv_sections(out)
    text = "\n".join(",".join(row) for row in rows)
    assert "# Summary" in text
    assert "# CategoryStatistics" in text
    assert "# Violations" in text
    assert "CompliancePercentage,50.00" in text
    assert "INVALID_LEVEL" in text
    assert "Walls" in text


def test_csv_report_empty_dataset_compliance_is_empty_value(tmp_path):
    result = validate_elements([], default_config())
    out = write_csv_report(result, tmp_path / "report.csv")
    rows = _read_csv_sections(out)
    summary = {row[0]: row[1] for row in rows if len(row) == 2 and row[0] in (
        "TotalElements", "CompliancePercentage"
    )}
    assert summary["TotalElements"] == "0"
    assert summary["CompliancePercentage"] == ""
