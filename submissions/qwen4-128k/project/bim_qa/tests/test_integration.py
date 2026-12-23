"""Tests for integration scenarios."""

import pytest
import json
import csv
from pathlib import Path
from bim_qa.parser import BIMParser
from bim_qa.validator import BIMValidator
from bim_qa.reporter import BIMReporter
from bim_qa.config import RuleConfig


class TestIntegration:
    """Integration tests for complete validation workflow."""

    def test_complete_workflow(self, tmp_path):
        """Test complete validation workflow from CSV to report."""
        # Create input CSV
        input_file = tmp_path / "elements.csv"
        with input_file.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"])
            writer.writeheader()
            writer.writerow({
                "ElementID": "WALL_001",
                "Category": "Wall",
                "Family": "Basic Wall",
                "Type": "Exterior",
                "Level": "1",
                "FireRating": "2-hour",
                "AssetID": "ASSET_001",
                "Material": "Concrete",
            })

        # Create config
        config_file = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"],
            "category_rules": {
                "Wall": {
                    "required_fields": ["FireRating", "Material"],
                    "valid_fire_ratings": ["1-hour", "2-hour", "4-hour"],
                },
            },
            "severity_levels": {
                "missing_required_field": "Critical",
                "invalid_fire_rating": "Critical",
                "invalid_level": "Critical",
            },
        }
        with config_file.open("w") as f:
            json.dump(config, f)

        # Parse elements
        parser = BIMParser()
        elements = parser.parse_csv(input_file)

        assert len(elements) == 1

        # Validate elements
        config = RuleConfig(config_file)
        validator = BIMValidator(config)
        report = validator.validate_elements(elements)

        assert report.total_elements == 1
        assert report.compliant_elements == 1
        assert report.non_compliant_elements == 0

        # Generate reports
        output_dir = tmp_path / "output"
        output_dir.mkdir()

        csv_output = output_dir / "report.csv"
        reporter = BIMReporter()
        reporter.generate_csv_report(report, csv_output)

        assert csv_output.exists()
        assert csv_output.stat().st_size > 0

        json_output = output_dir / "report.json"
        reporter.generate_json_report(report, json_output)

        assert json_output.exists()
        assert json_output.stat().st_size > 0

        # Verify JSON report content
        with json_output.open("r") as f:
            report_data = json.load(f)

        assert "total_elements" in report_data
        assert "compliance_percentage" in report_data
        assert "category_stats" in report_data

    def test_workflow_with_invalid_data(self, tmp_path):
        """Test workflow with invalid data."""
        # Create input CSV with invalid data
        input_file = tmp_path / "elements.csv"
        with input_file.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"])
            writer.writeheader()
            writer.writerow({
                "ElementID": "",
                "Category": "Wall",
                "Family": "",
                "Type": "",
                "Level": "",
                "FireRating": "invalid-rating",
                "AssetID": "",
                "Material": "",
            })

        # Create config
        config_file = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"],
            "category_rules": {},
            "severity_levels": {
                "missing_required_field": "Critical",
            },
        }
        with config_file.open("w") as f:
            json.dump(config, f)

        # Parse and validate
        parser = BIMParser()
        elements = parser.parse_csv(input_file)

        config = RuleConfig(config_file)
        validator = BIMValidator(config)
        report = validator.validate_elements(elements)

        # Should non-compliant
        assert report.total_elements == 1
        assert report.compliant_elements == 0
        assert report.non_compliant_elements == 1

        # Should be non-compliant
        assert report.compliance_percentage == 0.0

    def test_duplicate_detection_workflow(self, tmp_path):
        """Test duplicate detection in workflow."""
        # Create input CSV with duplicates
        input_file = tmp_path / "elements.csv"
        with input_file.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"])
            writer.writeheader()
            writer.writerows([
                {
                    "ElementID": "DUPLICATE_001",
                    "Category": "Wall",
                    "Family": "Basic Wall",
                    "Type": "Exterior",
                    "Level": "1",
                    "FireRating": "2-hour",
                    "AssetID": "ASSET_001",
                    "Material": "Concrete",
                },
                {
                    "ElementID": "DUPLICATE_001",
                    "Category": "Wall",
                    "Family": "Basic Wall",
                    "Type": "Exterior",
                    "Level": "1",
                    "FireRating": "2-hour",
                    "AssetID": "ASSET_002",
                    "Material": "Concrete",
                },
            ])

        # Create config
        config_file = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"],
            "category_rules": {},
            "severity_levels": {
                "missing_required_field": "Critical",
            },
        }
        with config_file.open("w") as f:
            json.dump(config, f)

        # Parse and validate
        parser = BIMParser()
        elements = parser.parse_csv(input_file)

        config = RuleConfig(config_file)
        validator = BIMValidator(config)
        report = validator.validate_elements(elements)

        # Should non-compliant
        assert report.total_elements == 2
        assert report.compliant_elements == 1
        assert report.non_compliant_elements == 1
        # Overall compliance should be 50%
        assert report.compliance_percentage == 50.0

    def test_mixed_valid_invalid_workflow(self, tmp_path):
        """Test workflow with mixed valid and invalid elements."""
        # Create input CSV
        input_file = tmp_path / "elements.csv"
        with input_file.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"])
            writer.writeheader()
            writer.writerows([
                {
                    "ElementID": "VALID_001",
                    "Category": "Wall",
                    "Family": "Basic Wall",
                    "Type": "Exterior",
                    "Level": "1",
                    "FireRating": "2-hour",
                    "AssetID": "ASSET_001",
                    "Material": "Concrete",
                },
                {
                    "ElementID": "INVALID_001",
                    "Category": "Wall",
                    "Family": "",
                    "Type": "",
                    "Level": "1",
                    "FireRating": "invalid-rating",
                    "AssetID": "",
                    "Material": "",
                },
            ])

        # Create config
        config_file = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"],
            "category_rules": {},
            "severity_levels": {
                "missing_required_field": "Critical",
            },
        }
        with config_file.open("w") as f:
            json.dump(config, f)

        # Parse and validate
        parser = BIMParser()
        elements = parser.parse_csv(input_file)

        config = RuleConfig(config_file)
        validator = BIMValidator(config)
        report = validator.validate_elements(elements)

        # Should split compliant and non-compliant
        assert report.total_elements == 2
        assert report.compliant_elements == 1
        assert report.non_compliant_elements == 1
        assert report.compliance_percentage == 50.0

    def test_empty_dataset_workflow(self, tmp_path):
        """Test workflow with empty dataset."""
        # Create empty CSV
        input_file = tmp_path / "empty.csv"
        with input_file.open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"])

        # Create config
        config_file = tmp_path / "rules.json"
        config = {
            "required_fields": ["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"],
            "category_rules": {},
            "severity_levels": {},
        }
        with config_file.open("w") as f:
            json.dump(config, f)

        # Parse and validate
        parser = BIMParser()
        elements = parser.parse_csv(input_file)

        config = RuleConfig(config_file)
        validator = BIMValidator(config)
        report = validator.validate_elements(elements)

        # Should handle empty dataset
        assert report.total_elements == 0
        assert report.compliant_elements == 0
        assert report.non_compliant_elements == 0
        assert report.compliance_percentage is None

        # Generate reports
        output_file = tmp_path / "report.json"
        reporter = BIMReporter()
        reporter.generate_json_report(report, output_file)

        assert output_file.exists()
        with output_file.open("r") as f:
            report_data = json.load(f)

        # Empty dataset should have null compliance
        assert report_data["compliance_percentage"] is None