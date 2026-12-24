"""Tests for the argparse command-line interface and exit codes."""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

from bim_qaqc.cli import (
    EXIT_DATA_ERROR,
    EXIT_NON_COMPLIANT,
    EXIT_OK,
    EXIT_USAGE_ERROR,
    main,
)
from conftest import DEFAULT_RULES, PROJECT_ROOT, SAMPLE_CSV

CLEAN_CSV = (
    "ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\n"
    "DOR-00001,Door,Single-Leaf,D-01,L01,90MIN,AST-000001,Steel\n"
    "WAL-00001,Wall,Core Wall,CW-1,L01,2HR,AST-000002,Concrete\n"
)

INFO_ONLY_CSV = (
    "ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\n"
    "BEA-00001,Beam,Steel Beam,B-01,L01,2HR,AST-000001,Steel\n"
)


@pytest.fixture
def clean_csv(tmp_path):
    path = tmp_path / "clean.csv"
    path.write_text(CLEAN_CSV, encoding="utf-8")
    return path


def _run(argv) -> int:
    return main([str(a) for a in argv])


class TestExitCodes:
    def test_compliant_dataset_exits_zero(self, clean_csv, tmp_path):
        code = _run(
            [
                clean_csv,
                "--rules",
                DEFAULT_RULES,
                "--report-json",
                tmp_path / "r.json",
                "--report-csv",
                tmp_path / "r.csv",
            ]
        )
        assert code == EXIT_OK

    def test_non_compliant_dataset_exits_one(self, tmp_path):
        code = _run(
            [
                SAMPLE_CSV,
                "--rules",
                DEFAULT_RULES,
                "--report-json",
                tmp_path / "r.json",
                "--report-csv",
                tmp_path / "r.csv",
            ]
        )
        assert code == EXIT_NON_COMPLIANT

    def test_fail_on_never_always_exits_zero(self, tmp_path):
        code = _run(
            [
                SAMPLE_CSV,
                "--rules",
                DEFAULT_RULES,
                "--fail-on",
                "never",
                "--report-json",
                tmp_path / "r.json",
                "--report-csv",
                tmp_path / "r.csv",
            ]
        )
        assert code == EXIT_OK

    def test_fail_on_any_catches_info_only_violations(self, tmp_path):
        info_csv = tmp_path / "info.csv"
        info_csv.write_text(INFO_ONLY_CSV, encoding="utf-8")
        base = [
            info_csv,
            "--rules",
            DEFAULT_RULES,
            "--report-json",
            tmp_path / "r.json",
            "--report-csv",
            tmp_path / "r.csv",
        ]
        assert _run(base + ["--fail-on", "warning"]) == EXIT_OK
        assert _run(base + ["--fail-on", "any"]) == EXIT_NON_COMPLIANT

    def test_missing_input_file_exits_two(self, tmp_path):
        assert _run([tmp_path / "nope.csv", "--rules", DEFAULT_RULES]) == EXIT_DATA_ERROR

    def test_malformed_input_exits_two(self, tmp_path):
        bad = tmp_path / "bad.csv"
        bad.write_text("ElementID,Category\nX,Y\n", encoding="utf-8")
        assert _run([bad, "--rules", DEFAULT_RULES]) == EXIT_DATA_ERROR

    def test_invalid_rules_file_exits_two(self, clean_csv, tmp_path):
        bad_rules = tmp_path / "rules.json"
        bad_rules.write_text("{", encoding="utf-8")
        assert _run([clean_csv, "--rules", bad_rules]) == EXIT_DATA_ERROR

    def test_usage_error_exits_64(self):
        with pytest.raises(SystemExit) as exc_info:
            main(["--definitely-not-an-option"])
        assert exc_info.value.code == EXIT_USAGE_ERROR


class TestReportOutputs:
    def test_reports_are_written_and_well_formed(self, clean_csv, tmp_path):
        json_path = tmp_path / "out.json"
        csv_path = tmp_path / "out.csv"
        _run(
            [
                clean_csv,
                "--rules",
                DEFAULT_RULES,
                "--report-json",
                json_path,
                "--report-csv",
                csv_path,
            ]
        )
        payload = json.loads(json_path.read_text(encoding="utf-8"))
        assert payload["summary"]["total_elements"] == 2
        assert payload["summary"]["compliance_percent"] == 100.0
        assert "SUMMARY" in csv_path.read_text(encoding="utf-8")

    def test_default_report_paths_use_input_stem(self, clean_csv, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        _run([clean_csv, "--rules", DEFAULT_RULES])
        assert (tmp_path / "clean_report.json").is_file()
        assert (tmp_path / "clean_report.csv").is_file()


class TestModuleEntryPoint:
    def test_python_m_bim_qaqc_version(self):
        result = subprocess.run(
            [sys.executable, "-m", "bim_qaqc", "--version"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
        )
        assert result.returncode == EXIT_OK
        assert "1.0.0" in result.stdout
