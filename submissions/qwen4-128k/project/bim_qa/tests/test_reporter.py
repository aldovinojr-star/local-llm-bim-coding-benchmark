"""Tests for reporter module."""

import pytest
import json
import csv
from pathlib import Path
from bim_qa.reporter import BIMReporter
from bim_qa.models import ValidationReport, ElementValidationResult, Violation, Severity, CategoryStats


class TestBIMReporter:
    """Tests for BIMReporter class."""

    def test_generate_csv_report(self, tmp_path):
        """Test CSV report generation."""
        reporter = BIMReporter()
        report = ValidationReport(
            total_elements=3,
            compliant_elements=2,
            non_compliant_elements=1,
            critical_violations=1,
            warning_violations=0,
            info_violations=0,
            category_stats={},
            element_results=[
                ElementValidationResult(
                    element_id="WALL_001",
                    is_compliant=True,
                    violations=[],
                ),
                ElementValidationResult(
                    element_id="WALL_002",
                    is_compliant=True,
                    violations=[],
                ),
                ElementValidationResult(
                    element_id="WALL_003",
                    is_compliant=False,
                    violations=[
                        Violation(
                            element_id="WALL_003",
                            rule="invalid_level",
                            message="Invalid level: '999'",
                            severity=Severity.CRITICAL,
                            field="Level",
                        )
                    ],
                ),
            ],
        )

        output_path = tmp_path / "report.csv"
        reporter.generate_csv_report(report, output_path)

        assert output_path.exists()

        with output_path.open("r") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) > 0
        assert rows[0]["Category"] == "Unknown"

    def test_generate_json_report(self, tmp_path):
        """Test JSON report generation."""
        reporter = BIMReporter()
        report = ValidationReport(
            total_elements=3,
            compliant_elements=2,
            non_compliant_elements=1,
            critical_violations=1,
            warning_violations=0,
            info_violations=0,
            category_stats={},
            element_results=[
                ElementValidationResult(
                    element_id="WALL_001",
                    is_compliant=True,
                    violations=[],
                ),
            ],
        )

        output_path = tmp_path / "report.json"
        reporter.generate_json_report(report, output_path)

        assert output_path.exists()

        with output_path.open("r") as f:
            data = json.load(f)

        assert data["total_elements"] == 3
        assert data["compliant_elements"] == 2
        assert data["non_compliant_elements"] == 1
        assert data["critical_violations"] == 1

    def test_generate_csv_report_empty_dataset(self, tmp_path):
        """Test CSV report generation for empty dataset."""
        reporter = BIMReporter()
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

        output_path = tmp_path / "empty_report.csv"
        reporter.generate_csv_report(report, output_path)

        assert output_path.exists()

        with output_path.open("r") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) == 0

    def test_generate_json_report_empty_dataset(self, tmp_path):
        """Test JSON report generation for empty dataset."""
        reporter = BIMReporter()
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

        output_path = tmp_path / "empty_report.json"
        reporter.generate_json_report(report, output_path)

        assert output_path.exists()

        with output_path.open("r") as f:
            data = json.load(f)

        assert data["total_elements"] == 0
        assert data["compliance_percentage"] is None

    def test_generate_csv_report_with_category_stats(self, tmp_path):
        """Test CSV report generation with category statistics."""
        reporter = BIMReporter()
        report = ValidationReport(
            total_elements=4,
            compliant_elements=3,
            non_compliant_elements=1,
            critical_violations=1,
            warning_violations=0,
            info_violations=0,
            category_stats={
                "Wall": CategoryStats(
                    category="Wall",
                    total_elements=2,
                    compliant_elements=1,
                    critical_violations=1,
                    warning_violations=0,
                    info_violations=0,
                ),
                "Door": CategoryStats(
                    category="Door",
                    total_elements=2,
                    compliant_elements=2,
                    critical_violations=0,
                    warning_violations=0,
                    info_violations=0,
                ),
            },
            element_results=[],
        )

        output_path = tmp_path / "report.csv"
        reporter.generate_csv_report(report, output_path)

        assert output_path.exists()

    def test_generate_json_report_with_violations(self, tmp_path):
        """Test JSON report generation with violation details."""
        reporter = BIMReporter()
        report = ValidationReport(
            total_elements=2,
            compliant_elements=1,
            non_compliant_elements=1,
            critical_violations=1,
            warning_violations=0,
            info_violations=0,
            category_stats={},
            element_results=[
                ElementValidationResult(
                    element_id="WALL_001",
                    is_compliant=True,
                    violations=[],
                ),
                ElementValidationResult(
                    element_id="WALL_002",
                    is_compliant=False,
                    violations=[
                        Violation(
                            element_id="WALL_002",
                            rule="invalid_fire_rating",
                            message="Invalid fire rating",
                            severity=Severity.CRITICAL,
                            field="FireRating",
                        )
                    ],
                ),
            ],
        )

        output_path = tmp_path / "report.json"
        reporter.generate_json_report(report, output_path)

        assert output_path.exists()

        with output_path.open("r") as f:
            data = json.load(f)

        assert len(data["element_results"]) == 2
        assert data["element_results"][1]["is_compliant"] is False
        assert len(data["element_results"][1]["violations"]) == 1