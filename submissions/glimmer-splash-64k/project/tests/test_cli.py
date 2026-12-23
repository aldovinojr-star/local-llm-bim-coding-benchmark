"""Tests for the command-line interface and its exit codes."""

from __future__ import annotations

import json

import pytest

from bim_qaqc.cli import EXIT_INPUT_ERROR, EXIT_OK, EXIT_VALIDATION_FAILED, main
from tests.conftest import RULES_JSON

GOOD_CSV = (
    "ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\n"
    "E-001,Walls,Basic Wall,Interior,L1,60 min,A-001,Concrete\n"
)
BAD_CSV = (
    "ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\n"
    "E-001,Walls,Basic Wall,Interior,L9,60 min,A-001,Concrete\n"
)


def write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_cli_good_input_exits_zero_and_writes_reports(tmp_path):
    out_json, out_csv = str(tmp_path / "r.json"), str(tmp_path / "r.csv")
    code = main([
        write(tmp_path, "in.csv", GOOD_CSV), "--config", str(RULES_JSON),
        "--json-report", out_json, "--csv-report", out_csv,
    ])
    assert code == EXIT_OK
    assert json.loads(open(out_json).read())["compliance_percentage"] == 100.0
    assert "compliance_percentage" in open(out_csv).read()


def test_cli_uses_builtin_config_when_omitted(tmp_path):
    assert main([write(tmp_path, "in.csv", GOOD_CSV)]) == EXIT_OK


def test_cli_fail_under_below_threshold_exits_one(tmp_path):
    code = main([
        write(tmp_path, "in.csv", BAD_CSV), "--config", str(RULES_JSON),
        "--fail-under", "100", "--json-report", str(tmp_path / "r.json"),
    ])
    assert code == EXIT_VALIDATION_FAILED
    # Reports are still generated on validation failure.
    assert json.loads(open(tmp_path / "r.json").read())["compliance_percentage"] == 0.0


def test_cli_fail_on_critical_exits_one(tmp_path):
    doors = (
        "ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\n"
        "E-001,Doors,Single Flush,Standard,L1,45 min,A-001,Wood\n"
    )
    assert main([write(tmp_path, "in.csv", doors), "--config", str(RULES_JSON),
                 "--fail-on-critical"]) == EXIT_VALIDATION_FAILED
    # Same file passes without the flag (default threshold is 0).
    assert main([write(tmp_path, "in.csv", doors), "--config", str(RULES_JSON)]) == EXIT_OK


def test_cli_missing_input_exits_two(tmp_path):
    assert main([str(tmp_path / "missing.csv")]) == EXIT_INPUT_ERROR


def test_cli_malformed_input_exits_two(tmp_path):
    assert main([write(tmp_path, "bad.json", "{not json")]) == EXIT_INPUT_ERROR


def test_cli_invalid_config_exits_two(tmp_path):
    bad_config = write(tmp_path, "bad.json", "{not json")
    assert main([write(tmp_path, "in.csv", GOOD_CSV), "--config", bad_config]) == EXIT_INPUT_ERROR


def test_cli_fail_under_out_of_range_is_usage_error(tmp_path):
    with pytest.raises(SystemExit) as excinfo:
        main([write(tmp_path, "in.csv", GOOD_CSV), "--fail-under", "101"])
    assert excinfo.value.code == 2


def test_cli_prints_json_to_stdout_without_report_args(tmp_path, capsys):
    assert main([write(tmp_path, "in.csv", GOOD_CSV)]) == EXIT_OK
    assert json.loads(capsys.readouterr().out)["total_elements"] == 1


def test_cli_creates_parent_directories_for_reports(tmp_path):
    nested = str(tmp_path / "deep" / "dir" / "r.json")
    assert main([write(tmp_path, "in.csv", GOOD_CSV), "--json-report", nested]) == EXIT_OK
    assert json.loads(open(nested).read())["total_elements"] == 1


def test_cli_help_exits_zero(capsys):
    with pytest.raises(SystemExit) as excinfo:
        main(["--help"])
    assert excinfo.value.code == 0
    assert "fail-under" in capsys.readouterr().out
