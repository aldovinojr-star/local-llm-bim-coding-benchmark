"""Parser tests: CSV/JSON loading and malformed-input handling."""

from __future__ import annotations

import json
import pytest

from bim_qa.parsers import ParseError, load_csv, load_file, load_json, normalize_value

HEADER = "ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\n"
GOOD_ROW = "EL-001,Walls,Brick Wall,200mm,L1,90,AST-001,Concrete\n"


def test_load_csv_valid(tmp_path):
    path = tmp_path / "in.csv"
    path.write_text(HEADER + GOOD_ROW, encoding="utf-8")
    elements = load_csv(path)
    assert len(elements) == 1
    assert elements[0].element_id == "EL-001"
    assert elements[0].fire_rating == "90"
    assert elements[0].row == 2


def test_load_csv_strips_whitespace_and_skips_blank_rows(tmp_path):
    path = tmp_path / "in.csv"
    path.write_text(HEADER + "  EL-001 , Walls , Brick Wall , 200mm , L1 , 90 , AST-001 , Concrete \n\n", encoding="utf-8")
    elements = load_csv(path)
    assert len(elements) == 1
    assert elements[0].element_id == "EL-001"
    assert elements[0].level == "L1"


def test_load_csv_whitespace_only_value_becomes_none(tmp_path):
    path = tmp_path / "in.csv"
    path.write_text(HEADER + "EL-001,Walls,Brick Wall,200mm,   ,90,AST-001,Concrete\n", encoding="utf-8")
    assert load_csv(path)[0].level is None


def test_load_csv_missing_column_raises(tmp_path):
    path = tmp_path / "in.csv"
    path.write_text("ElementID,Category\nEL-001,Walls\n", encoding="utf-8")
    with pytest.raises(ParseError, match="missing required columns"):
        load_csv(path)


def test_load_csv_empty_file_raises(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("", encoding="utf-8")
    with pytest.raises(ParseError, match="no header"):
        load_csv(path)


def test_load_csv_header_only_is_empty_dataset(tmp_path):
    path = tmp_path / "in.csv"
    path.write_text(HEADER, encoding="utf-8")
    assert load_csv(path) == []


def test_load_csv_ignores_extra_columns(tmp_path):
    path = tmp_path / "in.csv"
    path.write_text(HEADER.rstrip("\n") + ",Extra\n" + GOOD_ROW.rstrip("\n") + ",x\n", encoding="utf-8")
    assert load_csv(path)[0].element_id == "EL-001"


def test_load_csv_missing_file_raises(tmp_path):
    with pytest.raises(ParseError, match="not found"):
        load_csv(tmp_path / "nope.csv")


def test_load_json_valid_with_numeric_and_null_values(tmp_path):
    path = tmp_path / "in.json"
    path.write_text(json.dumps([{
        "ElementID": "EL-1", "Category": "Doors", "Family": "Fire Door",
        "Type": "FD60", "Level": "L1", "FireRating": 60,
        "AssetID": "AST-1", "Material": None,
    }]), encoding="utf-8")
    element = load_json(path)[0]
    assert element.fire_rating == "60"  # numeric coerced to string
    assert element.material is None  # null -> missing


def test_load_json_malformed_raises(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ParseError, match="Malformed JSON"):
        load_json(path)


def test_load_json_top_level_must_be_array(tmp_path):
    path = tmp_path / "obj.json"
    path.write_text(json.dumps({"ElementID": "EL-1"}), encoding="utf-8")
    with pytest.raises(ParseError, match="array"):
        load_json(path)


def test_load_json_non_object_record_raises(tmp_path):
    path = tmp_path / "arr.json"
    path.write_text(json.dumps(["EL-1"]), encoding="utf-8")
    with pytest.raises(ParseError, match="not a JSON object"):
        load_json(path)


def test_load_json_empty_array_is_empty_dataset(tmp_path):
    path = tmp_path / "empty.json"
    path.write_text("[]", encoding="utf-8")
    assert load_json(path) == []


def test_load_json_case_insensitive_keys_and_bool_becomes_none(tmp_path):
    path = tmp_path / "in.json"
    path.write_text(json.dumps([{
        "elementid": "EL-9", "category": "Walls", "family": True,
        "type": "200mm", "level": "L1", "fire_rating": "90",
        "asset_id": "AST-9", "material": "Concrete",
    }]), encoding="utf-8")
    element = load_json(path)[0]
    assert element.element_id == "EL-9"
    assert element.family is None  # booleans are not usable string values


def test_load_file_dispatches_on_extension(tmp_path):
    csv_path = tmp_path / "a.csv"
    csv_path.write_text(HEADER + GOOD_ROW, encoding="utf-8")
    assert load_file(csv_path)[0].element_id == "EL-001"


def test_load_file_unsupported_extension_raises(tmp_path):
    path = tmp_path / "data.xml"
    path.write_text("<x/>", encoding="utf-8")
    with pytest.raises(ParseError, match="Unsupported input format"):
        load_file(path)


@pytest.mark.parametrize(
    "raw,expected",
    [(None, None), ("  L1 ", "L1"), ("   ", None), (60, "60"), (60.0, "60"),
     (60.5, "60.5"), (True, None), (["x"], None), ({"a": 1}, None)],
)
def test_normalize_value(raw, expected):
    assert normalize_value(raw) == expected
