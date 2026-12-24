"""Tests for bim_qa.cli exit codes and output files."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from bim_qa.cli import EXIT_OK, EXIT_PARSE_ERROR, EXIT_USAGE_OR_CONFIG, EXIT_VIOLATIONS, main

ROOT = Path(__file__).resolve().parents[1]
GOOD_CSV = "ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\nE-1,Doors,F,T,L01,60 min,A-1,Pine\n"
BAD_CSV = "ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\nE-1,Doors,F,T,L99,60 min,A-1,Pine\n"


def _write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_cli_ok_writes_json_and_csv(tmp_path):
    inp = _write(tmp_path, "in.csv", GOOD_CSV)
    json_out, csv_out = tmp_path / "r.json", tmp_path / "r.csv"
    assert main([str(inp), "--json-output", str(json_out), "--csv-output", str(csv_out)]) == EXIT_OK
    assert json.loads(json_out.read_text(encoding="utf-8"))["compliance_percentage"] == 100.0
    assert any(r["record_type"] == "summary" for r in csv.DictReader(csv_out.read_text(encoding="utf-8").splitlines()))


def test_cli_critical_returns_1(tmp_path):
    inp = _write(tmp_path, "in.csv", BAD_CSV)
    assert main([str(inp), "--json-output", str(tmp_path / "r.json")]) == EXIT_VIOLATIONS


def test_cli_missing_input_returns_2(tmp_path):
    assert main([str(tmp_path / "missing.csv")]) == EXIT_USAGE_OR_CONFIG


def test_cli_missing_config_returns_2(tmp_path):
    inp = _write(tmp_path, "in.csv", GOOD_CSV)
    assert main([str(inp), "--config", str(tmp_path / "no.json")]) == EXIT_USAGE_OR_CONFIG


def test_cli_malformed_json_returns_3(tmp_path):
    inp = _write(tmp_path, "bad.json", "{not json")
    assert main([str(inp)]) == EXIT_PARSE_ERROR


def test_cli_unsupported_extension_returns_3(tmp_path):
    inp = _write(tmp_path, "in.txt", "hello")
    assert main([str(inp)]) == EXIT_PARSE_ERROR


def test_cli_prints_json_to_stdout_when_no_outputs(tmp_path, capsys):
    inp = _write(tmp_path, "in.csv", GOOD_CSV)
    assert main([str(inp)]) == EXIT_OK
    assert json.loads(capsys.readouterr().out)["total_elements"] == 1


def test_cli_warning_only_ok_unless_fail_on_warning(tmp_path):
    warning_csv = (
        "ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\n"
        "E-1,Floors,F,T,L01,,A-1,Pine\n"
    )
    inp = _write(tmp_path, "in.csv", warning_csv)
    assert main([str(inp), "--json-output", str(tmp_path / "a.json")]) == EXIT_OK
    assert main([str(inp), "--fail-on-warning", "--json-output", str(tmp_path / "b.json")]) == EXIT_VIOLATIONS


def test_cli_sample_csv_with_bundled_default_config(tmp_path):
    assert main([
        str(ROOT / "data" / "sample_elements.csv"),
        "--json-output", str(tmp_path / "s.json"),
        "--csv-output", str(tmp_path / "s.csv"),
    ]) == EXIT_VIOLATIONS  # sample data deliberately contains Criticals
    data = json.loads((tmp_path / "s.json").read_text(encoding="utf-8"))
    assert data["total_elements"] == 13
    assert data["compliance_percentage"] is not None
    assert len(data["category_statistics"]) >= 5


def test_cli_sample_json_with_bundled_default_config(tmp_path):
    rc = main([str(ROOT / "data" / "sample_elements.json"),
               "--json-output", str(tmp_path / "s.json")])
    assert rc == EXIT_VIOLATIONS
    data = json.loads((tmp_path / "s.json").read_text(encoding="utf-8"))
    assert data["total_elements"] == 6
