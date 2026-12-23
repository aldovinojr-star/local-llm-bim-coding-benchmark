"""Tests for CLI module."""

import pytest
import sys
import json
from pathlib import Path
from bim_qa.cli import main


class TestCLI:
    """Tests for CLI interface."""

    def test_cli_no_command(self, capsys):
        """Test CLI with no command."""
        sys.argv = ["bim-qa"]
        result = main()
        assert result == 2

    def test_cli_help(self, capsys):
        """Test CLI help command."""
        with pytest.raises(SystemExit) as exc_info:
            sys.argv = ["bim-qa", "--help"]
            main()

        assert exc_info.value.code == 0

    def test_cli_validate_missing_file(self, tmp_path):
        """Test CLI with missing input file."""
        sys.argv = ["bim-qa", "validate", "nonexistent.csv", "--output", "output.csv"]
        result = main()
        assert result == 2

    def test_cli_validate_csv(self, tmp_path):
        """Test CLI validation of CSV file."""
        csv_file = tmp_path / "elements.csv"
        csv_file.write_text("ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\nWALL_001,Wall,Basic Wall,Exterior,1,2-hour,ASSET_001,Concrete\n")

        output_path = tmp_path / "output.csv"

        sys.argv = ["bim-qa", "validate", str(csv_file), "--output", str(output_path)]
        result = main()

        assert result in [0, 1]
        assert output_path.exists()

    def test_cli_validate_json(self, tmp_path):
        """Test CLI validation of JSON file."""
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

        output_path = tmp_path / "output.json"

        sys.argv = ["bim-qa", "validate", str(json_file), "--format", "json", "--output", str(output_path)]
        result = main()

        assert result in [0, 1]
        assert output_path.exists()

    def test_cli_validate_with_config(self, tmp_path):
        """Test CLI with configuration file."""
        csv_file = tmp_path / "elements.csv"
        csv_file.write_text("ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\nWALL_001,Wall,Basic Wall,Exterior,1,2-hour,ASSET_001,Concrete\n")

        config_file = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category"],
            "category_rules": {},
            "severity_levels": {},
        }
        with config_file.open("w") as f:
            json.dump(config, f)

        output_path = tmp_path / "output.csv"

        sys.argv = [
            "bim-qa",
            "validate",
            str(csv_file),
            "--config",
            str(config_file),
            "--output",
            str(output_path),
        ]
        result = main()

        assert result in [0, 1]

    def test_cli_validate_unsupported_format(self, tmp_path):
        """Test CLI with unsupported input format."""
        input_file = tmp_path / "data.txt"
        input_file.write_text("some data")

        output_path = tmp_path / "output.csv"

        sys.argv = ["bim-qa", "validate", str(input_file), "--output", str(output_path)]
        result = main()

        assert result == 3

    def test_cli_validate_with_verbose(self, tmp_path, capsys):
        """Test CLI verbose mode."""
        csv_file = tmp_path / "elements.csv"
        csv_file.write_text("ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\nWALL_001,Wall,Basic Wall,Exterior,1,2-hour,ASSET_001,Concrete\n")

        output_path = tmp_path / "output.csv"

        sys.argv = ["bim-qa", "validate", str(csv_file), "--verbose", "--output", str(output_path)]
        result = main()

        assert result in [0, 1]
        captured = capsys.readouterr()
        assert "Validation complete" in captured.err

    def test_cli_validate_with_invalid_config(self, tmp_path):
        """Test CLI with invalid configuration file."""
        csv_file = tmp_path / "elements.csv"
        csv_file.write_text("ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\nWALL_001,Wall,Basic Wall,Exterior,1,2-hour,ASSET_001,Concrete\n")

        config_file = tmp_path / "invalid.json"
        config_file.write_text("{ invalid json }")

        output_path = tmp_path / "output.csv"

        sys.argv = [
            "bim-qa",
            "validate",
            str(csv_file),
            "--config",
            str(config_file),
            "--output",
            str(output_path),
        ]
        result = main()

        assert result == 3