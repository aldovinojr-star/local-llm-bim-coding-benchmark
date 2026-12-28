"""Domain models for the BIM QA/QC validation engine.

These dataclasses are intentionally free of any file or network I/O so the
validation core can be reused by other transports (FastAPI endpoints,
IfcOpenShell importers, Revit add-ins, ...) without modification.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class Severity(str, Enum):
    """Violation severity levels."""

    CRITICAL = "Critical"
    WARNING = "Warning"
    INFO = "Info"

    def __str__(self) -> str:  # pragma: no cover - convenience only
        return self.value


@dataclass(frozen=True)
class Violation:
    """A single validation finding attached to one element.

    Attributes:
        rule_id:    Stable machine-readable rule identifier (e.g. ``REQ-MISSING``).
        element_id: Normalized ElementID of the offending element, or a
                    placeholder such as ``row-3`` when the ID itself is missing.
        category:   BIM category of the element (``"unknown"`` when absent).
        severity:   One of :class:`Severity`.
        message:    Human-readable description of the problem.
    """

    rule_id: str
    element_id: str
    category: str
    severity: Severity
    message: str

    def as_row(self) -> dict[str, str]:
        """Return a flat dict suitable for CSV serialization."""
        return {
            "RuleID": self.rule_id,
            "Severity": str(self.severity),
            "ElementID": self.element_id,
            "Category": self.category,
            "Message": self.message,
        }


@dataclass
class CategoryStats:
    """Aggregated statistics for a single BIM category."""

    total_elements: int = 0
    compliant_elements: int = 0
    critical: int = 0
    warning: int = 0
    info: int = 0

    @property
    def non_compliant_elements(self) -> int:
        return self.total_elements - self.compliant_elements

    @property
    def compliance_percent(self) -> Optional[float]:
        """Compliance percentage, or ``None`` for empty categories."""
        if self.total_elements == 0:
            return None
        return round(self.compliant_elements / self.total_elements * 100.0, 2)

    def as_row(self) -> dict[str, Any]:
        """Return a flat dict suitable for CSV serialization."""
        pct = self.compliance_percent
        return {
            "Category": "",
            "TotalElements": self.total_elements,
            "CompliantElements": self.compliant_elements,
            "NonCompliantElements": self.non_compliant_elements,
            "CompliancePercent": "" if pct is None else pct,
            "Critical": self.critical,
            "Warning": self.warning,
            "Info": self.info,
        }


@dataclass
class ValidationReport:
    """Result of validating a set of BIM elements.

    An element is *compliant* when it carries no Critical or Warning
    violations; Info violations do not affect compliance.
    """

    input_files: list[str] = field(default_factory=list)
    violations: list[Violation] = field(default_factory=list)
    category_stats: dict[str, CategoryStats] = field(default_factory=dict)
    total_elements: int = 0
    compliant_elements: int = 0

    @property
    def compliance_percent(self) -> Optional[float]:
        """Overall compliance percentage; ``None`` for empty datasets."""
        if self.total_elements == 0:
            return None
        return round(self.compliant_elements / self.total_elements * 100.0, 2)

    def violations_for(self, severity: Severity) -> list[Violation]:
        """Return all violations of the given severity."""
        return [v for v in self.violations if v.severity is severity]

    def to_json_dict(self) -> dict[str, Any]:
        """Serialize the report to a JSON-compatible dictionary."""
        return {
            "input_files": list(self.input_files),
            "summary": {
                "total_elements": self.total_elements,
                "compliant_elements": self.compliant_elements,
                "non_compliant_elements": self.total_elements
                - self.compliant_elements,
                "compliance_percent": self.compliance_percent,
                "violations_by_severity": {
                    str(s): len(self.violations_for(s)) for s in Severity
                },
            },
            "category_statistics": {
                category: {
                    "total_elements": stats.total_elements,
                    "compliant_elements": stats.compliant_elements,
                    "non_compliant_elements": stats.non_compliant_elements,
                    "compliance_percent": stats.compliance_percent,
                    "critical": stats.critical,
                    "warning": stats.warning,
                    "info": stats.info,
                }
                for category, stats in sorted(self.category_stats.items())
            },
            "violations": [
                {
                    "rule_id": v.rule_id,
                    "severity": str(v.severity),
                    "element_id": v.element_id,
                    "category": v.category,
                    "message": v.message,
                }
                for v in self.violations
            ],
        }
