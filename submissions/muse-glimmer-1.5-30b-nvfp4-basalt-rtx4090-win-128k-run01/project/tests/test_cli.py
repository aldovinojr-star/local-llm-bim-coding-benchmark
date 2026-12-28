"""CLI tests: exit codes and end-to-end behaviour."""

from __future__ import annotations

import json

import pytest

from bim_qa.cli import EXIT_INPUT_ERROR, EXIT_NON_COMPLIANT, EXIT_OK, main

HEADER = "ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\n"
GOOD_ROW = "EL-001,Walls,Brick Wall,200mm,L1,90,AST-001,Concrete\n"
BAD_ROW = "EL-002,Walls,Brick Wall,200mm,BAD,90,AST-002,Concrete\n"


def _write_csv(tmp_path, rows, name="input.csv"):
    path = tmp_path / name
    path.write_text(HEADER + rows, encoding="utf-8")
    return path


PROJECT_ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = PROJECT_ROOT / "config" / "default_rules.json"


def _run(tmp_path, input_path, *extra):
    return main([str(input_path), "--config", str(DEFAULT_CONFIG),
                 "--output-dir", str(tmp_path / "out"), *extra])


def test_cli_compliant_dataset_exits_zero(tmp_path, capsys):
    code = _run(tmp_path, _write_csv(tmp_path, GOOD_ROW))
    assert code == EXIT_OK
    assert "Compliance: 100.0%" in capsys.readouterr().out


def test_cli_non_compliant_dataset_exits_one(tmp_path):
    assert _run(tmp_path, _write_csv(tmp_path, GOOD_ROW + BAD_ROW)) == EXIT_NON_COMPLIANT


def test_cli_missing_input_exits_two(tmp_path):
    assert _run(tmp_path, tmp_path / "missing.csv") == EXIT_INPUT_ERROR


def test_cli_malformed_json_exits_two(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")
    assert _run(tmp_path, path) == EXIT_INPUT_ERROR


def test_cli_missing_config_exits_two(tmp_path):
    code = main([str(_write_csv(tmp_path, GOOD_ROW)),
                 "--config", str(tmp_path / "nope.json"),
                 "--output-dir", str(tmp_path / "out")])
    assert code == EXIT_INPUT_ERROR


def test_cli_writes_both_reports_by_default(tmp_path):
    _run(tmp_path, _write_csv(tmp_path, GOOD_ROW))
    assert (tmp_path / "out" / "validation_report.json").is_file()
    assert (tmp_path / "out" / "validation_report.csv").is_file()


def test_cli_json_only_format(tmp_path):
    code = main([str(_write_csv(tmp_path, GOOD_ROW)),
                 "--config", str(DEFAULT_CONFIG),
                 "--output-dir", str(tmp_path / "out"), "--report-format", "json",
                 "--prefix", "custom"])
    assert code == EXIT_OK
    assert (tmp_path / "out" / "custom.json").is_file()
    assert not (tmp_path / "out" / "custom.csv").exists()


def test_cli_empty_dataset_exits_zero_and_reports_null(tmp_path):
    code = _run(tmp_path, _write_csv(tmp_path, ""))
    assert code == EXIT_OK
    report = json.loads((tmp_path / "out" / "validation_report.json").read_text(encoding="utf-8"))
    assert report["summary"]["compliance_percentage"] is None


def test_cli_invalid_format_is_usage_error(tmp_path):
    with pytest.raises(SystemExit) as excinfo:
        main([str(_write_csv(tmp_path, GOOD_ROW)), "--report-format", "xml"])
    assert excinfo.value.code == 2


def test_cli_help_exits_zero_and_documents_exit_codes(capsys):
    with pytest.raises(SystemExit) as excinfo:
        main(["--help"])
    assert excinfo.value.code == 0
    assert "Exit codes" in capsys.readouterr().out


def test_cli_shipped_sample_data_runs(tmp_path, default_config_path):
    project_root = default_config_path.parent.parent
    code = main([str(project_root / "data" / "sample.csv"),
                 "--config", str(default_config_path),
                 "--output-dir", str(tmp_path / "out")])
    assert code == EXIT_NON_COMPLIANT  # sample deliberately contains violations
