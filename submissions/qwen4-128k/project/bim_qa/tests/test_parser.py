"""Tests for parser module."""

import pytest
import json
import csv
from pathlib import Path
from bim_qa.parser import BIMParser, ParseError


class TestBIMParser:
    """Tests for BIMParser class."""

    def test_parse_csv_success(self, tmp_path):
        """Test successful CSV parsing."""
        csv_file = tmp_path / "elements.csv"
        csv_file.write_text("ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\nWALL_001,Wall,Basic Wall,Exterior,1,2-hour,ASSET_001,Concrete\n")

        parser = BIMParser()
        elements = parser.parse_csv(csv_file)

        assert len(elements) == 1
        assert elements[0]["ElementID"] == "WALL_001"
        assert elements[0]["Category"] == "Wall"
        assert elements[0]["AssetID"] == "ASSET_001"

    def test_parse_json_success(self, tmp_path):
        """Test successful JSON parsing."""
        json_file = tmp_path / "elements.json"
        data = [
            {
                "ElementID": "WALL_001",
                "Category": "Wall",
                "Family": "Basic Wall",
                "Type": "Exterior",
                "Level": "1",
                "FireRating": "2-hour",
                "AssetID": "ASSET_001",
                "Material": "Concrete",
            }
        ]
        with json_file.open("w") as f:
            json.dump(data, f)

        parser = BIMParser()
        elements = parser.parse_json(json_file)

        assert len(elements) == 1
        assert elements[0]["ElementID"] == "WALL_001"

    def test_parse_csv_missing_file(self, tmp_path):
        """Test error handling for missing CSV file."""
        parser = BIMParser()
        missing_file = tmp_path / "nonexistent.csv"

        with pytest.raises(FileNotFoundError):
            parser.parse_csv(missing_file)

    def test_parse_json_missing_file(self, tmp_path):
        """Test error handling for missing JSON file."""
        parser = BIMParser()
        missing_file = tmp_path / "nonexistent.json"

        with pytest.raises(FileNotFoundError):
            parser.parse_json(missing_file)

    def test_parse_csv_invalid_format(self, tmp_path):
        """Test error handling for invalid CSV format."""
        parser = BIMParser()
        invalid_csv = tmp_path / "invalid.csv"
        invalid_csv.write_text("header1,header2\nline1,val2\nline3,val2\nline4,val4")

        # This should parse without error - CSV just has different headers
        elements = parser.parse_csv(invalid_csv)
        assert len(elements) == 3

    def test_parse_json_invalid_structure(self, tmp_path):
        """Test error handling for invalid JSON structure."""
        parser = BIMParser()
        invalid_json = tmp_path / "invalid.json"
        invalid_json.write_text('{"wrong": "structure"}')

        with pytest.raises(ParseError):
            parser.parse_json(invalid_json)

    def test_parse_csv_unsupported_file_type(self, tmp_path):
        """Test error on unsupported file type."""
        parser = BIMParser()
        txt_file = tmp_path / "data.txt"
        txt_file.write_text("some data")

        with pytest.raises(ParseError):
            parser.parse_csv(txt_file)

    def test_parse_csv_whitespace_handling(self, tmp_path):
        """Test CSV parsing with whitespace."""
        parser = BIMParser()
        csv_file = tmp_path / "whitespace.csv"
        csv_file.write_text("ElementID,Category,Family\nWALL_001, Wall , Basic Wall ")

        elements = parser.parse_csv(csv_file)

        assert elements[0]["ElementID"] == "WALL_001"
        assert elements[0]["Category"] == "Wall"
        assert elements[0]["Family"] == "Basic Wall"

    def test_parse_csv_empty_value(self, tmp_path):
        """Test CSV parsing with empty values."""
        parser = BIMParser()
        csv_file = tmp_path / "empty.csv"
        csv_file.write_text("ElementID,Category,AssetID\n,Wall,")

        elements = parser.parse_csv(csv_file)
        assert len(elements) == 1

    def test_parse_json_non_dict_entry(self, tmp_path):
        """Test JSON parsing with non-dict entry."""
        parser = BIMParser()
        json_file = tmp_path / "invalid.json"
        json_file.write_text('["not", "an", "object"]')

        with pytest.raises(ParseError):
            parser.parse_json(json_file)

    def test_parse_csv_duplicate_headers(self, tmp_path):
        """Test CSV parsing with duplicate headers."""
        parser = BIMParser()
        csv_file = tmp_path / "dupes.csv"
        csv_file.write_text("ElementID,ElementID\nvalue1,value2")

        with pytest.raises(ParseError):
            parser.parse_csv(csv_file)