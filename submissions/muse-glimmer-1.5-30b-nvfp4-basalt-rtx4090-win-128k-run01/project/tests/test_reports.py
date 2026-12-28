"""Report generation tests (JSON + CSV)."""

from __future__ import annotations

import csv
import io
import json

from conftest import make_element

from bim_qa.reports import build_report, generate_reports, write_csv_report, write_json_report
from bim_qa.validator import validate_elements


def _mixed_result(sample_config):
    return validate_elements(
        [make_element(row=2),
         make_element(row=3, element_id="EL-002", asset_id="AST-002", level="BAD")],
        sample_config,
    )


def test_json_report_structure_and_compliance(sample_config):
    report = build_report(_mixed_result(sample_config), input_file="in.csv")
    assert report["summary"]["total_elements"] == 2
    assert report["summary"]["compliance_percentage"] == 50.0
    assert report["summary"]["violations_by_severity"]["Warning"] == 1
    assert report["category_statistics"][0]["category"] == "Walls"
    assert report["violations"][0]["rule"] == "INVALID_LEVEL"
    assert report["input_file"] == "in.csv"


def test_json_report_empty_dataset_compliance_null(sample_config):
    report = build_report(validate_elements([], sample_config))
    assert report["summary"]["compliance_percentage"] is None
    assert report["category_statistics"] == []
    assert report["violations"] == []


def test_write_json_report_round_trip(tmp_path, sample_config):
    path = write_json_report(tmp_path / "r.json", build_report(_mixed_result(sample_config)))
    loaded = json.loads(path.read_text(encoding="utf-8"))
    assert loaded["summary"]["total_elements"] == 2


def test_csv_report_total_row_and_violation_section(tmp_path, sample_config):
    path = write_csv_report(tmp_path / "r.csv", _mixed_result(sample_config))
    rows = list(csv.reader(io.StringIO(path.read_text(encoding="utf-8"))))
    total_row = next(r for r in rows if r and r[0] == "TOTAL")
    assert total_row == ["TOTAL", "2", "1", "1", "50.0", "1"]
    violation_header = rows.index(
        ["element_id", "row", "category", "field", "severity", "rule", "message"]
    )
    assert rows[violation_header + 1][5] == "INVALID_LEVEL"


def test_csv_report_empty_dataset_compliance_is_empty_value(tmp_path, sample_config):
    path = write_csv_report(tmp_path / "r.csv", validate_elements([], sample_config))
    rows = list(csv.reader(io.StringIO(path.read_text(encoding="utf-8"))))
    total_row = next(r for r in rows if r and r[0] == "TOTAL")
    assert total_row[1] == "0"
    assert total_row[4] == ""  # empty compliance value, not 0 or null


def test_generate_reports_both_formats(tmp_path, sample_config):
    written = generate_reports(
        _mixed_result(sample_config), output_dir=tmp_path, prefix="rep", formats=("csv", "json")
    )
    assert written["json"].is_file()
    assert written["csv"].is_file()


def test_generate_reports_rejects_unknown_format(tmp_path, sample_config):
    try:
        generate_reports(_mixed_result(sample_config), output_dir=tmp_path, formats=("xml",))
    except ValueError:
        pass
    else:  # pragma: no cover
        raise AssertionError("expected ValueError for unknown format")
