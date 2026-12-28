"""Tests for CSV/JSON parsing, normalisation and malformed-input handling."""

from __future__ import annotations

import json

import pytest

from bim_qaqc.parser import BIMDataError, load_elements
from conftest import SAMPLE_CSV, SAMPLE_JSON

CSV_HEADER = "ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\n"


def _write_csv(tmp_path, content: str, name: str = "elements.csv"):
    path = tmp_path / name
    path.write_text(content, encoding="utf-8")
    return path


def _write_json(tmp_path, payload, name: str = "elements.json"):
    path = tmp_path / name
    if isinstance(payload, str):
        path.write_text(payload, encoding="utf-8")
    else:
        path.write_text(json.dumps(payload), encoding="utf-8")
    return path


class TestCsvParsing:
    """CSV-specific parsing behaviour."""

    def test_sample_csv_loads_all_elements(self):
        elements = load_elements(SAMPLE_CSV)
        assert len(elements) == 16
        assert elements[0].get("ElementID") == "DOOR-00001"
        assert elements[-1].get("Category") == "Window"

    def test_values_are_stripped_of_whitespace(self, tmp_path):
        path = _write_csv(
            tmp_path,
            CSV_HEADER + " DOOR-00001 , Door ,F,T,L01,90MIN,AST-000001,Steel\n",
        )
        element = load_elements(path)[0]
        assert element.get("ElementID") == "DOOR-00001"
        assert element.get("Category") == "Door"
        assert element.get("Material") == "Steel"

    def test_missing_required_column_raises(self, tmp_path):
        header = "ElementID,Category,Family,Type,Level,FireRating,AssetID\n"
        path = _write_csv(
            tmp_path, header + "DOOR-00001,Door,F,T,L01,90MIN,AST-000001\n"
        )
        with pytest.raises(BIMDataError, match="Material"):
            load_elements(path)

    def test_ragged_row_raises_with_line_number(self, tmp_path):
        path = _write_csv(tmp_path, CSV_HEADER + "DOOR-00001,Door,F,T,L01,90MIN\n")
        with pytest.raises(BIMDataError, match="line 2"):
            load_elements(path)

    def test_empty_file_raises(self, tmp_path):
        with pytest.raises(BIMDataError, match="empty"):
            load_elements(_write_csv(tmp_path, ""))

    def test_header_only_file_returns_no_elements(self, tmp_path):
        assert load_elements(_write_csv(tmp_path, CSV_HEADER)) == []

    def test_blank_lines_are_skipped(self, tmp_path):
        path = _write_csv(
            tmp_path,
            CSV_HEADER
            + "DOOR-00001,Door,F,T,L01,90MIN,AST-000001,Steel\n"
            + "\n"
            + "DOOR-00002,Door,F,T,L01,90MIN,AST-000002,Steel\n",
        )
        assert len(load_elements(path)) == 2

    def test_whitespace_and_null_sentinels_become_missing(self, tmp_path):
        row = "DOOR-00001,Door,F,T,L01,  ,AST-000001,null\n"
        element = load_elements(_write_csv(tmp_path, CSV_HEADER + row))[0]
        assert element.is_missing("FireRating")
        assert element.is_missing("Material")

    def test_duplicate_column_names_raise(self, tmp_path):
        header = "ElementID,Category,ElementID,Type,Level,FireRating,AssetID,Material\n"
        path = _write_csv(
            tmp_path, header + "DOOR-00001,Door,DUP,T,L01,90MIN,AST-000001,Steel\n"
        )
        with pytest.raises(BIMDataError, match="duplicate column"):
            load_elements(path)


class TestJsonParsing:
    """JSON-specific parsing behaviour."""

    def test_sample_json_loads_all_elements(self):
        assert len(load_elements(SAMPLE_JSON)) == 8

    def test_null_and_numeric_values_are_normalised(self, tmp_path):
        payload = [
            {
                "ElementID": "DOOR-00001",
                "Category": "Door",
                "Family": "F",
                "Type": "T",
                "Level": None,
                "FireRating": 2,
                "AssetID": "AST-000001",
                "Material": "Steel",
            }
        ]
        element = load_elements(_write_json(tmp_path, payload))[0]
        assert element.is_missing("Level")
        assert element.get("FireRating") == "2"

    def test_root_must_be_an_array(self, tmp_path):
        with pytest.raises(BIMDataError, match="array"):
            load_elements(_write_json(tmp_path, '{"elements": []}'))

    def test_non_object_element_raises(self, tmp_path):
        with pytest.raises(BIMDataError, match="index 0"):
            load_elements(_write_json(tmp_path, [1, 2]))

    def test_invalid_json_syntax_raises(self, tmp_path):
        with pytest.raises(BIMDataError, match="Invalid JSON"):
            load_elements(_write_json(tmp_path, "{not json"))

    def test_nested_value_type_is_rejected(self, tmp_path):
        payload = [{"ElementID": "DOOR-00001", "Material": {"grade": "S235"}}]
        with pytest.raises(BIMDataError, match="Unsupported value type"):
            load_elements(_write_json(tmp_path, payload))

    def test_missing_keys_become_absent_fields(self, tmp_path):
        payload = [{"ElementID": "DOOR-00001"}]
        element = load_elements(_write_json(tmp_path, payload))[0]
        assert element.is_missing("Material")
        assert "Material" not in element.values


class TestInputSelection:
    """File discovery and extension dispatch."""

    def test_missing_file_raises(self, tmp_path):
        with pytest.raises(BIMDataError, match="not found"):
            load_elements(tmp_path / "nope.csv")

    def test_unsupported_extension_raises(self, tmp_path):
        path = tmp_path / "elements.xml"
        path.write_text("<x/>", encoding="utf-8")
        with pytest.raises(BIMDataError, match="Unsupported"):
            load_elements(path)
