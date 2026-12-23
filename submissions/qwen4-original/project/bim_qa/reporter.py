"""Report generation module for validation results.

Generates CSV and JSON validation reports with compliance statistics.
"""

import csv
import json
from pathlib import Path
from typing import Any

from .models import ValidationReport, ComplianceResult, Violation, Severity


class ReportError(Exception):
    """Raised when report generation fails."""

    pass


def generate_csv_report(report: ValidationReport, output_path: str | Path) -> None:
    """Generate CSV validation report.

    Args:
        report: ValidationReport instance.
        output_path: Path to write CSV report.

    Raises:
        ReportError: If report cannot be written.
    """
    path = Path(output_path)

    try:
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)

            # Write header
            writer.writerow(
                [
                    "ElementID",
                    "Category",
                    "Family",
                    "Type",
                    "Level",
                    "FireRating",
                    "AssetID",
                    "Material",
                    "Compliant",
                    "Violations",
                    "Severity",
                ]
            )

            # Write data rows
            for result in report.results:
                writer.writerow(
                    [
                        result.element_id,
                        result.category,
                        result.family,
                        result.type_name,
                        result.level,
                        result.fire_rating,
                        result.asset_id,
                        result.material,
                        "Yes" if result.is_compliant else "No",
                        ";".join(v.rule_id for v in result.violations),
                        _get_highest_severity(result.violations),
                    ]
                )

            # Write summary row
            writer.writerow([])
            writer.writerow(["SUMMARY"])
            writer.writerow(["Total Elements", report.total_elements])
            writer.writerow(["Compliant Elements", report.compliant_elements])
            writer.writerow(["Compliance Rate", report.compliance_rate if report.compliance_rate is not None else ""])
            writer.writerow(["Total Violations", report.total_violations])
            writer.writerow([])
            writer.writerow(["Violations by Type"])
            for severity, count in report.violations_by_type.items():
                writer.writerow([severity, count])

    except IOError as e:
        raise ReportError(f"Cannot write CSV report: {e}")
    except Exception as e:
        raise ReportError(f"Report generation failed: {e}")


def generate_json_report(report: ValidationReport, output_path: str | Path) -> None:
    """Generate JSON validation report.

    Args:
        report: ValidationReport instance.
        output_path: Path to write JSON report.

    Raises:
        ReportError: If report cannot be written.
    """
    path = Path(output_path)

    try:
        report_dict = _report_to_dict(report)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(report_dict, f, indent=2, ensure_ascii=False)

    except IOError as e:
        raise ReportError(f"Cannot write JSON report: {e}")
    except Exception as e:
        raise ReportError(f"Report generation failed: {e}")


def _report_to_dict(report: ValidationReport) -> dict[str, Any]:
    """Convert ValidationReport to dictionary for JSON serialization.

    Args:
        report: ValidationReport instance.

    Returns:
        Dictionary representation of report.
    """
    return {
        "summary": {
            "total_elements": report.total_elements,
            "compliant_elements": report.compliant_elements,
            "compliance_rate": report.compliance_rate,
            "total_violations": report.total_violations,
            "violations_by_type": report.violations_by_type,
        },
        "results": [_result_to_dict(r) for r in report.results],
    }


def _result_to_dict(result: ComplianceResult) -> dict[str, Any]:
    """Convert ComplianceResult to dictionary.

    Args:
        result: ComplianceResult instance.

    Returns:
        Dictionary representation.
    """
    return {
        "element_id": result.element_id,
        "category": result.category,
        "family": result.family,
        "type": result.type_name,
        "level": result.level,
        "fire_rating": result.fire_rating,
        "asset_id": result.asset_id,
        "material": result.material,
        "compliant": result.is_compliant,
        "violations": [_violation_to_dict(v) for v in result.violations],
    }


def _violation_to_dict(violation: Violation) -> dict[str, Any]:
    """Convert Violation to dictionary.

    Args:
        violation: Violation instance.

    Returns:
        Dictionary representation.
    """
    return {
        "rule_id": violation.rule_id,
        "severity": violation.severity.value,
        "message": violation.message,
        "field_name": violation.field_name,
    }


def _get_highest_severity(violations: list[Violation]) -> str:
    """Get highest severity level from a list of violations.

    Args:
        violations: List of Violation instances.

    Returns:
        Highest severity level as string.
    """
    if not violations:
        return "None"

    highest = Severity.INFO
    for v in violations:
        if v.severity == Severity.WARNING and highest != Severity.CRITICAL:
            highest = Severity.WARNING
        if v.severity == Severity.CRITICAL:
            highest = Severity.CRITICAL

    return highest.value if hasattr(highest, 'value') else str(highest)


def generate_summary_report(report: ValidationReport) -> str:
    """Generate human-readable summary report.

    Args:
        report: ValidationReport instance.

    Returns:
        Formatted summary string.
    """
    lines = [
        "=" * 60,
        "BIM VALIDATION REPORT",
        "=" * 60,
        "",
        f"Total Elements: {report.total_elements}",
        f"Compliant Elements: {report.compliant_elements}",
    ]

    if report.compliance_rate is not None:
        lines.append(f"Compliance Rate: {report.compliance_rate:.1f}%")
    else:
        lines.append("Compliance Rate: N/A (empty dataset)")

    lines.extend(
        [
            f"Total Violations: {report.total_violations}",
            "",
            "Violations by Severity:",
        ]
    )

    for severity, count in sorted(report.violations_by_type.items()):
        lines.append(f"  {severity}: {count}")

    lines.extend(["", "=" * 60])

    return "\n".join(lines)