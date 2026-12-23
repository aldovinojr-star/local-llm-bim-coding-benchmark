"""Tests for CSV/JSON parsing and normalisation."""

import pytest

from bim_qa.parsers import (
    ParseError,
    normalize_value,
    parse_csv,
    parse_file,
    parse_json,
)

HEADER = (
    "ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\n"
    "E-1,Walls,Concrete Wall,200mm,L1,120 min,AST-1,Concrete\n"
)


def write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_parse_csv_basic(tmp_path):
    elements = parse_csv(write(tmp_path, "a.csv", HEADER))
    assert len(elements) == 1
    el = elements[0]
    assert el.row_number == 2
    assert el.element_id == "E-1"
    assert el.fire_rating == "120 min"
    assert el.material == "Concrete"


def test_parse_csv_missing_file(tmp_path):
    with pytest.raises(ParseError):
        parse_csv(tmp_path / "missing.csv")


def test_parse_csv_empty_file(tmp_path):
    with pytest.raises(ParseError):
        parse_csv(write(tmp_path, "empty.csv", ""))


def test_parse_csv_missing_required_column(tmp_path):
    bad = "ElementID,Category,Family\nE-1,Walls,Concrete\n"
    with pytest.raises(ParseError, match="missing required columns"):
        parse_csv(write(tmp_path, "bad.csv", bad))


def test_parse_csv_duplicate_column(tmp_path):
    bad = HEADER.replace("ElementID", "ElementID,ElementID", 1)
    with pytest.raises(ParseError, match="duplicate column"):
        parse_csv(write(tmp_path, "dup.csv", bad))


def test_parse_csv_whitespace_only_becomes_none(tmp_path):
    text = HEADER.replace("Concrete Wall", "   ")
    elements = parse_csv(write(tmp_path, "ws.csv", text))
    assert elements[0].family is None
    assert elements[0].is_missing("Family")


def test_parse_csv_blank_rows_skipped(tmp_path):
    text = HEADER + "\n   \nE-2,Walls,Gypsum,100mm,L2,60 min,AST-2,Gypsum\n"
    elements = parse_csv(write(tmp_path, "blank.csv", text))
    assert [e.element_id for e in elements] == ["E-1", "E-2"]


def test_parse_csv_headers_case_insensitive(tmp_path):
    text = (
        "elementid,category,family,type,level,firerating,assetid,material\n"
        "E-1,Walls,Concrete Wall,200mm,L1,120 min,AST-1,Concrete\n"
    )
    elements = parse_csv(write(tmp_path, "lower.csv", text))
    assert elements[0].element_id == "E-1"
    assert elements[0].fire_rating == "120 min"


def test_parse_csv_extra_columns_preserved(tmp_path):
    text = HEADER.replace("\n", ",Hardware\n", 1).replace(
        "Concrete\n", "Concrete,Lever Handle\n"
    )
    elements = parse_csv(write(tmp_path, "extra.csv", text))
    assert elements[0].get("Hardware") == "Lever Handle"


def test_parse_json_array_top_level(tmp_path):
    text = (
        '[{"ElementID": "E-1", "Category": "Walls", "Family": "W", '
        '"Type": "T", "Level": "L1", "FireRating": "60 min", '
        '"AssetID": "A-1", "Material": "Concrete"}]'
    )
    elements = parse_json(write(tmp_path, "a.json", text))
    assert len(elements) == 1
    assert elements[0].row_number == 1
    assert elements[0].category == "Walls"


def test_parse_json_elements_wrapper(tmp_path):
    text = '{"elements": [{"ElementID": "E-1", "Category": "Walls"}]}'
    elements = parse_json(write(tmp_path, "w.json", text))
    assert elements[0].element_id == "E-1"


def test_parse_json_null_and_whitespace_become_none(tmp_path):
    text = (
        '[{"ElementID": "E-1", "Family": null, "Type": "   ", '
        '"Level": "L1"}]'
    )
    elements = parse_json(write(tmp_path, "n.json", text))
    assert elements[0].family is None
    assert elements[0].type_name is None


def test_parse_json_numeric_and_boolean_coerced(tmp_path):
    text = '[{"ElementID": "E-1", "Level": 2, "FireRating": 90, "Flag": true}]'
    elements = parse_json(write(tmp_path, "num.json", text))
    assert elements[0].level == "2"
    assert elements[0].fire_rating == "90"
    assert elements[0].get("Flag") == "true"


def test_parse_json_missing_key_is_not_parse_error(tmp_path):
    text = '[{"ElementID": "E-1", "Category": "Walls"}]'
    elements = parse_json(write(tmp_path, "miss.json", text))
    assert elements[0].is_missing("Family")


def test_parse_json_malformed(tmp_path):
    with pytest.raises(ParseError):
        parse_json(write(tmp_path, "bad.json", "{not json"))


def test_parse_json_non_object_entry(tmp_path):
    with pytest.raises(ParseError):
        parse_json(write(tmp_path, "bad.json", '[1, 2]'))


def test_parse_json_wrong_top_level(tmp_path):
    with pytest.raises(ParseError):
        parse_json(write(tmp_path, "bad.json", '"just a string"'))


def test_parse_file_dispatch_and_unsupported(tmp_path):
    assert parse_file(write(tmp_path, "a.csv", HEADER))[0].element_id == "E-1"
    assert parse_file(write(tmp_path, "a.JSON", "[]")) == []
    with pytest.raises(ParseError, match="Unsupported"):
        parse_file(write(tmp_path, "a.xml", "<x/>"))


def test_normalize_value_variants():
    assert normalize_value(None) is None
    assert normalize_value("  x  ") == "x"
    assert normalize_value("   ") is None
    assert normalize_value(42) == "42"
    assert normalize_value(True) == "true"
    assert normalize_value({"b": 1, "a": 2}) == '{"a": 2, "b": 1}'
    assert normalize_value([1, 2]) == "[1, 2]"
