"""End-to-end: parse sample files, validate with bundled config, report."""

from __future__ import annotations

import json
from pathlib import Path

from bim_qa.config import load_config
from bim_qa.parsers import load_input
from bim_qa.reporters import write_json_report
from bim_qa.validators import validate_elements

ROOT = Path(__file__).resolve().parents[1]


def test_sample_csv_pipeline_detects_expected_defects(tmp_path):
    report = validate_elements(
        load_input(ROOT / "data" / "sample_elements.csv"),
        load_config(ROOT / "config" / "default_rules.json"),
    )
    assert report.total_elements == 13
    codes = {v.code for v in report.violations}
    assert {"duplicate_element_id", "duplicate_asset_id", "invalid_fire_rating",
            "invalid_level", "missing_firerating", "missing_material"} <= codes
    assert report.compliant_elements < report.total_elements
    out = tmp_path / "pipeline.json"
    write_json_report(report, out)
    assert json.loads(out.read_text(encoding="utf-8"))["total_elements"] == 13


def test_sample_json_pipeline_coerces_numeric_level(tmp_path):
    report = validate_elements(
        load_input(ROOT / "data" / "sample_elements.json"),
        load_config(ROOT / "config" / "default_rules.json"),
    )
    assert report.total_elements == 6
    assert "type_coerced" in {v.code for v in report.violations}
    assert report.compliant_elements >= 1  # J-001 is clean
