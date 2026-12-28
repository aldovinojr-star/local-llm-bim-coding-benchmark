"""Tests for bim_qa.reporters."""

from __future__ import annotations

import csv
import json

from bim_qa.reporters import write_csv_report, write_json_report
from bim_qa.validators import validate_elements
from tests.conftest import make_config, make_record


def _report():
    return validate_elements(
        [make_record(), make_record(ElementID="E-2", AssetID="A-2", Level="L99")],
        make_config(),
    )


def test_json_report_contains_compliance_and_category_stats(tmp_path):
    path = tmp_path / "report.json"
    write_json_report(_report(), path)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["total_elements"] == 2
    assert data["compliant_elements"] == 1
    assert data["compliance_percentage"] == 50.0
    assert data["category_statistics"][0]["category"] == "Doors"
    assert data["violations"][0]["code"] == "invalid_level"


def test_json_report_empty_dataset_compliance_null(tmp_path):
    path = tmp_path / "empty.json"
    write_json_report(validate_elements([], make_config()), path)
    assert json.loads(path.read_text(encoding="utf-8"))["compliance_percentage"] is None


def test_csv_report_has_summary_category_and_violation_rows(tmp_path):
    path = tmp_path / "report.csv"
    write_csv_report(_report(), path)
    rows = list(csv.DictReader(path.read_text(encoding="utf-8").splitlines()))
    kinds = [r["record_type"] for r in rows]
    assert kinds.count("summary") == 1
    assert kinds.count("category") == 1
    assert kinds.count("violation") == 1
    summary = rows[0]
    assert summary["total"] == "2" and summary["compliant"] == "1"
    assert summary["compliance_percentage"] == "50.00"
    assert rows[2]["code"] == "invalid_level"


def test_csv_report_empty_dataset_percentage_is_empty(tmp_path):
    path = tmp_path / "empty.csv"
    write_csv_report(validate_elements([], make_config()), path)
    rows = list(csv.DictReader(path.read_text(encoding="utf-8").splitlines()))
    assert rows[0]["record_type"] == "summary"
    assert rows[0]["compliance_percentage"] == ""
    assert rows[0]["total"] == "0"


def test_reporters_create_parent_directories(tmp_path):
    path = tmp_path / "nested" / "deep" / "report.json"
    write_json_report(_report(), path)
    assert path.exists()
