"""End-to-end tests: sample datasets through engine and reports."""

from __future__ import annotations

import json

from bim_qaqc.cli import EXIT_NON_COMPLIANT, main
from bim_qaqc.report import build_report, write_csv_report, write_json_report
from conftest import DEFAULT_RULES, SAMPLE_CSV, SAMPLE_JSON


class TestSampleCsvPipeline:
    """The synthetic CSV sample has documented, deterministic defects."""

    def test_element_count(self, sample_csv_elements):
        assert len(sample_csv_elements) == 16

    def test_violation_counts(self, sample_csv_elements, engine):
        violations = engine.validate(sample_csv_elements)
        assert len(violations) == 13
        assert sum(1 for v in violations if v.severity.value == "Critical") == 7
        assert sum(1 for v in violations if v.severity.value == "Warning") == 4
        assert sum(1 for v in violations if v.severity.value == "Info") == 2

    def test_compliance_percentage(self, sample_csv_elements, engine):
        summary = build_report(sample_csv_elements, engine.validate(sample_csv_elements))
        # 8 of 16 elements carry no Critical/Warning finding.
        assert summary.compliant_elements == 8
        assert summary.compliance_percent == 50.0

    def test_category_statistics(self, sample_csv_elements, engine):
        summary = build_report(sample_csv_elements, engine.validate(sample_csv_elements))
        stats = {c.category: c for c in summary.categories}
        assert stats["Door"].total_elements == 5
        assert stats["Door"].compliant_elements == 2
        assert stats["Beam"].compliance_percent == 100.0  # Info-only violation
        assert stats["Column"].compliance_percent == 0.0


class TestSampleJsonPipeline:
    """The synthetic JSON sample exercises nulls and numeric coercion."""

    def test_normalisation(self, sample_json_elements):
        # null Level -> missing; numeric FireRating/PowerRating -> strings.
        assert sample_json_elements[1].is_missing("Level")
        assert sample_json_elements[1].get("FireRating") == "2"
        assert sample_json_elements[3].get("PowerRating") == "15.5"

    def test_violation_counts(self, sample_json_elements, engine):
        violations = engine.validate(sample_json_elements)
        assert len(violations) == 6
        assert sum(1 for v in violations if v.severity.value == "Critical") == 4
        assert sum(1 for v in violations if v.severity.value == "Info") == 2

    def test_compliance_percentage(self, sample_json_elements, engine):
        summary = build_report(sample_json_elements, engine.validate(sample_json_elements))
        # 5 of 8 elements are compliant.
        assert summary.compliance_percent == 62.5


class TestCliEndToEnd:
    def test_cli_processes_both_samples(self, tmp_path):
        for sample in (SAMPLE_CSV, SAMPLE_JSON):
            code = main(
                [
                    str(sample),
                    "--rules",
                    str(DEFAULT_RULES),
                    "--report-json",
                    str(tmp_path / f"{sample.stem}.json"),
                    "--report-csv",
                    str(tmp_path / f"{sample.stem}.csv"),
                ]
            )
            assert code == EXIT_NON_COMPLIANT
            payload = json.loads((tmp_path / f"{sample.stem}.json").read_text("utf-8"))
            assert payload["summary"]["total_elements"] > 0
            assert (tmp_path / f"{sample.stem}.csv").is_file()

    def test_reports_can_be_generated_for_clean_data(self, tmp_path, engine, rules_config):
        # Empty dataset -> null compliance in JSON, empty cell in CSV.
        summary = build_report([], [], input_file="empty.csv")
        json_path = write_json_report(summary, tmp_path / "empty.json")
        csv_path = write_csv_report(summary, tmp_path / "empty.csv")
        payload = json.loads(json_path.read_text("utf-8"))
        assert payload["summary"]["compliance_percent"] is None
        assert "compliance_percent,\n" in csv_path.read_text("utf-8")
