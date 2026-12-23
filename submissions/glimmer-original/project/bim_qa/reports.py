"""Report generation: JSON and CSV summaries of a :class:`ValidationResult`.

Compliance is ``compliant / total * 100`` (an element is compliant when it
has no Critical or Warning violations; Info violations do not affect it).
For an empty dataset the JSON report uses ``null`` for
``compliance_percentage`` and the CSV summary leaves the field empty.
"""

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
from typing import Any

from .models import Severity, ValidationResult

logger = logging.getLogger(__name__)

VIOLATION_FIELDS = [
    "element_id", "category", "field", "rule", "severity", "message", "value", "source_index",
]
SUMMARY_FIELDS = [
    "scope", "category", "total_elements", "compliant_elements",
    "compliance_percentage", "critical", "warning", "info",
]


def build_json_report(
    result: ValidationResult, config_file: str | None = None
) -> dict[str, Any]:
    """Build the JSON report dictionary for a validation result."""
    return {
        "source_file": result.source_file,
        "config_file": config_file,
        "summary": {
            "total_elements": result.total_elements,
            "compliant_elements": result.compliant_elements,
            "compliance_percentage": result.compliance_percentage,
            "critical": result.count_by_severity(Severity.CRITICAL),
            "warning": result.count_by_severity(Severity.WARNING),
            "info": result.count_by_severity(Severity.INFO),
            "total_violations": len(result.violations),
        },
        "category_statistics": [
            result.category_statistics[name].to_dict()
            for name in sorted(result.category_statistics)
        ],
        "violations": [violation.to_dict() for violation in result.violations],
        "elements": [
            {
                "element_id": entry.element_id,
                "category": entry.category,
                "source_index": entry.source_index,
                "compliant": entry.compliant,
                "violations": [v.to_dict() for v in entry.violations],
            }
            for entry in result.element_results
        ],
    }


def write_json_report(
    path: str | Path, result: ValidationResult, config_file: str | None = None
) -> Path:
    """Write the JSON report for ``result`` to ``path``."""
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    report = build_json_report(result, config_file=config_file)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    logger.info("Wrote JSON report to %s", output)
    return output


def write_violations_csv(path: str | Path, result: ValidationResult) -> Path:
    """Write one row per violation.  A clean dataset yields a header-only file."""
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=VIOLATION_FIELDS)
        writer.writeheader()
        for violation in result.violations:
            writer.writerow(violation.to_dict())
    logger.info("Wrote %d violation row(s) to %s", len(result.violations), output)
    return output


def _percentage_cell(value: float | None) -> str:
    """Empty string for ``None`` (empty dataset), else a plain number."""
    return "" if value is None else str(value)


def write_summary_csv(path: str | Path, result: ValidationResult) -> Path:
    """Write an overall row followed by one row per category.

    Columns: scope, category, total_elements, compliant_elements,
    compliance_percentage, critical, warning, info.  The overall row uses
    ``scope="overall"`` and an empty category; an empty dataset leaves
    ``compliance_percentage`` empty (no category rows are written).
    """
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=SUMMARY_FIELDS)
        writer.writeheader()
        writer.writerow(
            {
                "scope": "overall",
                "category": "",
                "total_elements": result.total_elements,
                "compliant_elements": result.compliant_elements,
                "compliance_percentage": _percentage_cell(result.compliance_percentage),
                "critical": result.count_by_severity(Severity.CRITICAL),
                "warning": result.count_by_severity(Severity.WARNING),
                "info": result.count_by_severity(Severity.INFO),
            }
        )
        for name in sorted(result.category_statistics):
            stats = result.category_statistics[name]
            writer.writerow(
                {
                    "scope": "category",
                    "category": stats.category,
                    "total_elements": stats.total,
                    "compliant_elements": stats.compliant,
                    "compliance_percentage": _percentage_cell(stats.compliance_percentage),
                    "critical": stats.critical,
                    "warning": stats.warning,
                    "info": stats.info,
                }
            )
    logger.info("Wrote summary CSV to %s", output)
    return output
