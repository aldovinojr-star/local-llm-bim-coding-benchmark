"""Tests for CSV/JSON parsing and value normalization."""

from __future__ import annotations

import json

import pytest

from bim_qaqc.errors import BIMInputError, BIMParseError
from bim_qaqc.parsers import (
    load_elements,
    normalize_value,
    read_csv_elements,
    read_json_elements,
)

HEADER = "ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\n"
ROW = "E-001,Walls,Basic Wall,Interior,L1,60 min,A-001,Concrete\n"


def write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_read_csv_basic(tmp_path):
    elements = read_csv_elements(write(tmp_path, "in.csv", HEADER + ROW))
    assert len(elements) == 1
    assert elements[0].element_id == "E-001"
    assert elements[0].category == "Walls"
    assert elements[0].source_index == 0


def test_read_csv_header_only_is_empty_dataset(tmp_path):
    assert read_csv_elements(write(tmp_path, "in.csv", HEADER)) == []


def test_read_csv_strips_whitespace_and_keeps_extras(tmp_path):
    text = HEADER.replace("\n", ",Notes\n") + "  E-001 , Walls ,Basic Wall,Interior,L1,60 min,A-001,Concrete,  keep me  \n"
    element = read_csv_elements(write(tmp_path, "in.csv", text))[0]
    assert element.element_id == "E-001"
    assert element.category == "Walls"
    assert element.extras == {"Notes": "keep me"}


def test_read_csv_whitespace_only_becomes_empty(tmp_path):
    element = read_csv_elements(write(tmp_path, "in.csv", HEADER + "E-001,Walls, ,Interior,  ,60 min,A-001,Concrete\n"))[0]
    assert element.family == ""
    assert element.level == ""


def test_read_csv_missing_column_defaults_to_empty(tmp_path):
    # No Material column at all: parsing succeeds, validator flags it.
    text = "ElementID,Category,Family,Type,Level,FireRating,AssetID\nE-001,Walls,W,T,L1,60 min,A-001\n"
    element = read_csv_elements(write(tmp_path, "in.csv", text))[0]
    assert element.material == ""


def test_read_csv_case_insensitive_headers(tmp_path):
    text = "elementid,CATEGORY,family,type,level, Firerating ,assetid,MATERIAL\nE-001,Walls,W,T,L1,60 min,A-001,Concrete\n"
    element = read_csv_elements(write(tmp_path, "in.csv", text))[0]
    assert (element.element_id, element.category, element.material) == ("E-001", "Walls", "Concrete")


def test_read_csv_empty_file_raises(tmp_path):
    with pytest.raises(BIMParseError):
        read_csv_elements(write(tmp_path, "in.csv", ""))


def test_read_csv_duplicate_header_raises(tmp_path):
    with pytest.raises(BIMParseError):
        read_csv_elements(write(tmp_path, "in.csv", "ElementID,ElementID\nE-1,E-2\n"))


def test_read_csv_row_with_extra_values_raises(tmp_path):
    with pytest.raises(BIMParseError):
        read_csv_elements(write(tmp_path, "in.csv", HEADER + "E-1,W,W,T,L1,60 min,A-1,Concrete,EXTRA\n"))


def test_read_csv_short_row_missing_values_become_empty(tmp_path):
    element = read_csv_elements(write(tmp_path, "in.csv", HEADER + "E-001,Walls\n"))[0]
    assert element.material == "" and element.level == ""


def test_read_json_list(tmp_path):
    path = write(tmp_path, "in.json", json.dumps([{"ElementID": "E-1", "Category": "Walls", "Level": "L1"}]))
    element = read_json_elements(path)[0]
    assert element.element_id == "E-1" and element.level == "L1"


def test_read_json_wrapped_elements_key(tmp_path):
    path = write(tmp_path, "in.json", json.dumps({"elements": [{"ElementID": "E-9"}]}))
    assert read_json_elements(path)[0].element_id == "E-9"


def test_read_json_null_and_numeric_values_normalized(tmp_path):
    data = [{"ElementID": "E-1", "Level": 3, "FireRating": None, "Category": "  Walls  ", "Flag": True, "Ratio": 2.0}]
    element = read_json_elements(write(tmp_path, "in.json", json.dumps(data)))[0]
    assert element.level == "3"
    assert element.fire_rating == ""
    assert element.category == "Walls"
    assert element.extras == {"Flag": "true", "Ratio": "2"}


def test_read_json_malformed_raises(tmp_path):
    with pytest.raises(BIMParseError):
        read_json_elements(write(tmp_path, "in.json", "{not json"))


def test_read_json_non_list_raises(tmp_path):
    with pytest.raises(BIMParseError):
        read_json_elements(write(tmp_path, "in.json", json.dumps({"foo": []})))


def test_read_json_non_object_row_raises(tmp_path):
    with pytest.raises(BIMParseError):
        read_json_elements(write(tmp_path, "in.json", json.dumps(["E-1"])))


def test_load_elements_dispatches_by_extension(tmp_path):
    assert load_elements(write(tmp_path, "a.csv", HEADER + ROW))[0].element_id == "E-001"
    assert load_elements(write(tmp_path, "b.json", json.dumps([{"ElementID": "E-2"}])))[0].element_id == "E-2"


def test_load_elements_unsupported_extension_raises(tmp_path):
    with pytest.raises(BIMParseError):
        load_elements(write(tmp_path, "a.xml", "<root/>"))


def test_load_elements_missing_file_raises_input_error(tmp_path):
    with pytest.raises(BIMInputError):
        load_elements(tmp_path / "does-not-exist.csv")


def test_normalize_value_cases():
    assert normalize_value(None) == ""
    assert normalize_value("  x  ") == "x"
    assert normalize_value("   ") == ""
    assert normalize_value(42) == "42"
    assert normalize_value(2.0) == "2"
    assert normalize_value(2.5) == "2.5"
    assert normalize_value(False) == "false"
