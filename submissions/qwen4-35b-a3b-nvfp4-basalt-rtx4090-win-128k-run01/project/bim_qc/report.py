"""Generation of JSON and CSV validation reports.

Outputs:
- ``report.json``  – full machine-readable report (summary, category
  statistics, all violations).
- ``report.csv``   – one row per violation.
- ``summary.csv``  – per-category statistics plus a TOTAL row.

Empty datasets produce ``null`` compliance in JSON and an empty compliance
cell in CSV, as required by the specification.
"""

from __future__ import annotations

import csv
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from bim_qc.models import CategoryStats, ValidationReport, Violation

logger = logging.getLogger(__name__)

VIOLATION_CSV_FIELDS = ["RuleID", "Severity", "ElementID", "Category", "Message"]
SUMMARY_CSV_FIELDS = [
    "Category",
    "TotalElements",
    "CompliantElements",
    "NonCompliantElements",
    "CompliancePercent",
    "Critical",
    "Warning",
    "Info",
]


def write_json_report(report: ValidationReport, path: str | Path) -> Path:
    """Write the full JSON validation report to ``path``.

    Args:
        report: The validation report to serialize.
        path: Destination file path (parent directories are created).

    Returns:
        The resolved output path.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = report.to_json_dict()
    payload["generated_at"] = datetime.now(timezone.utc).isoformat()
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    logger.info("Wrote JSON report to %s", path)
    return path


def write_violations_csv(report: ValidationReport, path: str | Path) -> Path:
    """Write one CSV row per violation to ``path``.

    The header is always written, even when there are no violations.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=VIOLATION_CSV_FIELDS)
        writer.writeheader()
        for violation in report.violations:
            writer.writerow(violation.as_row())
    logger.info("Wrote violations CSV to %s", path)
    return path


def _summary_rows(report: ValidationReport) -> Iterable[dict[str, object]]:
    """Yield summary CSV rows: one per category (sorted) plus a TOTAL row."""
    for category in sorted(report.category_stats):
        row = report.category_stats[category].as_row()
        row["Category"] = category
        yield row
    total = CategoryStats(
        total_elements=report.total_elements,
        compliant_elements=report.compliant_elements,
        critical=sum(1 for v in report.violations if v.severity.value == "Critical"),
        warning=sum(1 for v in report.violations if v.severity.value == "Warning"),
        info=sum(1 for v in report.violations if v.severity.value == "Info"),
    )
    row = total.as_row()
    row["Category"] = "TOTAL"
    yield row


def write_summary_csv(report: ValidationReport, path: str | Path) -> Path:
    """Write per-category statistics and a TOTAL row to ``path``.

    For empty datasets the CompliancePercent cell of the TOTAL row is
    an empty string (never ``0`` or ``None``).
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=SUMMARY_CSV_FIELDS)
        writer.writeheader()
        for row in _summary_rows(report):
            writer.writerow(row)
    logger.info("Wrote summary CSV to %s", path)
    return path


def generate_reports(
    report: ValidationReport, output_dir: str | Path
) -> dict[str, Path]:
    """Write all three report artifacts into ``output_dir``.

    Returns:
        A mapping of artifact name (``json``, ``violations_csv``,
        ``summary_csv``) to the written file path.
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    return {
        "json": write_json_report(report, out / "report.json"),
        "violations_csv": write_violations_csv(report, out / "violations.csv"),
        "summary_csv": write_summary_csv(report, out / "summary.csv"),
    }
