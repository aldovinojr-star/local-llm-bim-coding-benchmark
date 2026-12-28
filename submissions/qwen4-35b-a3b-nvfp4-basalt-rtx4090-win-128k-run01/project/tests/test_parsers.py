"""Tests for the CSV/JSON parsers (bim_qc.parsers)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bim_qc.parsers import ParseError, detect_format, parse_csv_file, parse_file, parse_json_file

REQUIRED_COLUMNS = [
    "ElementID",
    "Category",
    "Family",
    "Type",
    "Level",
    "FireRating",
    "AssetID",
    "Material",
]


def _write_csv(path: Path, rows: list[str]) -> Path:
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return path


class TestCsvParsing:
    def test_parse_valid_csv(self, tmp_path: Path) -> None:
        path = _write_csv(
            tmp_path / "elements.csv",
            [
                ",".join(REQUIRED_COLUMNS),
                "W-001,Wall,Basic Wall,Generic 200,Level 1,2h,AST-1,Concrete",
                "W-002,Wall,Basic Wall,Generic 300,Level 2,1h,AST-2,Brick",
            ],
        )
        elements = parse_csv_file(path)
        assert len(elements) == 2
        assert elements[0]["ElementID"] == "W-001"
        assert elements[1]["Material"] == "Brick"

    def test_parse_csv_with_whitespace_headers(self, tmp_path: Path) -> None:
        path = _write_csv(
            tmp_path / "elements.csv",
            [" ElementID , Category ,Family", "W-1,Wall ,Door"],
        )
        elements = parse_csv_file(path)
        # Header names are normalized; raw values are preserved verbatim
        # (value normalization is the validation engine's responsibility).
        assert elements[0] == {"ElementID": "W-1", "Category": "Wall ", "Family": "Door"}

    def test_parse_csv_short_row_yields_none_values(self, tmp_path: Path) -> None:
        path = _write_csv(
            tmp_path / "elements.csv",
            [",".join(REQUIRED_COLUMNS), "W-001,Wall"],
        )
        elements = parse_csv_file(path)
        assert elements[0]["Family"] is None
        assert elements[0]["ElementID"] == "W-001"

    def test_parse_empty_csv_raises(self, tmp_path: Path) -> None:
        path = tmp_path / "empty.csv"
        path.write_text("", encoding="utf-8")
        with pytest.raises(ParseError, match="no header row"):
            parse_csv_file(path)

    def test_parse_missing_file_raises(self, tmp_path: Path) -> None:
        with pytest.raises(ParseError, match="not found"):
            parse_file(tmp_path / "does_not_exist.csv")

    def test_bom_prefixed_csv_parses(self, tmp_path: Path) -> None:
        path = tmp_path / "bom.csv"
        path.write_bytes(
            ("\ufeff" + ",".join(REQUIRED_COLUMNS) + "\nW-1,Wall,F,T,Level 1,2h,A,M\n").encode(
                "utf-8"
            )
        )
        elements = parse_file(path)
        assert elements[0]["ElementID"] == "W-1"


class TestJsonParsing:
    def test_parse_json_top_level_array(self, tmp_path: Path) -> None:
        path = tmp_path / "elements.json"
        path.write_text(json.dumps([{"ElementID": "W-1"}, {"ElementID": "W-2"}]), encoding="utf-8")
        elements = parse_json_file(path)
        assert len(elements) == 2

    def test_parse_json_elements_key(self, tmp_path: Path) -> None:
        path = tmp_path / "elements.json"
        path.write_text(json.dumps({"elements": [{"ElementID": "W-1"}]}), encoding="utf-8")
        assert parse_json_file(path) == [{"ElementID": "W-1"}]

    def test_parse_malformed_json_raises(self, tmp_path: Path) -> None:
        path = tmp_path / "broken.json"
        path.write_text("{not valid json", encoding="utf-8")
        with pytest.raises(ParseError, match="not valid JSON"):
            parse_file(path)

    def test_json_element_not_object_raises(self, tmp_path: Path) -> None:
        path = tmp_path / "elements.json"
        path.write_text(json.dumps([{"ElementID": "W-1"}, "oops"]), encoding="utf-8")
        with pytest.raises(ParseError, match="index 1"):
            parse_json_file(path)

    def test_json_object_without_elements_key_raises(self, tmp_path: Path) -> None:
        path = tmp_path / "elements.json"
        path.write_text(json.dumps({"data": []}), encoding="utf-8")
        with pytest.raises(ParseError, match="elements"):
            parse_json_file(path)

    def test_json_mixed_types_preserved(self, tmp_path: Path) -> None:
        path = tmp_path / "elements.json"
        payload = [{"ElementID": 123, "AssetID": None, "Qty": 4}]
        path.write_text(json.dumps(payload), encoding="utf-8")
        elements = parse_file(path)
        assert elements[0]["ElementID"] == 123
        assert elements[0]["AssetID"] is None


def test_detect_format(tmp_path: Path) -> None:
    assert detect_format("a.json") == "json"
    assert detect_format("a.CSV") == "csv"
    assert detect_format("a.txt") == "csv"
