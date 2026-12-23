"""Tests for CSV and JSON report generation."""

from __future__ import annotations

import csv
import json

from bim_qaqc.reports import write_csv_report, write_json_report
from bim_qaqc.validators import validate_elements
from tests.conftest import make_element


def _report(config, elements):
    return validate_elements(elements, config, source_file="input.csv")


def _parse_sections(text):
    return [section for section in text.strip().split("\n\n") if section.strip()]


def test_json_report_round_trip(config, tmp_path):
    report = _report(config, [make_element(), make_element(element_id="E-2", asset_id="A-002", level="L9", source_index=1)])
    path = write_json_report(report, tmp_path / "report.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["total_elements"] == 2
    assert data["compliant_elements"] == 1
    assert data["compliance_percentage"] == 50.0
    assert data["severity_counts"] == {"Critical": 0, "Warning": 1, "Info": 0}
    assert data["category_stats"][0]["category"] == "Walls"
    assert data["violations"][0]["code"] == "INVALID_LEVEL"


def test_json_report_empty_dataset_compliance_is_null(config, tmp_path):
    path = write_json_report(_report(config, []), tmp_path / "empty.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["compliance_percentage"] is None
    assert data["total_elements"] == 0


def test_csv_report_has_summary_category_and_violation_sections(config, tmp_path):
    report = _report(config, [make_element(), make_element(element_id="E-2", asset_id="A-002", level="L9", source_index=1)])
    path = write_csv_report(report, tmp_path / "report.csv")
    sections = _parse_sections(path.read_text(encoding="utf-8"))
    assert len(sections) == 3

    summary = {row["metric"]: row["value"] for row in csv.DictReader(sections[0].splitlines())}
    assert summary["total_elements"] == "2"
    assert summary["compliance_percentage"] == "50.00"
    assert summary["warning_count"] == "1"

    categories = list(csv.DictReader(sections[1].splitlines()))
    assert categories[0]["category"] == "Walls"
    assert categories[0]["compliance_percentage"] == "50.00"

    violations = list(csv.DictReader(sections[2].splitlines()))
    assert violations[0]["code"] == "INVALID_LEVEL"
    assert violations[0]["severity"] == "Warning"


def test_csv_report_empty_dataset_percentage_is_blank(config, tmp_path):
    path = write_csv_report(_report(config, []), tmp_path / "empty.csv")
    sections = _parse_sections(path.read_text(encoding="utf-8"))
    summary = {row["metric"]: row["value"] for row in csv.DictReader(sections[0].splitlines())}
    assert summary["compliance_percentage"] == ""
    assert sections[1].splitlines() == [
        "category,total_elements,compliant_elements,non_compliant_elements,compliance_percentage,critical_count,warning_count,info_count"
    ]
    assert len(sections[2].splitlines()) == 1  # header only, no violations


def test_csv_report_creates_file_and_returns_path(config, tmp_path):
    path = write_csv_report(_report(config, [make_element()]), tmp_path / "r.csv")
    assert path.exists() and path.name == "r.csv"
