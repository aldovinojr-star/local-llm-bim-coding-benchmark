"""CSV and JSON validation report generation."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from .models import ValidationResult


class ReportError(Exception):
    """Raised when a report cannot be written."""


def _format_compliance(value: float | None) -> str:
    """Format compliance for CSV; empty string when compliance is null."""
    return "" if value is None else f"{value:.2f}"


def write_json_report(result: ValidationResult, output_path: str | Path) -> Path:
    """Write ``result`` as a JSON report. Compliance is null when empty."""
    output_path = Path(output_path)
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", encoding="utf-8") as handle:
            json.dump(result.to_dict(), handle, indent=2, ensure_ascii=False)
            handle.write("\n")
    except OSError as exc:
        raise ReportError(f"Cannot write JSON report to {output_path}: {exc}") from exc
    return output_path


def write_csv_report(result: ValidationResult, output_path: str | Path) -> Path:
    """Write a sectioned CSV report.

    Sections (separated by blank lines, headed by ``# Section`` rows):
    ``# Summary`` (Metric, Value), ``# CategoryStatistics``, and
    ``# Violations``. Compliance percentages are empty when the
    underlying value is null (empty datasets).
    """
    output_path = Path(output_path)
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["# Summary"])
            writer.writerow(["Metric", "Value"])
            writer.writerow(["TotalElements", result.total_elements])
            writer.writerow(["CompliantElements", result.compliant_elements])
            writer.writerow(["NonCompliantElements", result.non_compliant_elements])
            writer.writerow(
                ["CompliancePercentage", _format_compliance(result.compliance_percentage)]
            )
            writer.writerow(["CriticalCount", result.severity_counts.get("Critical", 0)])
            writer.writerow(["WarningCount", result.severity_counts.get("Warning", 0)])
            writer.writerow(["InfoCount", result.severity_counts.get("Info", 0)])
            writer.writerow([])

            writer.writerow(["# CategoryStatistics"])
            writer.writerow(
                [
                    "Category",
                    "TotalElements",
                    "CompliantElements",
                    "NonCompliantElements",
                    "CompliancePercentage",
                    "CriticalCount",
                    "WarningCount",
                    "InfoCount",
                ]
            )
            for name in sorted(result.category_statistics):
                stats = result.category_statistics[name]
                writer.writerow(
                    [
                        stats.category,
                        stats.total,
                        stats.compliant,
                        stats.non_compliant,
                        _format_compliance(stats.compliance_percentage),
                        stats.critical_count,
                        stats.warning_count,
                        stats.info_count,
                    ]
                )
            writer.writerow([])

            writer.writerow(["# Violations"])
            writer.writerow(
                [
                    "ElementID",
                    "RowNumber",
                    "Category",
                    "Field",
                    "Severity",
                    "Code",
                    "Message",
                ]
            )
            for violation in result.violations:
                writer.writerow(
                    [
                        violation.element_id or "",
                        violation.row_number,
                        violation.category or "",
                        violation.field,
                        violation.severity.value,
                        violation.code,
                        violation.message,
                    ]
                )
    except OSError as exc:
        raise ReportError(f"Cannot write CSV report to {output_path}: {exc}") from exc
    return output_path
