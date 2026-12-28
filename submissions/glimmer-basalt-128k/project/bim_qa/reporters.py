"""CSV and JSON validation report writers.

JSON reports are a single ``ValidationReport.to_dict()`` document, so
``compliance_percentage`` is ``null`` for an empty dataset.

CSV reports use one ``record_type`` column so a single file carries
everything: one ``summary`` row, one ``category`` row per category
and one ``violation`` row per finding. In the summary row,
``compliance_percentage`` is left empty for an empty dataset.
"""

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path

from bim_qa.models import Severity, ValidationReport

logger = logging.getLogger(__name__)

CSV_FIELDS = [
    "record_type",
    "category",
    "element_id",
    "field",
    "severity",
    "code",
    "message",
    "compliance_percentage",
    "total",
    "compliant",
]


def _format_percentage(value: float | None) -> str:
    return "" if value is None else f"{value:.2f}"


def write_json_report(report: ValidationReport, path: str | Path) -> None:
    """Write ``report`` as a JSON document to ``path``."""
    path = Path(path)
    if path.parent and str(path.parent) not in ("", "."):
        path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(report.to_dict(), indent=2) + "\n", encoding="utf-8"
    )
    logger.info("Wrote JSON report to %s", path)


def write_csv_report(report: ValidationReport, path: str | Path) -> None:
    """Write ``report`` as a CSV file with summary, category and violation rows."""
    path = Path(path)
    if path.parent and str(path.parent) not in ("", "."):
        path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerow({
            "record_type": "summary",
            "category": "",
            "element_id": "",
            "field": "",
            "severity": "",
            "code": "",
            "message": "",
            "compliance_percentage": _format_percentage(report.compliance_percentage),
            "total": report.total_elements,
            "compliant": report.compliant_elements,
        })
        for stats in report.category_statistics:
            writer.writerow({
                "record_type": "category",
                "category": stats.category,
                "element_id": "",
                "field": "",
                "severity": "",
                "code": "",
                "message": "",
                "compliance_percentage": _format_percentage(stats.compliance_percentage),
                "total": stats.total,
                "compliant": stats.compliant,
            })
        for violation in report.violations:
            writer.writerow({
                "record_type": "violation",
                "category": violation.category or "",
                "element_id": violation.element_id or "",
                "field": violation.field,
                "severity": violation.severity.value,
                "code": violation.code,
                "message": violation.message,
                "compliance_percentage": "",
                "total": "",
                "compliant": "",
            })
    logger.info("Wrote CSV report to %s", path)


def has_critical(report: ValidationReport) -> bool:
    """Return True when the report contains any Critical violation."""
    return any(v.severity is Severity.CRITICAL for v in report.violations)


def has_warning(report: ValidationReport) -> bool:
    """Return True when the report contains any Warning violation."""
    return any(v.severity is Severity.WARNING for v in report.violations)
