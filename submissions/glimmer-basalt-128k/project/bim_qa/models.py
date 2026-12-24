"""Core dataclasses for BIM validation results.

This module has no dependency on file parsing or configuration loading,
so results can be produced by any source of BIM element records.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Severity(str, Enum):
    """Violation severity.

    Only ``Critical`` and ``Warning`` affect compliance. ``Info``
    violations are informational (for example, a value had to be
    trimmed or coerced) and never make an element non-compliant.
    """

    CRITICAL = "Critical"
    WARNING = "Warning"
    INFO = "Info"


@dataclass(frozen=True)
class Violation:
    """A single validation finding for one element field."""

    element_id: str | None
    category: str | None
    field: str
    severity: Severity
    code: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation."""
        return {
            "element_id": self.element_id,
            "category": self.category,
            "field": self.field,
            "severity": self.severity.value,
            "code": self.code,
            "message": self.message,
        }


@dataclass
class BimElement:
    """A normalised BIM element record.

    ``values`` maps canonical field names (for example ``ElementID``)
    to stripped string values, or ``None`` when the value was missing,
    empty, whitespace-only or an explicit null sentinel.
    """

    index: int
    values: dict[str, str | None] = field(default_factory=dict)

    @property
    def element_id(self) -> str | None:
        """Normalised ElementID, or ``None`` when missing."""
        return self.values.get("ElementID")

    @property
    def category(self) -> str | None:
        """Normalised Category, or ``None`` when missing."""
        return self.values.get("Category")

    def get(self, field_name: str) -> str | None:
        """Return the normalised value for ``field_name``."""
        return self.values.get(field_name)


@dataclass
class CategoryStatistics:
    """Compliance statistics for one category."""

    category: str
    total: int
    compliant: int

    @property
    def compliance_percentage(self) -> float | None:
        """Compliance percentage, or ``None`` for an empty category."""
        if self.total == 0:
            return None
        return round(self.compliant / self.total * 100, 2)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation."""
        return {
            "category": self.category,
            "total": self.total,
            "compliant": self.compliant,
            "non_compliant": self.total - self.compliant,
            "compliance_percentage": self.compliance_percentage,
        }


@dataclass
class ValidationReport:
    """Aggregate result of validating a collection of elements."""

    total_elements: int
    compliant_elements: int
    violations: list[Violation] = field(default_factory=list)
    category_statistics: list[CategoryStatistics] = field(default_factory=list)

    @property
    def non_compliant_elements(self) -> int:
        """Number of elements with a Critical or Warning violation."""
        return self.total_elements - self.compliant_elements

    @property
    def compliance_percentage(self) -> float | None:
        """Compliant / total * 100, or ``None`` for an empty dataset."""
        if self.total_elements == 0:
            return None
        return round(self.compliant_elements / self.total_elements * 100, 2)

    @property
    def violation_counts_by_severity(self) -> dict[str, int]:
        """Violation counts keyed by severity name, in severity order."""
        counts = {severity.value: 0 for severity in Severity}
        for violation in self.violations:
            counts[violation.severity.value] += 1
        return counts

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation."""
        return {
            "total_elements": self.total_elements,
            "compliant_elements": self.compliant_elements,
            "non_compliant_elements": self.non_compliant_elements,
            "compliance_percentage": self.compliance_percentage,
            "violation_counts_by_severity": self.violation_counts_by_severity,
            "category_statistics": [
                stats.to_dict() for stats in self.category_statistics
            ],
            "violations": [violation.to_dict() for violation in self.violations],
        }
