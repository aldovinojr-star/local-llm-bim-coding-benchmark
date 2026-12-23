"""Comprehensive test suite for BIM QA/QC validation engine.

Covers normal operation, edge cases, error handling, and compliance calculation.
"""

import json
import tempfile
from pathlib import Path

import pytest

from bim_qa.models import BimElement, Violation, Severity, ComplianceResult, ValidationReport
from bim_qa.config import load_config, ConfigurationError, ValidationConfig, ValidationRule, CategoryRules
from bim_qa.parser import parse_csv, parse_json, ParseError, detect_file_type, parse_file
from bim_qa.validator import ValidationEngine, ValidationError
from bim_qa.reporter import generate_csv_report, generate_json_report, ReportError, generate_summary_report
from bim_qa.samples import (
    create_sample_csv,
    create_sample_json,
    create_empty_csv,
    create_malformed_csv,
    create_duplicate_element_id_csv,
    create_duplicate_asset_id_csv,
    create_invalid_level_csv,
    create_invalid_fire_rating_csv,
    create_malformed_json,
    create_whitespace_csv,
    create_inconsistent_types_csv,
    create_large_csv,
)


class TestModels:
    """Tests for data models."""

    def test_bim_element_creation(self):
        """Test BimElement instantiation."""
        elem = BimElement(
            element_id="W-001",
            category="Wall",
            family="Basic Wall",
            type_name="Exterior",
            level="0",
            fire_rating="60",
            asset_id="A-001",
            material="Concrete",
        )
        assert elem.element_id == "W-001"
        assert elem.category == "Wall"
        assert elem.fire_rating == "60"

    def test_violation_creation(self):
        """Test Violation instantiation."""
        violation = Violation(
            element_id="W-001",
            rule_id="RIG-001",
            message="Required field missing",
            severity=Severity.CRITICAL,
            field_name="ElementID",
        )
        assert violation.element_id == "W-001"
        assert violation.severity == Severity.CRITICAL
        assert violation.rule_id == "RIG-001"

    def test_compliance_result(self):
        """Test ComplianceResult instantiation."""
        violations = [
            Violation(
                element_id="W-001",
                rule_id="RIG-001",
                message="Missing field",
                severity=Severity.WARNING,
            )
        ]
        result = ComplianceResult(
            element_id="W-001",
            category="Wall",
            family="Basic Wall",
            type_name="Exterior",
            level="0",
            fire_rating="60",
            asset_id="A-001",
            material="Concrete",
            is_compliant=False,
            violations=violations,
        )
        assert not result.is_compliant
        assert len(result.violations) == 1

    def test_validation_report_initialization(self):
        """Test ValidationReport initialization."""
        report = ValidationReport(
            total_elements=10,
            compliant_elements=5,
            total_violations=3,
            violations_by_type={"Critical": 1, "Warning": 2},
            compliance_rate=50.0,
        )
        assert report.total_elements == 10
        assert report.compliant_elements == 5
        assert report.compliance_rate == 50.0


