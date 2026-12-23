"""Tests for the command-line interface and exit codes."""

import csv
import json

from bim_qa.cli import (
    EXIT_INPUT_ERROR,
    EXIT_OUTPUT_ERROR,
    EXIT_SUCCESS,
    EXIT_VALIDATION_FAILED,
    main,
)

CLEAN_CSV = (
    "ElementID,Category,Family,Type,Level,FireRating,AssetID,Material,"
    "Description,Manufacturer\n"
    "E-1,Walls,Concrete Wall,200mm,L1,120 min,AST-1,Concrete,Wall,Acme\n"
)

BAD_CSV = CLEAN_CSV.replace("120 min", "45 min")

# Only an Info violation (unknown category, global rules satisfied).
INFO_ONLY_CSV = (
    "ElementID,Category,Family,Type,Level,FireRating,AssetID,Material,"
    "Description,Manufacturer\n"
    "E-1,Vertical Transport,Elevator,Passenger,L1,N/A,AST-1,Steel,Lift,Acme\n"
)


def _write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_cli_clean_input_exits_zero_and_writes_json(tmp_path):
    inp = _write(tmp_path, "clean.csv", CLEAN_CSV)
    out = tmp_path / "report.json"
    assert main([str(inp), "--output", str(out)]) == EXIT_SUCCESS
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["compliance_percentage"] == 100.0


def test_cli_violations_exit_one_but_still_write_report(tmp_path):
    inp = _write(tmp_path, "bad.csv", BAD_CSV)
    out = tmp_path / "report.json"
    assert main([str(inp), "--output", str(out)]) == EXIT_VALIDATION_FAILED
    assert json.loads(out.read_text(encoding="utf-8"))["violations"]


def test_cli_info_only_exits_zero(tmp_path):
    inp = _write(tmp_path, "info.csv", INFO_ONLY_CSV)
    out = tmp_path / "report.json"
    assert main([str(inp), "--output", str(out)]) == EXIT_SUCCESS
    assert json.loads(out.read_text(encoding="utf-8"))["severity_counts"]["Info"] == 1


def test_cli_missing_input_exits_two(tmp_path):
    assert main([str(tmp_path / "nope.csv")]) == EXIT_INPUT_ERROR


def test_cli_missing_column_exits_two(tmp_path):
    inp = _write(tmp_path, "bad.csv", "ElementID,Category\nE-1,Walls\n")
    assert main([str(inp), "--output", str(tmp_path / "r.json")]) == EXIT_INPUT_ERROR


def test_cli_malformed_json_exits_two(tmp_path):
    inp = _write(tmp_path, "bad.json", "{not json")
    assert main([str(inp)]) == EXIT_INPUT_ERROR


def test_cli_invalid_config_exits_two(tmp_path):
    inp = _write(tmp_path, "clean.csv", CLEAN_CSV)
    assert main([str(inp), "--config", str(tmp_path / "missing.json")]) == EXIT_INPUT_ERROR


def test_cli_csv_format(tmp_path):
    inp = _write(tmp_path, "bad.csv", BAD_CSV)
    out = tmp_path / "report.csv"
    assert main([str(inp), "--format", "csv", "--output", str(out)]) == EXIT_VALIDATION_FAILED
    rows = list(csv.reader(out.open(encoding="utf-8", newline="")))
    assert any("# Violations" in row for row in rows)
    assert any("INVALID_FIRE_RATING" in row for row in rows)


def test_cli_both_formats_derives_sibling(tmp_path):
    inp = _write(tmp_path, "clean.csv", CLEAN_CSV)
    out = tmp_path / "report.json"
    assert (
        main([str(inp), "--format", "both", "--output", str(out)]) == EXIT_SUCCESS
    )
    assert out.exists()
    assert (tmp_path / "report.csv").exists()


def test_cli_explicit_json_and_csv_outputs(tmp_path):
    inp = _write(tmp_path, "clean.csv", CLEAN_CSV)
    j, c = tmp_path / "a.json", tmp_path / "b.csv"
    assert main([
        str(inp), "--format", "both",
        "--json-output", str(j), "--csv-output", str(c),
    ]) == EXIT_SUCCESS
    assert j.exists() and c.exists()


def test_cli_output_error_exits_three(tmp_path):
    blocker = _write(tmp_path, "blocker", "not a directory")
    inp = _write(tmp_path, "clean.csv", CLEAN_CSV)
    assert main([str(inp), "--output", str(blocker / "report.json")]) == EXIT_OUTPUT_ERROR


def test_cli_sample_csv_integration(tmp_path, root):
    out = tmp_path / "report.json"
    code = main([
        str(root / "data" / "sample_elements.csv"),
        "--config", str(root / "config" / "rules.json"),
        "--output", str(out),
    ])
    assert code == EXIT_VALIDATION_FAILED
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["total_elements"] == 14
    codes = {v["code"] for v in data["violations"]}
    assert {"DUPLICATE_ELEMENT_ID", "DUPLICATE_ASSET_ID", "INVALID_LEVEL",
            "INVALID_FIRE_RATING", "MISSING_REQUIRED"} <= codes


def test_cli_sample_json_integration(tmp_path, root):
    out = tmp_path / "report.json"
    code = main([
        str(root / "data" / "sample_elements.json"),
        "--config", str(root / "config" / "rules.json"),
        "--output", str(out),
    ])
    assert code == EXIT_VALIDATION_FAILED
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["total_elements"] == 6
