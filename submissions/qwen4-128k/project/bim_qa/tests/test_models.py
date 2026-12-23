"""Tests for models module."""

import pytest
from bim_qa.models import Severity, Violation, ElementValidationResult, CategoryStats, ValidationReport


class TestSeverity:
    """Tests for Severity enum."""

    def test_severity_values(self):
        """Test severity enum values."""
        assert Severity.CRITICAL.value == "Critical"
        assert Severity.WARNING.value == "Warning"
        assert Severity.INFO.value == "Info"

    def test_severity_string_representation(self):
        """Test severity string representation."""
        assert str(Severity.CRITICAL) == "Critical"
        assert str(Severity.WARNING) == "Warning"
        assert str(Severity.INFO) == "Info"


class TestViolation:
    """Tests for Violation dataclass."""

    def test_violation_to_dict(self):
        """Test violation to dictionary conversion."""
        violation = Violation(
            element_id="WALL_001",
            rule="invalid_fire_rating",
            message="Invalid fire rating",
            severity=Severity.CRITICAL,
            field="FireRating",
        )

        result = violation.to_dict()

        assert result["element_id"] == "WALL_001"
        assert result["rule"] == "invalid_fire_rating"
        assert result["message"] == "Invalid fire rating"
        assert result["severity"] == "Critical"
        assert result["field"] == "FireRating"

    def test_violation_with_null_field(self):
        """Test violation with null field."""
        violation = Violation(
            element_id="WALL_001",
            rule="general",
            message="General error",
            severity=Severity.WARNING,
            field=None,
        )

        result = violation.to_dict()

        assert result["field"] is None


class TestElementValidationResult:
    """Tests for ElementValidationResult dataclass."""

    def test_element_result_to_dict(self):
        """Test element result to dictionary conversion."""
        result = ElementValidationResult(
            element_id="WALL_001",
            is_compliant=True,
            violations=[],
        )

        result_dict = result.to_dict()

        assert result_dict["element_id"] == "WALL_001"
        assert result_dict["is_compliant"] is True
        assert result_dict["violations"] == []

    def test_element_result_with_violations(self):
        """Test element result with violations."""
        violation = Violation(
            element_id="WALL_001",
            rule="invalid_fire_rating",
            message="Invalid fire rating",
            severity=Severity.CRITICAL,
            field="FireRating",
        )

        result = ElementValidationResult(
            element_id="WALL_001",
            is_compliant=False,
            violations=[violation],
        )

        result_dict = result.to_dict()

        assert result_dict["is_compliant"] is False
        assert len(result_dict["violations"]) == 1
        assert result_dict["violations"][0]["rule"] == "invalid_fire_rating"


class TestCategoryStats:
    """Tests for CategoryStats dataclass."""

    def test_category_stats_compliance_percentage(self):
        """Test compliance percentage calculation."""
        stats = CategoryStats(
            category="Wall",
            total_elements=10,
            compliant_elements=8,
            critical_violations=2,
            warning_violations=0,
            info_violations=0,
        )

        assert stats.compliance_percentage == 80.0

    def test_category_stats_zero_total(self):
        """Test compliance percentage for zero elements."""
        stats = CategoryStats(
            category="Wall",
            total_elements=0,
            compliant_elements=0,
            critical_violations=0,
            warning_violations=0,
            info_violations=0,
        )

        assert stats.compliance_percentage is None

    def test_category_stats_to_dict(self):
        """Test category stats to dictionary conversion."""
        stats = CategoryStats(
            category="Wall",
            total_elements=5,
            compliant_elements=3,
            critical_violations=2,
            warning_violations=0,
            info_violations=0,
        )

        result = stats.to_dict()

        assert result["category"] == "Wall"
        assert result["total_elements"] == 5
        assert result["compliant_elements"] == 3
        assert result["critical_violations"] == 2
        assert result["compliance_percentage"] == 60.0


class TestValidationReport:
    """Tests for ValidationReport dataclass."""

    def test_validation_report_compliance_percentage(self):
        """Test overall compliance percentage calculation."""
        report = ValidationReport(
            total_elements=10,
            compliant_elements=8,
            non_compliant_elements=2,
            critical_violations=2,
            warning_violations=0,
            info_violations=0,
            category_stats={},
            element_results=[],
        )

        assert report.compliance_percentage == 80.0

    def test_validation_report_zero_total(self):
        """Test compliance percentage for zero elements."""
        report = ValidationReport(
            total_elements=0,
            compliant_elements=0,
            non_compliant_elements=0,
            critical_violations=0,
            warning_violations=0,
            info_violations=0,
            category_stats={},
            element_results=[],
        )

        assert report.compliance_percentage is None

    def test_validation_report_to_dict(self):
        """Test validation report to dictionary conversion."""
        report = ValidationReport(
            total_elements=5,
            compliant_elements=3,
            non_compliant_elements=2,
            critical_violations=1,
            warning_violations=2,
            info_violations=0,
            category_stats={},
            element_results=[],
        )

        result = report.to_dict()

        assert result["total_elements"] == 5
        assert result["compliant_elements"] == 3
        assert result["non_compliant_elements"] == 2
        assert result["critical_violations"] == 1
        assert result["warning_violations"] == 2
        assert result["info_violations"] == 0
        assert result["compliance_percentage"] == 60.0