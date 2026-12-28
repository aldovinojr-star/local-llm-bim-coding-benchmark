"""Tests for bim_qa.parsers."""

from __future__ import annotations

import pytest

from bim_qa.parsers import ParseError, load_csv, load_input, load_json


def test_load_csv_valid(tmp_path):
    path = tmp_path / "in.csv"
    path.write_text(
        "ElementID,Category,Level\nE-001,Doors,L01\nE-002,Walls,L02\n",
        encoding="utf-8",
    )
    records = load_csv(path)
    assert records == [
        {"ElementID": "E-001", "Category": "Doors", "Level": "L01"},
        {"ElementID": "E-002", "Category": "Walls", "Level": "L02"},
    ]


def test_load_csv_header_only_returns_empty(tmp_path):
    path = tmp_path / "in.csv"
    path.write_text("ElementID,Category,Level\n", encoding="utf-8")
    assert load_csv(path) == []


def test_load_csv_empty_file_raises(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("", encoding="utf-8")
    with pytest.raises(ParseError):
        load_csv(path)


def test_load_csv_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_csv(tmp_path / "nope.csv")


def test_load_csv_missing_column_is_preserved_not_fatal(tmp_path):
    path = tmp_path / "in.csv"
    path.write_text("ElementID,Category\nE-001,Doors\n", encoding="utf-8")
    records = load_csv(path)
    assert records == [{"ElementID": "E-001", "Category": "Doors"}]
    assert "Level" not in records[0]


def test_load_csv_strips_header_whitespace_and_skips_blank_rows(tmp_path):
    path = tmp_path / "in.csv"
    path.write_text(" ElementID , Category \nE-001,Doors\n\nE-002,Walls\n", encoding="utf-8")
    assert load_csv(path) == [
        {"ElementID": "E-001", "Category": "Doors"},
        {"ElementID": "E-002", "Category": "Walls"},
    ]


def test_load_json_array_preserves_types(tmp_path):
    path = tmp_path / "in.json"
    path.write_text(
        '[{"ElementID": "J-1", "Level": 1, "FireRating": null, "AssetID": 42}]',
        encoding="utf-8",
    )
    assert load_json(path) == [
        {"ElementID": "J-1", "Level": 1, "FireRating": None, "AssetID": 42}
    ]


def test_load_json_elements_wrapper(tmp_path):
    path = tmp_path / "in.json"
    path.write_text('{"elements": [{"ElementID": "J-1"}]}', encoding="utf-8")
    assert load_json(path) == [{"ElementID": "J-1"}]


def test_load_json_empty_array(tmp_path):
    path = tmp_path / "in.json"
    path.write_text("[]", encoding="utf-8")
    assert load_json(path) == []


def test_load_json_malformed_raises(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ParseError):
        load_json(path)


def test_load_json_non_list_raises(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text('{"ElementID": "J-1"}', encoding="utf-8")
    with pytest.raises(ParseError):
        load_json(path)


def test_load_json_non_object_entry_raises(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text('[1, 2]', encoding="utf-8")
    with pytest.raises(ParseError):
        load_json(path)


def test_load_input_dispatch_and_unsupported_extension(tmp_path):
    csv_path = tmp_path / "a.csv"
    csv_path.write_text("ElementID\nE-1\n", encoding="utf-8")
    assert load_input(csv_path) == [{"ElementID": "E-1"}]
    with pytest.raises(ParseError):
        load_input(tmp_path / "a.txt")
