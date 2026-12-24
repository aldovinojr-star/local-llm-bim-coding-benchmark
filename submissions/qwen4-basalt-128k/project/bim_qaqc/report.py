"""Compliance statistics and CSV/JSON report serialisation.

Compliance rule: an element is *compliant* when it has no Critical or
Warning violations.  Info violations never affect compliance.  For empty
datasets the compliance percentage is ``None`` (rendered as ``null`` in JSON
and as an empty cell in CSV).
"""

from __future__ import annotations

import csv
import io
import json
import logging
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from .models import BIMElement, Severity, Violation, severity_rank

logger = logging.getLogger(__name__)

REPORT_VERSION = "1.0"
UNSPECIFIED_CATEGORY = "(unspecified)"


class ReportError(Exception):
    """Raised when a report cannot be written."""


@dataclass(frozen=True)
class CategoryStatistics:
    """Per-category compliance statistics."""

    category: str
    total_elements: int
    compliant_elements: int
    compliance_percent: float | None
    critical: int
    warning: int
    info: int

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation."""
        return {
            "category": self.category,
            "total_elements": self.total_elements,
            "compliant_elements": self.compliant_elements,
            "compliance_percent": self.compliance_percent,
            "critical": self.critical,
            "warning": self.warning,
            "info": self.info,
        }


@dataclass(frozen=True)
class ValidationSummary:
    """Aggregated validation results for a dataset."""

    input_file: str
    generated_at: str
    total_elements: int
    compliant_elements: int
    non_compliant_elements: int
    compliance_percent: float | None
    critical: int
    warning: int
    info: int
    total_violations: int
    categories: tuple[CategoryStatistics, ...]
    violations: tuple[Violation, ...]


def build_report(
    elements: Sequence[BIMElement],
    violations: Sequence[Violation],
    input_file: str = "",
) -> ValidationSummary:
    """Compute compliance statistics from *elements* and *violations*.

    Args:
        elements: The validated dataset (source order).
        violations: Violations produced by the validation engine.
        input_file: Optional label for the source dataset.

    Returns:
        An immutable :class:`ValidationSummary` including overall and
        per-category statistics.
    """
    total = len(elements)
    blocking_ranks = {severity_rank(Severity.CRITICAL), severity_rank(Severity.WARNING)}
    blocked_indices = {
        violation.source_index
        for violation in violations
        if severity_rank(violation.severity) in blocking_ranks
    }
    compliant = sum(
        1 for element in elements if element.source_index not in blocked_indices
    )
    percent = round(compliant / total * 100, 2) if total else None
    severity_counts = Counter(violation.severity for violation in violations)

    by_category: dict[str, list[BIMElement]] = defaultdict(list)
    for element in elements:
        by_category[element.category or UNSPECIFIED_CATEGORY].append(element)

    category_stats: list[CategoryStatistics] = []
    for name in sorted(by_category):
        members = by_category[name]
        indices = {element.source_index for element in members}
        category_violations = [
            violation
            for violation in violations
            if violation.source_index in indices
        ]
        category_blocked = {
            violation.source_index
            for violation in category_violations
            if severity_rank(violation.severity) in blocking_ranks
        }
        category_compliant = len(indices - category_blocked)
        category_percent = (
            round(category_compliant / len(indices) * 100, 2) if indices else None
        )
        counts = Counter(violation.severity for violation in category_violations)
        category_stats.append(
            CategoryStatistics(
                category=name,
                total_elements=len(indices),
                compliant_elements=category_compliant,
                compliance_percent=category_percent,
                critical=counts[Severity.CRITICAL],
                warning=counts[Severity.WARNING],
                info=counts[Severity.INFO],
            )
        )

    return ValidationSummary(
        input_file=input_file,
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        total_elements=total,
        compliant_elements=compliant,
        non_compliant_elements=total - compliant,
        compliance_percent=percent,
        critical=severity_counts[Severity.CRITICAL],
        warning=severity_counts[Severity.WARNING],
        info=severity_counts[Severity.INFO],
        total_violations=len(violations),
        categories=tuple(category_stats),
        violations=tuple(violations),
    )


def summary_to_dict(summary: ValidationSummary) -> dict[str, Any]:
    """Convert a summary into the JSON report structure."""
    return {
        "report_version": REPORT_VERSION,
        "generated_at": summary.generated_at,
        "input_file": summary.input_file,
        "summary": {
            "total_elements": summary.total_elements,
            "compliant_elements": summary.compliant_elements,
            "non_compliant_elements": summary.non_compliant_elements,
            "compliance_percent": summary.compliance_percent,
            "violations": {
                "Critical": summary.critical,
                "Warning": summary.warning,
                "Info": summary.info,
                "Total": summary.total_violations,
            },
        },
        "category_statistics": [
            stats.to_dict() for stats in summary.categories
        ],
        "violations": [violation.to_dict() for violation in summary.violations],
    }


def write_json_report(summary: ValidationSummary, path: str | Path) -> Path:
    """Write the JSON validation report to *path*.

    Raises:
        ReportError: If the file cannot be written.
    """
    target = Path(path)
    try:
        target.write_text(
            json.dumps(summary_to_dict(summary), indent=2) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        raise ReportError(f"Could not write JSON report '{target}': {exc}") from exc
    logger.info("JSON report written to '%s'.", target)
    return target


def write_csv_report(summary: ValidationSummary, path: str | Path) -> Path:
    """Write the CSV validation report to *path*.

    The CSV contains three sections -- ``SUMMARY``, ``CATEGORY_STATISTICS``
    and ``VIOLATIONS`` -- separated by blank lines and prefixed with ``#``
    comment lines.  For empty datasets ``compliance_percent`` is rendered as
    an empty cell.

    Raises:
        ReportError: If the file cannot be written.
    """
    target = Path(path)
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")

    writer.writerow([f"# BIM QA/QC Validation Report"])
    writer.writerow([f"# Generated: {summary.generated_at}"])
    writer.writerow([f"# Input: {summary.input_file}"])
    writer.writerow([])

    writer.writerow(["SUMMARY"])
    writer.writerow(["metric", "value"])
    writer.writerow(["total_elements", summary.total_elements])
    writer.writerow(["compliant_elements", summary.compliant_elements])
    writer.writerow(["non_compliant_elements", summary.non_compliant_elements])
    writer.writerow(
        [
            "compliance_percent",
            "" if summary.compliance_percent is None else summary.compliance_percent,
        ]
    )
    writer.writerow(["critical_violations", summary.critical])
    writer.writerow(["warning_violations", summary.warning])
    writer.writerow(["info_violations", summary.info])
    writer.writerow(["total_violations", summary.total_violations])
    writer.writerow([])

    writer.writerow(["CATEGORY_STATISTICS"])
    writer.writerow(
        [
            "category",
            "total_elements",
            "compliant_elements",
            "compliance_percent",
            "critical",
            "warning",
            "info",
        ]
    )
    for stats in summary.categories:
        writer.writerow(
            [
                stats.category,
                stats.total_elements,
                stats.compliant_elements,
                "" if stats.compliance_percent is None else stats.compliance_percent,
                stats.critical,
                stats.warning,
                stats.info,
            ]
        )
    writer.writerow([])

    writer.writerow(["VIOLATIONS"])
    writer.writerow(
        ["element_index", "element_id", "category", "rule", "severity", "message"]
    )
    for violation in summary.violations:
        writer.writerow(
            [
                violation.source_index,
                violation.element_id,
                violation.category,
                violation.rule_id,
                violation.severity.value,
                violation.message,
            ]
        )

    try:
        target.write_text(buffer.getvalue(), encoding="utf-8")
    except OSError as exc:
        raise ReportError(f"Could not write CSV report '{target}': {exc}") from exc
    logger.info("CSV report written to '%s'.", target)
    return target
