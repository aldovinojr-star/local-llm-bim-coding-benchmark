"""Data models for the BIM QA/QC validation engine.

This module contains only plain data definitions.  It performs no I/O and
contains no validation logic, so it can be reused by any front-end
(CLI today, FastAPI / IfcOpenShell / Revit adapters later).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping

# Canonical field names for a BIM element, in report order.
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
    """Severity of a validation violation.

    ``Critical`` and ``Warning`` make an element non-compliant; ``Info``
    never affects the compliance percentage.
    """

    CRITICAL = "Critical"
    WARNING = "Warning"
    INFO = "Info"


@dataclass(frozen=True)
class BIMElement:
    """A single normalised BIM element.

    Every field is ``str | None``: ``None`` means the value was missing,
    null, whitespace-only, or of an unusable type in the source data.
    Normalisation happens in the parsers, never in the validator.
    """

    element_id: str | None = None
    category: str | None = None
    family: str | None = None
    type: str | None = None
    level: str | None = None
    fire_rating: str | None = None
    asset_id: str | None = None
    material: str | None = None
    row: int | None = None
    source: str | None = None

    def get(self, field_name: str) -> str | None:
        """Return a field by its canonical name (e.g. ``"ElementID"``)."""
        mapping: Mapping[str, str | None] = {
            "ElementID": self.element_id,
            "Category": self.category,
            "Family": self.family,
            "Type": self.type,
            "Level": self.level,
            "FireRating": self.fire_rating,
            "AssetID": self.asset_id,
            "Material": self.material,
        }
        return mapping.get(field_name)

    def to_dict(self) -> dict[str, Any]:
        """Return the element as a JSON-friendly dictionary."""
        return {
            "ElementID": self.element_id,
            "Category": self.category,
            "Family": self.family,
            "Type": self.type,
            "Level": self.level,
            "FireRating": self.fire_rating,
            "AssetID": self.asset_id,
            "Material": self.material,
            "row": self.row,
            "source": self.source,
        }


@dataclass(frozen=True)
class CategoryRule:
    """Validation rules specific to one element category."""

    required_fields: tuple[str, ...] = ()
    allowed_fire_ratings: tuple[str, ...] | None = None
    allowed_levels: tuple[str, ...] | None = None


@dataclass(frozen=True)
class ValidationConfig:
    """External, category-specific validation configuration."""

    required_fields: tuple[str, ...] = REQUIRED_FIELDS
    valid_fire_ratings: tuple[str, ...] = ()
    valid_levels: tuple[str, ...] = ()
    categories: Mapping[str, CategoryRule] = field(default_factory=dict)
    generic_material_values: tuple[str, ...] = ("Generic", "Unknown", "TBD", "N/A")
    generic_family_values: tuple[str, ...] = ("Generic", "Unknown", "TBD")

    def rule_for(self, category: str | None) -> CategoryRule | None:
        """Return the rule for *category*, or ``None`` if unknown/missing."""
        if not category:
            return None
        return self.categories.get(category)

    def allowed_fire_ratings_for(self, category: str | None) -> tuple[str, ...]:
        """Effective allowed fire ratings for *category* (global fallback)."""
        rule = self.rule_for(category)
        if rule is not None and rule.allowed_fire_ratings is not None:
            return rule.allowed_fire_ratings
        return self.valid_fire_ratings

    def allowed_levels_for(self, category: str | None) -> tuple[str, ...]:
        """Effective allowed levels for *category* (global fallback)."""
        rule = self.rule_for(category)
        if rule is not None and rule.allowed_levels is not None:
            return rule.allowed_levels
        return self.valid_levels


@dataclass(frozen=True)
class Violation:
    """A single validation finding against one element."""

    element_id: str | None
    row: int | None
    category: str | None
    field: str | None
    severity: Severity
    rule: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        """Return the violation as a JSON-friendly dictionary."""
        return {
            "element_id": self.element_id,
            "row": self.row,
            "category": self.category,
            "field": self.field,
            "severity": self.severity.value,
            "rule": self.rule,
            "message": self.message,
        }


@dataclass(frozen=True)
class ElementResult:
    """Validation outcome for one element."""

    element: BIMElement
    violations: tuple[Violation, ...] = ()

    @property
    def compliant(self) -> bool:
        """True when the element has no Critical or Warning violation."""
        return not any(
            v.severity in (Severity.CRITICAL, Severity.WARNING) for v in self.violations
        )


@dataclass(frozen=True)
class CategoryStatistics:
    """Compliance statistics for one category."""

    category: str
    total_elements: int
    compliant_elements: int
    non_compliant_elements: int
    compliance_percentage: float | None
    total_violations: int


@dataclass(frozen=True)
class ValidationSummary:
    """Dataset-level compliance summary."""

    total_elements: int
    compliant_elements: int
    non_compliant_elements: int
    compliance_percentage: float | None
    total_violations: int
    violations_by_severity: Mapping[str, int]


@dataclass(frozen=True)
class ValidationResult:
    """Complete result of validating a collection of elements."""

    element_results: tuple[ElementResult, ...]
    violations: tuple[Violation, ...]
    summary: ValidationSummary
    category_statistics: tuple[CategoryStatistics, ...]
