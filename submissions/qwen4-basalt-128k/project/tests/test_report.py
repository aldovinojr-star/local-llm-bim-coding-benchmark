"""Tests for compliance statistics and CSV/JSON report generation."""

from __future__ import annotations

import csv
import io
import json

import pytest

from bim_qaqc.models import Severity, Violation
from bim_qaqc.report import (
    ReportError,
    build_report,
    summary_to_dict,
    write_csv_report,
    write_json_report,
)
from conftest import make_element


def _violation(index: int, severity: Severity, rule: str = "test_rule") -> Violation:
    return Violation(
        rule_id=rule,
        severity=severity,
        message=f"test violation {index}",
        element_id=f"ELEM-{index}",
        category="Door",
        source_index=index,
    )


class TestComplianceCalculation:
    def test_compliance_percent_with_rounding(self):
        elements = [make_element(0), make_element(1), make_element(2)]
        violations = [_violation(0, Severity.CRITICAL)]
        summary = build_report(elements, violations)
        assert summary.total_elements == 3
        assert summary.compliant_elements == 2
        assert summary.compliance_percent == pytest.approx(66.67)

    def test_info_violations_do_not_affect_compliance(self):
        elements = [make_element(0)]
        violations = [_violation(0, Severity.INFO)]
        summary = build_report(elements, violations)
        assert summary.compliance_percent == 100.0
        assert summary.non_compliant_elements == 0

    def test_warning_violations_block_compliance(self):
        elements = [make_element(0)]
        violations = [_violation(0, Severity.WARNING)]
        summary = build_report(elements, violations)
        assert summary.compliance_percent == 0.0

    def test_empty_dataset_compliance_is_none(self):
        summary = build_report([], [])
        assert summary.total_elements == 0
        assert summary.compliance_percent is None
        assert summary.categories == ()

    def test_category_statistics(self):
        elements = [
            make_element(0, Category="Door"),
            make_element(1, Category="Door"),
            make_element(2, Category="Wall"),
        ]
        violations = [_violation(0, Severity.CRITICAL)]
        summary = build_report(elements, violations)
        stats = {c.category: c for c in summary.categories}
        assert stats["Door"].total_elements == 2
        assert stats["Door"].compliant_elements == 1
        assert stats["Door"].compliance_percent == 50.0
        assert stats["Wall"].compliance_percent == 100.0


class TestJsonReport:
    def test_json_report_structure(self):
        elements = [make_element(0), make_element(1, Category="Wall")]
        violations = [_violation(0, Severity.CRITICAL)]
        summary = build_report(elements, violations, input_file="x.csv")
        payload = summary_to_dict(summary)
        assert payload["summary"]["total_elements"] == 2
        assert payload["summary"]["violations"]["Critical"] == 1
        assert payload["summary"]["violations"]["Total"] == 1
        assert len(payload["category_statistics"]) == 2
        assert len(payload["violations"]) == 1

    def test_empty_dataset_renders_null_percent(self, tmp_path):
        summary = build_report([], [])
        path = write_json_report(summary, tmp_path / "report.json")
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert payload["summary"]["compliance_percent"] is None

    def test_json_report_is_written_to_disk(self, tmp_path):
        summary = build_report([make_element()], [])
        path = write_json_report(summary, tmp_path / "report.json")
        assert path.is_file()

    def test_unwritable_target_raises_report_error(self, tmp_path):
        summary = build_report([], [])
        with pytest.raises(ReportError):
            write_json_report(summary, tmp_path / "missing-dir" / "r.json")


class TestCsvReport:
    def _read(self, summary, tmp_path) -> str:
        path = write_csv_report(summary, tmp_path / "report.csv")
        return path.read_text(encoding="utf-8")

    def test_csv_contains_all_sections(self, tmp_path):
        elements = [make_element(0), make_element(1, Category="Wall")]
        violations = [_violation(0, Severity.CRITICAL)]
        text = self._read(build_report(elements, violations), tmp_path)
        assert "SUMMARY" in text
        assert "CATEGORY_STATISTICS" in text
        assert "VIOLATIONS" in text

    def test_csv_violation_rows(self, tmp_path):
        elements = [make_element(0), make_element(1)]
        violations = [
            _violation(0, Severity.CRITICAL, "duplicate_element_id"),
            _violation(1, Severity.INFO, "unknown_category"),
        ]
        text = self._read(build_report(elements, violations), tmp_path)
        rows = list(csv.reader(io.StringIO(text)))
        violation_rows = [r for r in rows if r and r[0] == "element_index"]
        assert len(violation_rows) == 1  # header only
        data_rows = [
            r
            for r in rows
            if len(r) > 3 and r[3] in {"duplicate_element_id", "unknown_category"}
        ]
        assert len(data_rows) == 2

    def test_empty_dataset_renders_empty_percent_cell(self, tmp_path):
        text = self._read(build_report([], []), tmp_path)
        assert "compliance_percent,\n" in text
