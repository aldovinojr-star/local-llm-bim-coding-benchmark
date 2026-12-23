"""Tests for validator module."""

import pytest
import json
import csv
import tempfile
from pathlib import Path
from bim_qa.validator import BIMValidator
from bim_qa.parser import BIMParser
from bim_qa.config import RuleConfig
from bim_qa.models import Severity


class TestBIMValidator:
    """Tests for BIMValidator class."""

    def test_validate_empty_dataset(self, tmp_path):
        """Test validation of empty dataset."""
        config_file = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category"],
            "category_rules": {},
            "severity_levels": {},
        }
        with config_file.open("w") as f:
            json.dump(config, f)

        config = RuleConfig(config_file)
        validator = BIMValidator(config)
        report = validator.validate_elements([])

        assert report.total_elements == 0
        assert report.compliant_elements == 0
        assert report.non_compliant_elements == 0
        assert report.compliance_percentage is None

    def test_validate_single_element(self, tmp_path):
        """Test validation of single element."""
        config_file = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category"],
            "category_rules": {},
            "severity_levels": {},
        }
        with config_file.open("w") as f:
            json.dump(config, f)

        config = RuleConfig(config_file)
        validator = BIMValidator(config)
        elements = [
            {
                "ElementID": "test_001",
                "Category": "Wall",
                "Family": "Basic Wall",
                "Type": "Exterior",
                "Level": "1",
                "FireRating": "2-hour",
                "AssetID": "asset_001",
                "Material": "Concrete",
            }
        ]
        report = validator.validate_elements(elements)

        assert report.total_elements == 1
        assert report.compliant_elements == 1
        assert report.non_compliant_elements == 0

    def test_validate_duplicate_element_id(self, tmp_path):
        """Test validation of duplicate ElementID."""
        config_file = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category"],
            "category_rules": {},
            "severity_levels": {},
        }
        with config_file.open("w") as f:
            json.dump(config, f)

        config = RuleConfig(config_file)
        validator = BIMValidator(config)
        elements = [
            {
                "ElementID": "dup_id",
                "Category": "Wall",
                "Family": "Basic Wall",
                "Type": "Exterior",
                "Level": "1",
                "FireRating": "2-hour",
                "AssetID": "asset_001",
                "Material": "Concrete",
            },
            {
                "ElementID": "dup_id",
                "Category": "Wall",
                "Family": "Basic Wall",
                "Type": "Exterior",
                "Level": "1",
                "FireRating": "2-hour",
                "AssetID": "asset_002",
                "Material": "Concrete",
            },
        ]
        report = validator.validate_elements(elements)

        assert report.total_elements == 2
        assert report.non_compliant_elements == 1
        assert report.compliance_percentage == 50.0

    def test_validate_duplicate_asset_id(self, tmp_path):
        """Test validation of duplicate AssetID."""
        config_file = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category"],
            "category_rules": {},
            "severity_levels": {},
        }
        with config_file.open("w") as f:
            json.dump(config, f)

        config = RuleConfig(config_file)
        validator = BIMValidator(config)
        elements = [
            {
                "ElementID": "element_001",
                "Category": "Wall",
                "Family": "Basic Wall",
                "Type": "Exterior",
                "Level": "1",
                "FireRating": "2-hour",
                "AssetID": "shared_asset",
                "Material": "Concrete",
            },
            {
                "ElementID": "element_002",
                "Category": "Wall",
                "Family": "Basic Wall",
                "Type": "Exterior",
                "Level": "1",
                "FireRating": "2-hour",
                "AssetID": "shared_asset",
                "Material": "Concrete",
            },
        ]
        report = validator.validate_elements(elements)

        assert report.total_elements == 2
        assert report.non_compliant_elements == 1
        assert report.compliance_percentage == 50.0

    def test_validate_missing_required_fields(self, tmp_path):
        """Test validation of missing required fields."""
        config_file = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category", "Type"],
            "category_rules": {},
            "severity_levels": {
                "missing_required_field": "Critical",
            },
        }
        with config_file.open("w") as f:
            json.dump(config, f)

        config = RuleConfig(config_file)
        validator = BIMValidator(config)
        elements = [
            {
                "ElementID": "incomplete_001",
                "Category": "Wall",
                "Family": "Basic Wall",
                "Type": "",
                "Level": "1",
                "AssetID": "asset_001",
            }
        ]
        report = validator.validate_elements(elements)

        assert report.total_elements == 1
        assert report.non_compliant_elements == 1
        assert report.warning_violations == 0
        assert report.critical_violations > 0

    def test_validate_invalid_fire_rating(self, tmp_path):
        """Test validation of invalid fire rating."""
        config_file = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category"],
            "category_rules": {
                "Wall": {
                    "valid_fire_ratings": ["1-hour", "2-hour", "4-hour"],
                },
            },
            "severity_levels": {
                "invalid_fire_rating": "Critical",
            },
        }
        with config_file.open("w") as f:
            json.dump(config, f)

        config = RuleConfig(config_file)
        validator = BIMValidator(config)
        elements = [
            {
                "ElementID": "wall_001",
                "Category": "Wall",
                "Family": "Basic Wall",
                "Type": "Exterior",
                "Level": "1",
                "FireRating": "invalid-rating",
                "AssetID": "asset_001",
                "Material": "Concrete",
            }
        ]
        report = validator.validate_elements(elements)

        assert report.total_elements == 1
        assert report.non_compliant_elements == 1
        assert report.critical_violations > 0

    def test_validate_invalid_level(self, tmp_path):
        """Test validation of invalid level."""
        config_file = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category"],
            "category_rules": {
                "Wall": {
                    "required_fields": ["ElementID", "Category"],
                },
            },
            "severity_levels": {
                "invalid_level": "Critical",
            },
        }
        with config_file.open("w") as f:
            json.dump(config, f)

        config = RuleConfig(config_file)
        validator = BIMValidator(config)
        elements = [
            {
                "ElementID": "wall_001",
                "Category": "Wall",
                "Family": "Basic Wall",
                "Type": "Exterior",
                "Level": "999",
                "FireRating": "2-hour",
                "AssetID": "asset_001",
                "Material": "Concrete",
            }
        ]
        report = validator.validate_elements(elements)

        assert report.total_elements == 1
        assert report.non_compliant_elements == 1
        assert report.critical_violations > 0

    def test_validate_valid_element(self, tmp_path):
        """Test validation of valid element."""
        config_file = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category"],
            "category_rules": {},
            "severity_levels": {},
        }
        with config_file.open("w") as f:
            json.dump(config, f)

        config = RuleConfig(config_file)
        validator = BIMValidator(config)
        elements = [
            {
                "ElementID": "test_001",
                "Category": "Wall",
                "Family": "Basic Wall",
                "Type": "Exterior",
                "Level": "1",
                "FireRating": "2-hour",
                "AssetID": "asset_001",
                "Material": "Concrete",
            }
        ]
        report = validator.validate_elements(elements)

        assert report.total_elements == 1
        assert report.compliant_elements == 1
        assert report.non_compliant_elements == 0

    def test_validate_mixed_valid_invalid(self, tmp_path):
        """Test validation with mixed valid and invalid elements."""
        config_file = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category"],
            "category_rules": {
                "Wall": {
                    "required_fields": ["ElementID", "Category"],
                },
            },
            "severity_levels": {},
        }
        with config_file.open("w") as f:
            json.dump(config, f)

        config = RuleConfig(config_file)
        validator = BIMValidator(config)
        elements = [
            {
                "ElementID": "valid_001",
                "Category": "Wall",
                "Family": "Basic Wall",
                "Type": "Exterior",
                "Level": "1",
                "FireRating": "2-hour",
                "AssetID": "asset_001",
                "Material": "Concrete",
            },
            {
                "ElementID": "invalid_001",
                "Category": "Wall",
                "Family": "Basic Wall",
                "Type": "Exterior",
                "Level": "999",
                "FireRating": "2-hour",
                "AssetID": "asset_002",
                "Material": "Concrete",
            },
        ]
        report = validator.validate_elements(elements)

        assert report.total_elements == 2
        assert report.compliant_elements == 1
        assert report.non_compliant_elements == 1
        assert report.compliance_percentage == 50.0

    def test_validate_category_rules(self, tmp_path):
        """Test validation using category-specific rules."""
        config_file = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category"],
            "category_rules": {
                "Wall": {
                    "required_fields": ["FireRating", "Material"],
                    "valid_fire_ratings": ["1-hour", "2-hour", "4-hour"],
                },
            },
            "severity_levels": {},
        }
        with config_file.open("w") as f:
            json.dump(config, f)

        config = RuleConfig(config_file)
        validator = BIMValidator(config)
        elements = [
            {
                "ElementID": "wall_001",
                "Category": "Wall",
                "Family": "Basic Wall",
                "Type": "Exterior",
                "Level": "1",
                "FireRating": "2-hour",
                "AssetID": "asset_001",
                "Material": "Concrete",
            }
        ]
        report = validator.validate_elements(elements)

        assert report.total_elements == 1
        assert report.compliant_elements == 1

    def test_validate_window_no_fire_rating(self, tmp_path):
        """Test validation windows do not require fire rating."""
        config_file = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category"],
            "category_rules": {
                "Window": {
                    "required_fields": [],
                    "valid_fire_ratings": [],
                },
            },
            "severity_levels": {},
        }
        with config_file.open("w") as f:
            json.dump(config, f)

        config = RuleConfig(config_file)
        validator = BIMValidator(config)
        elements = [
            {
                "ElementID": "window_001",
                "Category": "Window",
                "Family": "Fixed",
                "Type": "Square Top",
                "Level": "2",
                "FireRating": "",
                "AssetID": "asset_003",
                "Material": "Glass",
            }
        ]
        report = validator.validate_elements(elements)

        assert report.total_elements == 1
        assert report.compliant_elements == 1
        assert report.non_compliant_elements == 0

    def test_validate_doors_require_fire_rating(self, tmp_path):
        """Test validation of doors with missing fire rating."""
        config_file = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category"],
            "category_rules": {
                "Door": {
                    "required_fields": ["FireRating"],
                    "valid_fire_ratings": ["20-minute", "45-minute", "1-hour"],
                },
            },
            "severity_levels": {},
        }
        with config_file.open("w") as f:
            json.dump(config, f)

        config = RuleConfig(config_file)
        validator = BIMValidator(config)
        elements = [
            {
                "ElementID": "door_001",
                "Category": "Door",
                "Family": "Single-Flush",
                "Type": "Panel",
                "Level": "1",
                "FireRating": "",
                "AssetID": "asset_004",
                "Material": "Wood",
            }
        ]
        report = validator.validate_elements(elements)

        assert report.total_elements == 1
        assert report.non_compliant_elements == 1

    def test_validate_multiple_duplicates(self, tmp_path):
        """Test validation with multiple duplicates in dataset."""
        config_file = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category"],
            "category_rules": {},
            "severity_levels": {},
        }
        with config_file.open("w") as f:
            json.dump(config, f)

        config = RuleConfig(config_file)
        validator = BIMValidator(config)
        elements = [
            {
                "ElementID": "common_id",
                "Category": "Wall",
                "Family": "Basic Wall",
                "Type": "Exterior",
                "Level": "1",
                "FireRating": "2-hour",
                "AssetID": "asset_001",
                "Material": "Concrete",
            },
            {
                "ElementID": "common_id",
                "Category": "Wall",
                "Family": "Basic Wall",
                "Type": "Exterior",
                "Level": "1",
                "FireRating": "2-hour",
                "AssetID": "asset_002",
                "Material": "Concrete",
            },
            {
                "ElementID": "unique_id",
                "Category": "Wall",
                "Family": "Basic Wall",
                "Type": "Exterior",
                "Level": "1",
                "FireRating": "2-hour",
                "AssetID": "asset_003",
                "Material": "Concrete",
            },
        ]
        report = validator.validate_elements(elements)

        assert report.total_elements == 3
        assert report.non_compliant_elements == 1
        assert report.compliance_percentage == 66.66666666666666

    def test_validate_whitespace_only_fields(self, tmp_path):
        """Test validation with whitespace-only fields."""
        config_file = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category"],
            "category_rules": {},
            "severity_levels": {},
        }
        with config_file.open("w") as f:
            json.dump(config, f)

        config = RuleConfig(config_file)
        validator = BIMValidator(config)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            writer = csv.DictWriter(f, fieldnames=["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"])
            writer.writeheader()
            writer.writerow({
                "ElementID": "  ",
                "Category": "Wall",
                "Family": "Basic Wall",
                "Type": "Exterior",
                "Level": "1",
                "FireRating": "2-hour",
                "AssetID": "asset_001",
                "Material": "Concrete",
            })
            temp_path = Path(f.name)

        try:
            parser = BIMParser()
            elements = parser.parse_csv(temp_path)
            report = validator.validate_elements(elements)

            assert report.total_elements == 1
            assert report.non_compliant_elements == 1
        finally:
            temp_path.unlink()

    def test_validate_duplicate_asset_id_detection(self, tmp_path):
        """Test duplicate AssetID detection."""
        config_file = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category"],
            "category_rules": {},
            "severity_levels": {},
        }
        with config_file.open("w") as f:
            json.dump(config, f)

        config = RuleConfig(config_file)
        validator = BIMValidator(config)
        elements = [
            {
                "ElementID": "element_001",
                "Category": "Wall",
                "Family": "Basic Wall",
                "Type": "Exterior",
                "Level": "1",
                "FireRating": "2-hour",
                "AssetID": "shared_asset",
                "Material": "Concrete",
            },
            {
                "ElementID": "element_002",
                "Category": "Wall",
                "Family": "Basic Wall",
                "Type": "Exterior",
                "Level": "1",
                "FireRating": "2-hour",
                "AssetID": "shared_asset",
                "Material": "Concrete",
            },
        ]
        report = validator.validate_elements(elements)

        assert report.total_elements == 2
        assert report.non_compliant_elements == 1

    def test_validate_info_level_violations(self, tmp_path):
        """Test validation with info-level violations."""
        config_file = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category"],
            "category_rules": {},
            "severity_levels": {},
        }
        with config_file.open("w") as f:
            json.dump(config, f)

        config = RuleConfig(config_file)
        validator = BIMValidator(config)
        elements = [
            {
                "ElementID": "test_001",
                "Category": "Wall",
                "Family": "Basic Wall",
                "Type": "Exterior",
                "Level": "1",
                "FireRating": "2-hour",
                "AssetID": "asset_001",
                "Material": "Concrete",
            }
        ]
        report = validator.validate_elements(elements)

        assert report.total_elements == 1
        assert report.compliant_elements == 1
        assert report.info_violations == 0