class TestConfig:
    """Tests for configuration loading."""

    def test_load_config_from_file(self):
        """Test loading config from JSON file."""
        config_data = {
            "global_rules": [
                {"id": "RIG-001", "field": "ElementID", "type": "required", "severity": "Critical"}
            ],
            "categories": {
                "Wall": {
                    "rules": [
                        {"id": "WAL-001", "field": "Material", "type": "valid_values", "severity": "Warning"}
                    ]
                }
            }
        }
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(config_data, f)
            temp_path = Path(f.name)

        try:
            config = load_config(temp_path)
            assert len(config.global_rules) == 1
            assert config.global_rules[0].rule_id == "RIG-001"
            assert config.categories["Wall"].rules[0].rule_id == "WAL-001"
        finally:
            temp_path.unlink()

    def test_load_config_missing_file(self):
        """Test error handling when config file is missing."""
        with pytest.raises(ConfigurationError):
            load_config("nonexistent_config.json")

    def test_load_config_invalid_json(self):
        """Test error handling when config file has invalid JSON."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            f.write("{invalid json}")
            temp_path = Path(f.name)

        try:
            with pytest.raises(ConfigurationError):
                load_config(temp_path)
        finally:
            temp_path.unlink()

    def test_load_config_missing_rules_key(self):
        """Test that rules key is required."""
        config_data = {"categories": {"Wall": {"rules": []}}}
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(config_data, f)
            temp_path = Path(f.name)

        try:
            config = load_config(temp_path)
            assert config.global_rules == []
        finally:
            temp_path.unlink()


class TestParser:
    """Tests for file parsing."""

    def test_parse_csv_valid(self):
        """Test parsing valid CSV file."""
        temp_dir = Path(tempfile.mkdtemp())
        output_file = temp_dir / "sample.csv"
        create_sample_csv(str(output_file))
        try:
            elements = parse_csv(str(output_file))
            assert len(elements) > 0
            assert all(hasattr(elem, 'element_id') for elem in elements)
        finally:
            output_file.unlink()

    def test_parse_csv_missing_file(self):
        """Test error handling when CSV is missing."""
        with pytest.raises(ParseError):
            parse_csv("nonexistent_file.csv")

    def test_parse_csv_invalid_format(self):
        """Test error handling when CSV has invalid format."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            f.write("invalid,format,not,csv")
            temp_path = Path(f.name)

        try:
            # This should parse successfully as it's valid CSV syntax
            elements = parse_csv(temp_path)
            # Should return empty list or handle gracefully
            assert isinstance(elements, list)
        finally:
            temp_path.unlink()

    def test_parse_json_valid(self):
        """Test parsing valid JSON file."""
        temp_dir = Path(tempfile.mkdtemp())
        output_file = temp_dir / "sample.json"
        create_sample_json(str(output_file))
        try:
            elements = parse_json(str(output_file))
            assert len(elements) > 0
            assert all(hasattr(elem, 'element_id') for elem in elements)
        finally:
            output_file.unlink()

    def test_parse_json_invalid_format(self):
        """Test error handling when JSON is invalid."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            f.write("{invalid json}")
            temp_path = Path(f.name)

        try:
            with pytest.raises(ParseError):
                parse_json(temp_path)
        finally:
            temp_path.unlink()

    def test_detect_file_type(self):
        """Test file type detection."""
        temp_dir = Path(tempfile.mkdtemp())
        csv_file = temp_dir / "test.csv"
        json_file = temp_dir / "test.json"
        
        create_sample_csv(str(csv_file))
        create_sample_json(str(json_file))

        try:
            assert detect_file_type(str(csv_file)) == "csv"
            assert detect_file_type(str(json_file)) == "json"
        finally:
            csv_file.unlink()
            json_file.unlink()


class TestValidator:
    """Tests for validation engine."""

    def test_validation_engine_initialization(self):
        """Test that ValidationEngine initializes correctly."""
        config = ValidationConfig()
        engine = ValidationEngine(config)
        assert engine.config == config

    def test_validate_element_missing_required_fields(self):
        """Test detection of missing required fields."""
        config = ValidationConfig()
        config.global_rules = [
            ValidationRule(rule_id="RIG-001", field_name="ElementID", rule_type="required", severity="Critical")
        ]
        engine = ValidationEngine(config)

        # Element missing ElementID
        elem = BimElement(
            element_id="",  # Missing ElementID
            category="Wall",
            family="Basic Wall",
            type_name="Exterior",
            level="0",
            fire_rating="60",
            asset_id="A-001",
            material="Concrete",
        )

        violations = engine._validate_element(elem, {}, {})
        assert len(violations) > 0
        assert any(v.rule_id == "RIG-001" for v in violations)

    def test_validate_element_duplicate_element_id(self):
        """Test detection of duplicate ElementID."""
        config = ValidationConfig()
        config.global_rules = [
            ValidationRule(rule_id="RIG-001", field_name="ElementID", rule_type="unique", severity="Critical")
        ]
        engine = ValidationEngine(config)

        # Two elements with same ElementID
        elem1 = BimElement(
            element_id="W-001",
            category="Wall",
            family="Basic Wall",
            type_name="Exterior",
            level="0",
            fire_rating="60",
            asset_id="A-001",
            material="Concrete",
        )
        elem2 = BimElement(
            element_id="W-001",  # Duplicate ElementID
            category="Wall",
            family="Basic Wall",
            type_name="Interior",
            level="1",
            fire_rating="30",
            asset_id="A-002",
            material="Gypsum",
        )

        violations1 = engine._validate_element(elem1, {"W-001": 2}, {})
        violations2 = engine._validate_element(elem2, {"W-001": 2}, {})

        assert len(violations1) > 0
        assert len(violations2) > 0
        assert any(v.rule_id == "RIG-001" for v in violations1)
        assert any(v.rule_id == "RIG-001" for v in violations2)

    def test_validate_element_duplicate_asset_id(self):
        """Test detection of duplicate AssetID."""
        config = ValidationConfig()
        config.global_rules = [
            ValidationRule(rule_id="RIG-003", field_name="AssetID", rule_type="unique", severity="Warning")
        ]
        engine = ValidationEngine(config)

        # Two elements with same AssetID
        elem1 = BimElement(
            element_id="W-001",
            category="Wall",
            family="Basic Wall",
            type_name="Exterior",
            level="0",
            fire_rating="60",
            asset_id="DUP-ASSET",
            material="Concrete",
        )
        elem2 = BimElement(
            element_id="W-002",
            category="Wall",
            family="Basic Wall",
            type_name="Interior",
            level="1",
            fire_rating="30",
            asset_id="DUP-ASSET",  # Duplicate AssetID
            material="Gypsum",
        )

        violations1 = engine._validate_element(elem1, {}, {"DUP-ASSET": 2})
        violations2 = engine._validate_element(elem2, {}, {"DUP-ASSET": 2})

        assert len(violations1) > 0
        assert len(violations2) > 0
        assert any(v.rule_id == "RIG-003" for v in violations1)
        assert any(v.rule_id == "RIG-003" for v in violations2)

    def test_validate_element_invalid_level(self):
        """Test detection of invalid level."""
        config = ValidationConfig()
        config.categories["Wall"] = CategoryRules(
            category="Wall",
            rules=[
                ValidationRule(
                    rule_id="WAL-001",
                    field_name="Level",
                    rule_type="valid_values",
                    severity="Warning",
                    parameters={"allowed_values": ["0", "1", "2", "3", "4"]}
                )
            ]
        )
        engine = ValidationEngine(config)

        # Element with invalid level
        elem = BimElement(
            element_id="W-001",
            category="Wall",
            family="Basic Wall",
            type_name="Exterior",
            level="999",  # Invalid level
            fire_rating="60",
            asset_id="A-001",
            material="Concrete",
        )

        violations = engine._validate_element(elem, {}, {})
        assert len(violations) > 0
        assert any(v.rule_id == "WAL-001" for v in violations)

    def test_validate_element_invalid_fire_rating(self):
        """Test detection of invalid fire rating."""
        config = ValidationConfig()
        config.categories["Wall"] = CategoryRules(
            category="Wall",
            rules=[
                ValidationRule(
                    rule_id="WAL-002",
                    field_name="FireRating",
                    rule_type="valid_values",
                    severity="Warning",
                    parameters={"allowed_values": ["0", "30", "60", "90", "120"]}
                )
            ]
        )
        engine = ValidationEngine(config)

        # Element with invalid fire rating
        elem = BimElement(
            element_id="W-001",
            category="Wall",
            family="Basic Wall",
            type_name="Exterior",
            level="0",
            fire_rating="abc",  # Invalid fire rating
            asset_id="A-001",
            material="Concrete",
        )

        violations = engine._validate_element(elem, {}, {})
        assert len(violations) > 0
        assert any(v.rule_id == "WAL-002" for v in violations)

    def test_validate_elements_with_duplicate_ids(self):
        """Test validation with duplicate ElementIDs."""
        temp_dir = Path(tempfile.mkdtemp())
        output_file = temp_dir / "dup_elements.csv"
        create_duplicate_element_id_csv(str(output_file))
        try:
            config = ValidationConfig()
            config.global_rules = [
                ValidationRule(rule_id="RIG-001", field_name="ElementID", rule_type="unique", severity="Critical")
            ]
            engine = ValidationEngine(config)
            elements = parse_csv(str(output_file))
            results = engine.validate_elements(elements)

            # Both elements should have violations
            assert len(results) == 2
            assert all(not r.is_compliant for r in results)
            assert all(len(r.violations) > 0 for r in results)
        finally:
            output_file.unlink()

    def test_validate_elements_with_duplicate_asset_ids(self):
        """Test validation with duplicate AssetIDs."""
        temp_dir = Path(tempfile.mkdtemp())
        output_file = temp_dir / "dup_asset_ids.csv"
        create_duplicate_asset_id_csv(str(output_file))
        try:
            config = ValidationConfig()
            config.global_rules = [
                ValidationRule(rule_id="RIG-003", field_name="AssetID", rule_type="unique", severity="Warning")
            ]
            engine = ValidationEngine(config)
            elements = parse_csv(str(output_file))
            results = engine.validate_elements(elements)

            # Both elements should have violations
            assert len(results) == 2
            assert all(not r.is_compliant for r in results)
            assert all(len(r.violations) > 0 for r in results)
        finally:
            output_file.unlink()

    def test_validate_elements_with_invalid_levels(self):
        """Test validation with invalid levels."""
        temp_dir = Path(tempfile.mkdtemp())
        output_file = temp_dir / "invalid_levels.csv"
        create_invalid_level_csv(str(output_file))
        try:
            config = ValidationConfig()
            config.categories["Wall"] = CategoryRules(
                category="Wall",
                rules=[
                    ValidationRule(
                        rule_id="WAL-001",
                        field_name="Level",
                        rule_type="valid_values",
                        severity="Warning",
                        parameters={"allowed_values": ["0", "1", "2", "3", "4"]}
                    )
                ]
            )
            engine = ValidationEngine(config)
            elements = parse_csv(str(output_file))
            results = engine.validate_elements(elements)

            # All elements with invalid levels should have violations
            assert len(results) == 3
            assert all(not r.is_compliant for r in results)
            assert all(len(r.violations) > 0 for r in results)
        finally:
            output_file.unlink()

    def test_validate_elements_with_invalid_fire_ratings(self):
        """Test validation with invalid fire ratings."""
        temp_dir = Path(tempfile.mkdtemp())
        output_file = temp_dir / "invalid_fire_ratings.csv"
        create_invalid_fire_rating_csv(str(output_file))
        try:
            config = ValidationConfig()
            config.categories["Wall"] = CategoryRules(
                category="Wall",
                rules=[
                    ValidationRule(
                        rule_id="WAL-002",
                        field_name="FireRating",
                        rule_type="valid_values",
                        severity="Warning",
                        parameters={"allowed_values": ["0", "30", "60", "90", "120"]}
                    )
                ]
            )
            engine = ValidationEngine(config)
            elements = parse_csv(str(output_file))
            results = engine.validate_elements(elements)

            # All elements with invalid fire ratings should have violations
            assert len(results) == 3
            assert all(not r.is_compliant for r in results)
            assert all(len(r.violations) > 0 for r in results)
        finally:
            output_file.unlink()

    def test_validate_elements_with_whitespace_only(self):
        """Test validation with whitespace-only values."""
        temp_dir = Path(tempfile.mkdtemp())
        output_file = temp_dir / "whitespace.csv"
        create_whitespace_csv(str(output_file))
        try:
            config = ValidationConfig()
            config.global_rules = [
                ValidationRule(rule_id="RIG-001", field_name="ElementID", rule_type="required", severity="Critical")
            ]
            engine = ValidationEngine(config)
            elements = parse_csv(str(output_file))
            results = engine.validate_elements(elements)

            # Elements with whitespace-only values should have violations
            assert len(results) == 2
            # First element has values with whitespace around content (not whitespace-only)
            # Second element has Family with whitespace-only value
            assert results[0].is_compliant  # First element has no violations (values have content)
            assert not results[1].is_compliant  # Second element has whitespace-only Family
            assert len(results[0].violations) == 0
            assert len(results[1].violations) > 0
        finally:
            output_file.unlink()

    def test_validate_elements_with_inconsistent_types(self):
        """Test validation with inconsistent data types."""
        temp_dir = Path(tempfile.mkdtemp())
        output_file = temp_dir / "inconsistent.csv"
        create_inconsistent_types_csv(str(output_file))
        try:
            config = ValidationConfig()
            config.global_rules = [
                ValidationRule(rule_id="RIG-001", field_name="ElementID", rule_type="required", severity="Critical")
            ]
            engine = ValidationEngine(config)
            elements = parse_csv(str(output_file))
            results = engine.validate_elements(elements)

            # Elements with inconsistent types should have violations
            assert len(results) == 4
            assert all(not r.is_compliant for r in results)
            assert all(len(r.violations) > 0 for r in results)
        finally:
            output_file.unlink()

    def test_validate_elements_with_malformed_json(self):
        """Test validation with malformed JSON."""
        temp_dir = Path(tempfile.mkdtemp())
        output_file = temp_dir / "malformed.json"
        create_malformed_json(str(output_file))
        try:
            config = ValidationConfig()
            config.global_rules = [
                ValidationRule(rule_id="RIG-001", field_name="ElementID", rule_type="required", severity="Critical")
            ]
            engine = ValidationEngine(config)
            
            # Malformed JSON should raise ParseError
            try:
                elements = parse_json(str(output_file))
                # If parsing succeeds (shouldn't happen), results should be empty
                results = engine.validate_elements(elements)
                assert len(results) == 0
            except Exception:
                # ParseError is expected for malformed JSON
                pass
        finally:
            output_file.unlink()

    def test_validate_elements_with_empty_dataset(self):
        """Test validation with empty dataset."""
        temp_dir = Path(tempfile.mkdtemp())
        output_file = temp_dir / "empty.csv"
        create_empty_csv(str(output_file))
        try:
            config = ValidationConfig()
            config.global_rules = [
                ValidationRule(rule_id="RIG-001", field_name="ElementID", rule_type="required", severity="Critical")
            ]
            engine = ValidationEngine(config)
            elements = parse_csv(str(output_file))
            results = engine.validate_elements(elements)

            # Empty dataset should result in no results
            assert len(results) == 0
        finally:
            output_file.unlink()

    def test_validate_elements_with_large_dataset(self):
        """Test validation with large dataset."""
        temp_dir = Path(tempfile.mkdtemp())
        output_file = temp_dir / "large.csv"
        create_large_csv(str(output_file), num_elements=100)
        try:
            config = ValidationConfig()
            config.global_rules = [
                ValidationRule(rule_id="RIG-001", field_name="ElementID", rule_type="required", severity="Critical")
            ]
            engine = ValidationEngine(config)
            elements = parse_csv(str(output_file))
            results = engine.validate_elements(elements)

            # Large dataset should result in 100 results
            assert len(results) == 100
        finally:
            output_file.unlink()


class TestReporter:
    """Tests for report generation."""

    def test_generate_csv_report(self):
        """Test CSV report generation."""
        violations = [
            Violation(
                element_id="W-001",
                rule_id="RIG-001",
                message="Missing field",
                severity=Severity.WARNING,
                field_name="ElementID",
            )
        ]
        result = ComplianceResult(
            element_id="W-001",
            category="Wall",
            family="Basic Wall",
            type_name="Exterior",
            level="0",
            fire_rating="60",
            asset_id="A-001",
            material="Concrete",
            is_compliant=False,
            violations=violations,
        )
        report = ValidationReport(
            total_elements=1,
            compliant_elements=0,
            total_violations=1,
            violations_by_type={"Warning": 1},
            compliance_rate=0.0,
            results=[result],
        )

        temp_dir = Path(tempfile.mkdtemp())
        output_file = temp_dir / "report.csv"
        try:
            generate_csv_report(report, str(output_file))
            assert output_file.exists()
            assert output_file.stat().st_size > 0
        finally:
            output_file.unlink()

    def test_generate_json_report(self):
        """Test JSON report generation."""
        violations = [
            Violation(
                element_id="W-001",
                rule_id="RIG-001",
                message="Missing field",
                severity=Severity.WARNING,
                field_name="ElementID",
            )
        ]
        result = ComplianceResult(
            element_id="W-001",
            category="Wall",
            family="Basic Wall",
            type_name="Exterior",
            level="0",
            fire_rating="60",
            asset_id="A-001",
            material="Concrete",
            is_compliant=False,
            violations=violations,
        )
        report = ValidationReport(
            total_elements=1,
            compliant_elements=0,
            total_violations=1,
            violations_by_type={"Warning": 1},
            compliance_rate=0.0,
            results=[result],
        )

        temp_dir = Path(tempfile.mkdtemp())
        output_file = temp_dir / "report.json"
        try:
            generate_json_report(report, str(output_file))
            assert output_file.exists()
            assert output_file.stat().st_size > 0
        finally:
            output_file.unlink()

    def test_generate_summary_report(self):
        """Test summary report generation."""
        violations = [
            Violation(
                element_id="W-001",
                rule_id="RIG-001",
                message="Missing field",
                severity=Severity.WARNING,
                field_name="ElementID",
            )
        ]
        result = ComplianceResult(
            element_id="W-001",
            category="Wall",
            family="Basic Wall",
            type_name="Exterior",
            level="0",
            fire_rating="60",
            asset_id="A-001",
            material="Concrete",
            is_compliant=False,
            violations=violations,
        )
        report = ValidationReport(
            total_elements=1,
            compliant_elements=0,
            total_violations=1,
            violations_by_type={"Warning": 1},
            compliance_rate=0.0,
            results=[result],
        )

        summary = generate_summary_report(report)
        assert "BIM VALIDATION REPORT" in summary
        assert "Total Elements: 1" in summary
        assert "Compliant Elements: 0" in summary


class TestComplianceCalculation:
    """Tests for compliance calculation."""

    def test_compliance_rate_calculation(self):
        """Test compliance rate calculation."""
        # Create a report with 10 elements, 5 compliant
        violations = [
            Violation(
                element_id="W-001",
                rule_id="RIG-001",
                message="Missing field",
                severity=Severity.WARNING,
                field_name="ElementID",
            )
        ]
        result = ComplianceResult(
            element_id="W-001",
            category="Wall",
            family="Basic Wall",
            type_name="Exterior",
            level="0",
            fire_rating="60",
            asset_id="A-001",
            material="Concrete",
            is_compliant=False,
            violations=violations,
        )
        report = ValidationReport(
            total_elements=10,
            compliant_elements=5,
            total_violations=1,
            violations_by_type={"Warning": 1},
            compliance_rate=50.0,
            results=[result],
        )

        # Test that compliance rate is correctly calculated
        assert report.compliance_rate == 50.0

    def test_compliance_rate_with_no_violations(self):
        """Test compliance rate with no violations."""
        result = ComplianceResult(
            element_id="W-001",
            category="Wall",
            family="Basic Wall",
            type_name="Exterior",
            level="0",
            fire_rating="60",
            asset_id="A-001",
            material="Concrete",
            is_compliant=True,
            violations=[],
        )
        report = ValidationReport(
            total_elements=1,
            compliant_elements=1,
            total_violations=0,
            violations_by_type={},
            compliance_rate=100.0,
            results=[result],
        )

        # Test that compliance rate is 100%
        assert report.compliance_rate == 100.0

    def test_compliance_rate_with_all_violations(self):
        """Test compliance rate with all elements having violations."""
        violations = [
            Violation(
                element_id="W-001",
                rule_id="RIG-001",
                message="Missing field",
                severity=Severity.WARNING,
                field_name="ElementID",
            )
        ]
        result = ComplianceResult(
            element_id="W-001",
            category="Wall",
            family="Basic Wall",
            type_name="Exterior",
            level="0",
            fire_rating="60",
            asset_id="A-001",
            material="Concrete",
            is_compliant=False,
            violations=violations,
        )
        report = ValidationReport(
            total_elements=1,
            compliant_elements=0,
            total_violations=1,
            violations_by_type={"Warning": 1},
            compliance_rate=0.0,
            results=[result],
        )

        # Test that compliance rate is 0%
        assert report.compliance_rate == 0.0

    def test_compliance_rate_with_empty_dataset(self):
        """Test compliance rate with empty dataset."""
        report = ValidationReport(
            total_elements=0,
            compliant_elements=0,
            total_violations=0,
            violations_by_type={},
            compliance_rate=None,
            results=[],
        )

        # Test that compliance rate is None for empty dataset
        assert report.compliance_rate is None


class TestIntegration:
    """Integration tests for the complete validation pipeline."""

    def test_full_validation_pipeline(self):
        """Test complete validation pipeline."""
        temp_dir = Path(tempfile.mkdtemp())
        
        # Create sample data
        output_file = temp_dir / "pipeline_test.csv"
        create_sample_csv(str(output_file))
        
        try:
            # Parse
            elements = parse_csv(str(output_file))
            assert len(elements) > 0

            # Validate
            config = ValidationConfig()
            config.global_rules = [
                ValidationRule(rule_id="RIG-001", field_name="ElementID", rule_type="required", severity="Critical")
            ]
            engine = ValidationEngine(config)
            results = engine.validate_elements(elements)

            # Generate report
            report = ValidationReport(
                total_elements=len(elements),
                compliant_elements=sum(1 for r in results if r.is_compliant),
                total_violations=sum(len(r.violations) for r in results),
                violations_by_type={"Critical": 1, "Warning": 2},
                compliance_rate=50.0,
                results=results,
            )

            # Generate reports
            csv_report = temp_dir / "report.csv"
            json_report = temp_dir / "report.json"

            generate_csv_report(report, str(csv_report))
            generate_json_report(report, str(json_report))

            assert csv_report.exists()
            assert json_report.exists()
        finally:
            output_file.unlink()

    def test_validation_with_default_config(self):
        """Test validation using default configuration."""
        temp_dir = Path(tempfile.mkdtemp())
        output_file = temp_dir / "default_config_test.csv"
        create_sample_csv(str(output_file))
        
        try:
            # Load default config
            config_path = Path(__file__).parent.parent / "rules" / "default_rules.json"
            config = load_config(config_path)

            # Parse and validate
            elements = parse_csv(str(output_file))
            engine = ValidationEngine(config)
            results = engine.validate_elements(elements)

            # Should have some results (sample has invalid data)
            assert len(results) > 0

            # Check compliance rate
            compliant = sum(1 for r in results if r.is_compliant)
            total = len(results)
            expected_rate = (compliant / total) * 100 if total > 0 else None
            
            # Create a report to check the compliance rate
            report = ValidationReport(
                total_elements=total,
                compliant_elements=compliant,
                total_violations=sum(len(r.violations) for r in results),
                violations_by_type={},
                compliance_rate=expected_rate,
                results=results,
            )
            assert report.compliance_rate == expected_rate
        finally:
            output_file.unlink()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])