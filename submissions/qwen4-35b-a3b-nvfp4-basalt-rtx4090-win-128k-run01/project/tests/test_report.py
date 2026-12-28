"""Tests for report generation (bim_qc.report)."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from bim_qc.engine import ValidationEngine
from bim_qc.models import Severity
from bim_qc.report import generate_reports


class TestJsonReport:
    def test_json_report_structure(self, engine, valid_element, tmp_path: Path) -> None:
        report = engine.validate([valid_element], input_files=["in.csv"])
        outputs = generate_reports(report, tmp_path / "out")
        payload = json.loads(outputs["json"].read_text(encoding="utf-8"))
        assert payload["input_files"] == ["in.csv"]
        assert payload["summary"]["total_elements"] == 1
        assert payload["summary"]["compliance_percent"] == 100.0
        assert "Wall" in payload["category_statistics"]
        assert payload["violations"] == []
        assert "generated_at" in payload

    def test_empty_dataset_json_compliance_is_null(self, engine, tmp_path: Path) -> None:
        report = engine.validate([])
        outputs = generate_reports(report, tmp_path / "out")
        payload = json.loads(outputs["json"].read_text(encoding="utf-8"))
        assert payload["summary"]["compliance_percent"] is None
        assert payload["summary"]["total_elements"] == 0

    def test_json_violations_serialized(self, engine, valid_element, tmp_path: Path) -> None:
        report = engine.validate([dict(valid_element, Level="Level 99")])
        outputs = generate_reports(report, tmp_path / "out")
        payload = json.loads(outputs["json"].read_text(encoding="utf-8"))
        assert len(payload["violations"]) == 1
        v = payload["violations"][0]
        assert v["rule_id"] == "LEVEL-INVALID"
        assert v["severity"] == "Critical"
        assert v["element_id"] == "W-001"


class TestViolationsCsv:
    def test_violations_csv_rows(self, engine, valid_element, tmp_path: Path) -> None:
        report = engine.validate(
            [dict(valid_element, Level="Level 99"), dict(valid_element, ElementID="W-001")]
        )
        outputs = generate_reports(report, tmp_path / "out")
        with outputs["violations_csv"].open(encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        rule_ids = {r["RuleID"] for r in rows}
        assert "LEVEL-INVALID" in rule_ids
        assert "DUP-ELEMENT" in rule_ids
        assert all({"RuleID", "Severity", "ElementID", "Category", "Message"} <= set(r) for r in rows)

    def test_violations_csv_header_only_when_clean(
        self, engine, valid_element, tmp_path: Path
    ) -> None:
        report = engine.validate([valid_element])
        outputs = generate_reports(report, tmp_path / "out")
        text = outputs["violations_csv"].read_text(encoding="utf-8")
        assert text.strip() == "RuleID,Severity,ElementID,Category,Message"


class TestSummaryCsv:
    def test_summary_csv_category_and_total_rows(
        self, engine, valid_element, tmp_path: Path
    ) -> None:
        door = dict(valid_element, ElementID="D-1", AssetID="A-2", Category="Door")
        report = engine.validate([valid_element, door])
        outputs = generate_reports(report, tmp_path / "out")
        with outputs["summary_csv"].open(encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        categories = [r["Category"] for r in rows]
        assert categories == ["Door", "Wall", "TOTAL"]
        total_row = rows[-1]
        assert total_row["TotalElements"] == "2"
        assert total_row["CompliancePercent"] == "100.0"

    def test_empty_dataset_summary_csv_compliance_cell_empty(
        self, engine, tmp_path: Path
    ) -> None:
        report = engine.validate([])
        outputs = generate_reports(report, tmp_path / "out")
        with outputs["summary_csv"].open(encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        # Exactly one TOTAL row, with an empty compliance cell (not 0).
        assert len(rows) == 1
        assert rows[0]["Category"] == "TOTAL"
        assert rows[0]["TotalElements"] == "0"
        assert rows[0]["CompliancePercent"] == ""

    def test_compliance_rounding(self, engine, valid_element, tmp_path: Path) -> None:
        # 1 of 3 compliant -> 33.33
        elements = [
            valid_element,
            dict(valid_element, ElementID="W-2", AssetID="A-2", Level="Bad"),
            dict(valid_element, ElementID="W-3", AssetID="A-3", Level="Bad"),
        ]
        report = engine.validate(elements)
        outputs = generate_reports(report, tmp_path / "out")
        payload = json.loads(outputs["json"].read_text(encoding="utf-8"))
        assert payload["summary"]["compliance_percent"] == 33.33
