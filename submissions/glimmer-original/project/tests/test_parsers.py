"""Tests for CSV/JSON parsing, including malformed and edge-case input."""

import pytest

from bim_qa import ParseError, parse_csv, parse_file, parse_json
from tests.conftest import write_json

HEADER = "ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\n"
ROW = "E-1,Walls,Concrete Wall,200mm,L1,60 min,A-1,Concrete\n"


def test_parse_csv_sample(sample_csv):
    result = parse_csv(sample_csv)
    assert result.element_count == 15
    assert result.missing_columns == []
    assert result.elements[0].element_id == "E-001"


def test_parse_csv_header_only_is_empty_dataset(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text(HEADER, encoding="utf-8")
    assert parse_csv(path).elements == []


def test_parse_csv_missing_column_reported(tmp_path):
    path = tmp_path / "short.csv"
    path.write_text(
        "ElementID,Category,Family,Type,Level,FireRating,AssetID\nE-1,Walls,F,T,L1,60 min,A-1\n",
        encoding="utf-8",
    )
    result = parse_csv(path)
    assert result.missing_columns == ["Material"]
    assert result.elements[0].material is None


def test_parse_csv_missing_file(tmp_path):
    with pytest.raises(ParseError):
        parse_csv(tmp_path / "nope.csv")


def test_parse_csv_empty_file(tmp_path):
    path = tmp_path / "blank.csv"
    path.write_text("", encoding="utf-8")
    with pytest.raises(ParseError):
        parse_csv(path)


def test_parse_csv_blank_lines_skipped(tmp_path):
    path = tmp_path / "gaps.csv"
    path.write_text(HEADER + "\n" + ROW + "\n", encoding="utf-8")
    assert parse_csv(path).element_count == 1


def test_parse_json_sample(sample_json):
    result = parse_json(sample_json)
    assert result.element_count == 6
    assert result.elements[1].element_id == "1002"  # numeric id normalised
    assert result.elements[2].fire_rating is None  # JSON null
    assert result.elements[2].material is None  # whitespace-only


def test_parse_json_wrapped_in_elements_key(tmp_path):
    path = write_json(tmp_path / "wrapped.json", {"elements": [{"ElementID": "X-1"}]})
    assert parse_json(path).element_count == 1


def test_parse_json_non_object_entries_skipped(tmp_path):
    path = write_json(tmp_path / "mixed.json", [{"ElementID": "X-1"}, "junk", 42])
    result = parse_json(path)
    assert result.element_count == 1
    assert len(result.malformed_rows) == 2


def test_parse_json_malformed(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("[{oops", encoding="utf-8")
    with pytest.raises(ParseError):
        parse_json(path)


def test_parse_json_unexpected_shape(tmp_path):
    path = write_json(tmp_path / "shape.json", {"unexpected": 1})
    with pytest.raises(ParseError):
        parse_json(path)


def test_parse_file_dispatch_and_unsupported(tmp_path):
    csv_path = tmp_path / "a.csv"
    csv_path.write_text(HEADER + ROW, encoding="utf-8")
    assert parse_file(csv_path).element_count == 1
    with pytest.raises(ParseError):
        parse_file(tmp_path / "a.txt")
