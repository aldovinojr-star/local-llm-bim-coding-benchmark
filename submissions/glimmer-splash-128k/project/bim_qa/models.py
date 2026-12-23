"""Core domain models for the BIM QA/QC validation engine.

This module contains only pure data definitions. It performs no file
I/O, so validation and reporting can be reused independently of any
input format (CSV, JSON, IFC, Revit, or a future FastAPI layer).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


REQUIRED_FIELDS: tuple[str, ...] = (
    "ElementID",
    "Category",
    "Family",
    "Type",
    "Level",
    "FireRating",
    "AssetID",
    "Material",
)


class Severity(str, Enum):
    """Severity of a validation violation."""

    CRITICAL = "Critical"
    WARNING = "Warning"
    INFO = "Info"


@dataclass(frozen=True)
class Violation:
    """A single validation finding for one element."""

    element_id: str | None
    row_number: int
    category: str | None
    field: str
    code: str
    severity: Severity
    message: str

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation of this violation."""
        return {
            "element_id": self.element_id,
            "row_number": self.row_number,
            "category": self.category,
            "field": self.field,
            "code": self.code,
            "severity": self.severity.value,
            "message": self.message,
        }


@dataclass
class Element:
    """A single BIM element, normalised by a parser.

    ``fields`` maps canonical field names (for example ``"ElementID"``)
    to a stripped string value, or ``None`` when the value is missing,
    null, or whitespace-only. Extra columns/keys supplied by the source
    file are preserved in ``fields`` so category-specific rules can use
    them (for example ``Hardware`` for Doors).
    """

    fields: dict[str, str | None]
    row_number: int = 0
    source: str = ""

    def get(self, field_name: str) -> str | None:
        """Return the value for ``field_name``, or ``None`` if absent."""
        value = self.fields.get(field_name)
        if isinstance(value, str) and value.strip() == "":
            return None
        return value

    def is_missing(self, field_name: str) -> bool:
        """Return True when ``field_name`` has no usable value."""
        return self.get(field_name) is None

    @property
    def element_id(self) -> str | None:
        return self.get("ElementID")

    @property
    def category(self) -> str | None:
        return self.get("Category")

    @property
    def family(self) -> str | None:
        return self.get("Family")

    @property
    def type_name(self) -> str | None:
        return self.get("Type")

    @property
    def level(self) -> str | None:
        return self.get("Level")

    @property
    def fire_rating(self) -> str | None:
        return self.get("FireRating")

    @property
    def asset_id(self) -> str | None:
        return self.get("AssetID")

    @property
    def material(self) -> str | None:
        return self.get("Material")


@dataclass
class CategoryStats:
    """Aggregated validation statistics for one category."""

    category: str
    total: int = 0
    compliant: int = 0
    non_compliant: int = 0
    compliance_percentage: float | None = None
    critical_count: int = 0
    warning_count: int = 0
    info_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "category": self.category,
            "total": self.total,
            "compliant": self.compliant,
            "non_compliant": self.non_compliant,
            "compliance_percentage": self.compliance_percentage,
            "critical_count": self.critical_count,
            "warning_count": self.warning_count,
            "info_count": self.info_count,
        }


@dataclass
class ValidationResult:
    """Complete result of validating a set of elements."""

    total_elements: int
    compliant_elements: int
    non_compliant_elements: int
    compliance_percentage: float | None
    violations: tuple[Violation, ...] = ()
    category_statistics: dict[str, CategoryStats] = field(default_factory=dict)
    severity_counts: dict[str, int] = field(
        default_factory=lambda: {"Critical": 0, "Warning": 0, "Info": 0}
    )

    @property
    def has_critical_or_warning(self) -> bool:
        """True when at least one Critical or Warning violation exists."""
        return self.severity_counts.get("Critical", 0) > 0 or self.severity_counts.get(
            "Warning", 0
        ) > 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_elements": self.total_elements,
            "compliant_elements": self.compliant_elements,
            "non_compliant_elements": self.non_compliant_elements,
            "compliance_percentage": self.compliance_percentage,
            "severity_counts": dict(self.severity_counts),
            "category_statistics": {
                name: stats.to_dict()
                for name, stats in self.category_statistics.items()
            },
            "violations": [violation.to_dict() for violation in self.violations],
        }


def calculate_compliance(compliant: int, total: int) -> float | None:
    """Return compliance percentage, or ``None`` for an empty dataset.

    Compliance = compliant / total * 100, rounded to two decimals.
    An element is compliant when it has no Critical or Warning
    violation; Info violations do not affect compliance.
    """
    if total == 0:
        return None
    return round((compliant / total) * 100, 2)
