"""Tests for report generation and the command-line interface."""

import csv
import json
from pathlib import Path

from bim_qa import Validator, build_json_report, parse_file
from bim_qa.cli import EXIT_ERROR, EXIT_OK, EXIT_VALIDATION_FAILED, main
from bim_qa.reports import write_json_report, write_summary_csv, write_violations_csv
from tests.conftest import make_element, write_json


def _validate(elements, config):
    return Validator(config).validate(elements)


def test_json_report_empty_dataset_compliance_null(config):
    report = build_json_report(_validate([], config))
    assert report["summary"]["compliance_percentage"] is None
    assert report["summary"]["total_elements"] == 0
    assert report["category_statistics"] == []


def test_summary_csv_empty_dataset_percentage_blank(tmp_path, config):
    path = write_summary_csv(tmp_path / "summary.csv", _validate([], config))
    rows = list(csv.DictReader(path.open(newline="", encoding="utf-8")))
    assert len(rows) == 1
    assert rows[0]["scope"] == "overall"
    assert rows[0]["compliance_percentage"] == ""


def test_json_and_csv_reports_for_sample(tmp_path, sample_csv, sample_json, config):
    result = _validate(parse_file(sample_csv).elements, config)
    assert result.total_elements == 15
    assert result.compliance_percentage == 46.67

    json_path = write_json_report(tmp_path / "out.json", result, config_file="config/rules.json")
    # write_json_report returns a Path; reload to verify contents.
    report = json.loads(Path(json_path).read_text(encoding="utf-8"))
    assert report["summary"]["total_elements"] == 15
    assert report["summary"]["compliance_percentage"] == 46.67
    assert any(s["category"] == "Walls" for s in report["category_statistics"])

    json_result = _validate(parse_file(sample_json).elements, config)
    assert json_result.compliance_percentage == 50.0


def test_violations_csv_header_only_when_clean(tmp_path, config):
    path = write_violations_csv(tmp_path / "v.csv", _validate([make_element()], config))
    rows = list(csv.DictReader(path.open(newline="", encoding="utf-8")))
    assert rows == []


def test_summary_csv_includes_category_rows(tmp_path, config):
    path = write_summary_csv(tmp_path / "s.csv", _validate([make_element()], config))
    rows = list(csv.DictReader(path.open(newline="", encoding="utf-8")))
    assert rows[0]["compliance_percentage"] == "100.0"
    assert rows[1]["category"] == "Walls"


def test_cli_both_reports_exit_1_when_critical(tmp_path, config, sample_csv, capsys):
    output = tmp_path / "nested" / "report"
    code = main([
        "validate", "--input", str(sample_csv),
        "--config", "config/rules.json", "--output", str(output), "--format", "both",
    ])
    assert code == EXIT_VALIDATION_FAILED
    assert Path(f"{output}.json").is_file()
    assert Path(f"{output}_violations.csv").is_file()
    assert Path(f"{output}_summary.csv").is_file()
    assert "Validated 15 element(s)" in capsys.readouterr().out


def test_cli_clean_input_exits_0(tmp_path, config):
    clean = write_json(tmp_path / "clean.json", [{
        "ElementID": "E-1", "Category": "Walls", "Family": "Concrete Wall",
        "Type": "200mm", "Level": "L1", "FireRating": "60 min",
        "AssetID": "A-1", "Material": "Concrete",
    }])
    code = main(["validate", "--input", str(clean), "--config", "config/rules.json",
                 "--output", str(tmp_path / "clean"), "--format", "json"])
    assert code == EXIT_OK
    assert not Path(f"{tmp_path / 'clean'}_violations.csv").exists()


def test_cli_missing_input_exits_2(tmp_path, capsys):
    code = main(["validate", "--input", str(tmp_path / "nope.csv"),
                 "--config", "config/rules.json", "--output", str(tmp_path / "x")])
    assert code == EXIT_ERROR
    assert "Error:" in capsys.readouterr().err


def test_cli_malformed_input_exits_2(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{broken", encoding="utf-8")
    code = main(["validate", "--input", str(bad), "--config", "config/rules.json",
                 "--output", str(tmp_path / "x")])
    assert code == EXIT_ERROR


def test_cli_missing_config_exits_2(tmp_path, sample_csv):
    code = main(["validate", "--input", str(sample_csv),
                 "--config", str(tmp_path / "nope.json"), "--output", str(tmp_path / "x")])
    assert code == EXIT_ERROR


def test_cli_unsupported_format_exits_2(tmp_path):
    txt = tmp_path / "data.txt"
    txt.write_text("hello", encoding="utf-8")
    code = main(["validate", "--input", str(txt), "--config", "config/rules.json",
                 "--output", str(tmp_path / "x")])
    assert code == EXIT_ERROR


def test_cli_fail_on_warning(tmp_path, config):
    warning_only = write_json(tmp_path / "warn.json", [{
        "ElementID": "E-1", "Category": "Walls", "Family": "Concrete Wall",
        "Type": "200mm", "Level": "L99", "FireRating": "60 min",
        "AssetID": "A-1", "Material": "Concrete",
    }])
    base = ["validate", "--input", str(warning_only), "--config", "config/rules.json",
            "--output", str(tmp_path / "w")]
    assert main(base) == EXIT_OK
    assert main(base + ["--fail-on-warning"]) == EXIT_VALIDATION_FAILED


def test_cli_empty_dataset_exits_0_with_null_compliance(tmp_path):
    empty = tmp_path / "empty.csv"
    empty.write_text("ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\n",
                     encoding="utf-8")
    output = tmp_path / "empty"
    code = main(["validate", "--input", str(empty), "--config", "config/rules.json",
                 "--output", str(output), "--format", "both"])
    assert code == EXIT_OK
    report = json.loads(Path(f"{output}.json").read_text(encoding="utf-8"))
    assert report["summary"]["compliance_percentage"] is None
    rows = list(csv.DictReader(Path(f"{output}_summary.csv").open(newline="", encoding="utf-8")))
    assert rows[0]["compliance_percentage"] == ""
