"""Report generation (JSON and CSV) from a :class:`ValidationResult`.

JSON report layout::

    {
      "summary": {..., "compliance_percentage": float | null},
      "category_statistics": [{...}, ...],
      "violations": [{...}, ...]
    }

CSV report layout (two plain-CSV sections separated by a blank line):
Section 1 is category statistics plus a ``TOTAL`` row; its
``compliance_percentage`` is empty when the dataset is empty (JSON uses
``null`` for the same case).  Section 2 is one row per violation.
"""

from __future__ import annotations

import csv
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Literal

from .models import ValidationResult

logger = logging.getLogger(__name__)


class ReportError(OSError):
    """Raised when a report cannot be written."""


def build_report(
    result: ValidationResult,
    *,
    input_file: str | Path | None = None,
    config_file: str | Path | None = None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    """Build the JSON-serialisable report dictionary for *result*."""
    summary = result.summary
    return {
        "generated_at": generated_at or datetime.now(timezone.utc).isoformat(),
        "input_file": str(input_file) if input_file is not None else None,
        "config_file": str(config_file) if config_file is not None else None,
        "summary": {
            "total_elements": summary.total_elements,
            "compliant_elements": summary.compliant_elements,
            "non_compliant_elements": summary.non_compliant_elements,
            "compliance_percentage": summary.compliance_percentage,
            "total_violations": summary.total_violations,
            "violations_by_severity": dict(summary.violations_by_severity),
        },
        "category_statistics": [
            {
                "category": stat.category,
                "total_elements": stat.total_elements,
                "compliant_elements": stat.compliant_elements,
                "non_compliant_elements": stat.non_compliant_elements,
                "compliance_percentage": stat.compliance_percentage,
                "total_violations": stat.total_violations,
            }
            for stat in result.category_statistics
        ],
        "violations": [v.to_dict() for v in result.violations],
    }


def _fmt_percentage(value: float | None) -> str:
    """Format a percentage for CSV; empty string when undefined (empty data)."""
    return "" if value is None else str(value)


def write_json_report(path: str | Path, report: dict[str, Any]) -> Path:
    """Write *report* as indented JSON to *path*."""
    output = Path(path)
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    except OSError as exc:
        raise ReportError(f"Could not write JSON report {output}: {exc}") from exc
    logger.info("Wrote JSON report %s", output)
    return output


def write_csv_report(path: str | Path, result: ValidationResult) -> Path:
    """Write the two-section CSV report for *result* to *path*."""
    output = Path(path)
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(
                [
                    "category",
                    "total_elements",
                    "compliant_elements",
                    "non_compliant_elements",
                    "compliance_percentage",
                    "total_violations",
                ]
            )
            for stat in result.category_statistics:
                writer.writerow(
                    [
                        stat.category,
                        stat.total_elements,
                        stat.compliant_elements,
                        stat.non_compliant_elements,
                        _fmt_percentage(stat.compliance_percentage),
                        stat.total_violations,
                    ]
                )
            summary = result.summary
            writer.writerow(
                [
                    "TOTAL",
                    summary.total_elements,
                    summary.compliant_elements,
                    summary.non_compliant_elements,
                    _fmt_percentage(summary.compliance_percentage),
                    summary.total_violations,
                ]
            )
            writer.writerow([])
            writer.writerow(
                ["element_id", "row", "category", "field", "severity", "rule", "message"]
            )
            for violation in result.violations:
                writer.writerow(
                    [
                        violation.element_id or "",
                        violation.row if violation.row is not None else "",
                        violation.category or "",
                        violation.field or "",
                        violation.severity.value,
                        violation.rule,
                        violation.message,
                    ]
                )
    except OSError as exc:
        raise ReportError(f"Could not write CSV report {output}: {exc}") from exc
    logger.info("Wrote CSV report %s", output)
    return output


def generate_reports(
    result: ValidationResult,
    *,
    output_dir: str | Path = "reports",
    prefix: str = "validation_report",
    formats: Iterable[str] = ("csv", "json"),
    input_file: str | Path | None = None,
    config_file: str | Path | None = None,
) -> dict[str, Path]:
    """Write the requested report formats and return ``{format: path}``.

    Raises:
        ValueError: an unknown format was requested.
        ReportError: a report could not be written.
    """
    requested = tuple(formats)
    unknown = set(requested) - {"csv", "json"}
    if unknown:
        raise ValueError(f"Unsupported report format(s): {sorted(unknown)}")
    directory = Path(output_dir)
    written: dict[str, Path] = {}
    if "json" in requested:
        written["json"] = write_json_report(
            directory / f"{prefix}.json",
            build_report(result, input_file=input_file, config_file=config_file),
        )
    if "csv" in requested:
        written["csv"] = write_csv_report(directory / f"{prefix}.csv", result)
    return written


# Re-exported for convenience / typing in callers.
ReportFormat = Literal["csv", "json", "both"]
