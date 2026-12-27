"""End-to-end tests for the CLI (bim_qc.cli) and the shipped sample data."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from bim_qc.cli import (
    EXIT_FATAL,
    EXIT_INFO_ONLY,
    EXIT_OK,
    EXIT_VIOLATIONS,
    main,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = PROJECT_ROOT / "config" / "rules.json"
SAMPLE_CSV = PROJECT_ROOT / "data" / "sample_elements.csv"
SAMPLE_JSON = PROJECT_ROOT / "data" / "sample_elements.json"
EMPTY_JSON = PROJECT_ROOT / "data" / "empty_elements.json"


def _run(*args: str) -> int:
    return main(list(args))


class TestExitCodes:
    def test_clean_data_returns_exit_ok(self, tmp_path: Path) -> None:
        data = tmp_path / "clean.csv"
        data.write_text(
            "ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\n"
            "W-1,Wall,Basic Wall,Generic 200,Level 1,2h,AST-1,Concrete\n",
            encoding="utf-8",
        )
        code = _run(str(data), "--config", str(DEFAULT_CONFIG), "-o", str(tmp_path / "out"))
        assert code == EXIT_OK
        payload = json.loads((tmp_path / "out" / "report.json").read_text(encoding="utf-8"))
        assert payload["summary"]["compliance_percent"] == 100.0

    def test_violations_return_exit_2(self, tmp_path: Path) -> None:
        data = tmp_path / "bad.csv"
        data.write_text(
            "ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\n"
            "W-1,Wall,Basic Wall,Generic 200,Level 99,2h,AST-1,Concrete\n",
            encoding="utf-8",
        )
        code = _run(str(data), "--config", str(DEFAULT_CONFIG), "-o", str(tmp_path / "out"))
        assert code == EXIT_VIOLATIONS

    def test_info_only_returns_exit_3(self, tmp_path: Path) -> None:
        data = tmp_path / "info.csv"
        data.write_text(
            "ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\n"
            "W-1,RobotFamily,X,Y,Level 1,2h,AST-1,Concrete\n",
            encoding="utf-8",
        )
        code = _run(str(data), "--config", str(DEFAULT_CONFIG), "-o", str(tmp_path / "out"))
        assert code == EXIT_INFO_ONLY

    def test_missing_input_file_returns_fatal(self, tmp_path: Path) -> None:
        code = _run(
            str(tmp_path / "ghost.csv"),
            "--config",
            str(DEFAULT_CONFIG),
            "-o",
            str(tmp_path / "out"),
        )
        assert code == EXIT_FATAL

    def test_invalid_config_returns_fatal(self, tmp_path: Path) -> None:
        data = tmp_path / "ok.csv"
        data.write_text("ElementID\nW-1\n", encoding="utf-8")
        code = _run(
            str(data),
            "--config",
            str(tmp_path / "no_rules.json"),
            "-o",
            str(tmp_path / "out"),
        )
        assert code == EXIT_FATAL

    def test_malformed_json_returns_fatal(self, tmp_path: Path) -> None:
        data = tmp_path / "broken.json"
        data.write_text("{oops", encoding="utf-8")
        code = _run(
            str(data),
            "--config",
            str(DEFAULT_CONFIG),
            "-o",
            str(tmp_path / "out"),
        )
        assert code == EXIT_FATAL


class TestSampleData:
    def test_sample_csv_produces_expected_finding_mix(self, tmp_path: Path) -> None:
        code = _run(str(SAMPLE_CSV), "--config", str(DEFAULT_CONFIG), "-o", str(tmp_path / "out"))
        assert code == EXIT_VIOLATIONS
        payload = json.loads((tmp_path / "out" / "report.json").read_text(encoding="utf-8"))
        summary = payload["summary"]
        assert summary["total_elements"] == 13
        rule_ids = {v["rule_id"] for v in payload["violations"]}
        assert {"DUP-ELEMENT", "DUP-ASSET", "LEVEL-INVALID", "REQ-MISSING"} <= rule_ids
        # 14 rows, 3 with only-info findings should still be non-compliant if
        # they carry other issues; at minimum compliance must be < 100.
        assert summary["compliance_percent"] < 100.0

    def test_sample_json_handles_type_inconsistencies(self, tmp_path: Path) -> None:
        code = _run(str(SAMPLE_JSON), "--config", str(DEFAULT_CONFIG), "-o", str(tmp_path / "out"))
        assert code == EXIT_VIOLATIONS
        payload = json.loads((tmp_path / "out" / "report.json").read_text(encoding="utf-8"))
        rule_ids = {v["rule_id"] for v in payload["violations"]}
        assert "TYPE-INVALID" in rule_ids
        assert "LEVEL-INVALID" in rule_ids
        assert "FIRE-INVALID" in rule_ids
        assert payload["summary"]["total_elements"] == 5

    def test_empty_dataset_reports_null_compliance(self, tmp_path: Path) -> None:
        code = _run(str(EMPTY_JSON), "--config", str(DEFAULT_CONFIG), "-o", str(tmp_path / "out"))
        assert code == EXIT_OK
        payload = json.loads((tmp_path / "out" / "report.json").read_text(encoding="utf-8"))
        assert payload["summary"]["compliance_percent"] is None
        with (tmp_path / "out" / "summary.csv").open(encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        assert len(rows) == 1
        assert rows[0]["CompliancePercent"] == ""  # empty value in CSV

    def test_multiple_inputs_are_merged(self, tmp_path: Path) -> None:
        code = _run(
            str(SAMPLE_CSV),
            str(EMPTY_JSON),
            "--config",
            str(DEFAULT_CONFIG),
            "-o",
            str(tmp_path / "out"),
        )
        payload = json.loads((tmp_path / "out" / "report.json").read_text(encoding="utf-8"))
        assert payload["summary"]["total_elements"] == 13
        assert len(payload["input_files"]) == 2


class TestCliParsing:
    def test_parser_requires_inputs(self) -> None:
        with pytest.raises(SystemExit):
            main([])

    def test_verbose_flag_accepted(self, tmp_path: Path) -> None:
        data = tmp_path / "ok.csv"
        data.write_text("ElementID\n", encoding="utf-8")
        code = _run(str(data), "-v", "--config", str(DEFAULT_CONFIG), "-o", str(tmp_path / "out"))
        assert code in (EXIT_OK, EXIT_VIOLATIONS)
