"""Generation of CSV and JSON validation reports.

JSON reports are a single object (see
:meth:`ValidationReport.to_dict`).  The CSV report is a three-section
file separated by blank lines so that compliance and category statistics
live in CSV form too:

1. ``metric,value`` summary rows (empty value for a ``None`` compliance
   percentage, i.e. an empty dataset).
2. ``category,total_elements,...`` category-statistics rows.
3. ``element_id,field,severity,code,message,source_index`` violation rows.
"""

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path

from .errors import BIMInputError
from .models import ValidationReport

logger = logging.getLogger(__name__)


def _format_percentage(value: float | None) -> str:
    """Format a percentage for CSV: ``""`` when ``None`` (empty dataset)."""
    return "" if value is None else f"{value:.2f}"


def write_csv_report(report: ValidationReport, path: str | Path) -> Path:
    """Write ``report`` to ``path`` as a three-section CSV file."""
    file_path = Path(path)
    try:
        handle = file_path.open("w", newline="", encoding="utf-8")
    except OSError as exc:
        raise BIMInputError(f"Cannot write CSV report to: {file_path}") from exc
    with handle:
        writer = csv.writer(handle)
        counts = report.severity_counts
        writer.writerow(["metric", "value"])
        writer.writerow(["source_file", report.source_file or ""])
        writer.writerow(["total_elements", report.total_elements])
        writer.writerow(["compliant_elements", report.compliant_elements])
        writer.writerow(["non_compliant_elements", report.non_compliant_elements])
        writer.writerow(["compliance_percentage", _format_percentage(report.compliance_percentage)])
        writer.writerow(["critical_count", counts["Critical"]])
        writer.writerow(["warning_count", counts["Warning"]])
        writer.writerow(["info_count", counts["Info"]])
        writer.writerow([])

        writer.writerow([
            "category", "total_elements", "compliant_elements",
            "non_compliant_elements", "compliance_percentage",
            "critical_count", "warning_count", "info_count",
        ])
        for stats in report.category_stats:
            writer.writerow([
                stats.category, stats.total_elements, stats.compliant_elements,
                stats.non_compliant_elements,
                _format_percentage(stats.compliance_percentage),
                stats.critical_count, stats.warning_count, stats.info_count,
            ])
        writer.writerow([])

        writer.writerow([
            "element_id", "field", "severity", "code", "message", "source_index",
        ])
        for violation in report.violations:
            writer.writerow([
                violation.element_id, violation.field, violation.severity.value,
                violation.code, violation.message, violation.source_index,
            ])
    logger.info("Wrote CSV report to %s", file_path)
    return file_path


def write_json_report(report: ValidationReport, path: str | Path) -> Path:
    """Write ``report`` to ``path`` as indented JSON (``null`` compliance
    for an empty dataset)."""
    file_path = Path(path)
    try:
        file_path.write_text(
            json.dumps(report.to_dict(), indent=2) + "\n", encoding="utf-8"
        )
    except OSError as exc:
        raise BIMInputError(f"Cannot write JSON report to: {file_path}") from exc
    logger.info("Wrote JSON report to %s", file_path)
    return file_path
