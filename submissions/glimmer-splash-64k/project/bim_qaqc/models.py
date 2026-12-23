"""Domain models for the BIM QA/QC validation engine.

This module is deliberately free of I/O: parsers build :class:`BIMElement`
instances and validators consume them.  That separation is what allows the
validation logic to be reused later from FastAPI, IfcOpenShell or Revit
adapters without touching file parsing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Severity(str, Enum):
    """Severity of a validation violation.

    Only :data:`CRITICAL` and :data:`WARNING` affect compliance;
    :data:`INFO` violations are advisory and never make an element
    non-compliant.
    """

    CRITICAL = "Critical"
    WARNING = "Warning"
    INFO = "Info"


#: Canonical field names used by the CSV/JSON input formats.
FIELD_ELEMENT_ID = "ElementID"
FIELD_CATEGORY = "Category"
FIELD_FAMILY = "Family"
FIELD_TYPE = "Type"
FIELD_LEVEL = "Level"
FIELD_FIRE_RATING = "FireRating"
FIELD_ASSET_ID = "AssetID"
FIELD_MATERIAL = "Material"

REQUIRED_FIELDS: tuple[str, ...] = (
    FIELD_ELEMENT_ID,
    FIELD_CATEGORY,
    FIELD_FAMILY,
    FIELD_TYPE,
    FIELD_LEVEL,
    FIELD_FIRE_RATING,
    FIELD_ASSET_ID,
    FIELD_MATERIAL,
)


@dataclass(frozen=True)
class BIMElement:
    """A single normalized BIM element.

    All parameter values are stored as stripped strings; ``""`` means
    "missing".  Parsers perform this normalization (including handling
    ``None``, numbers, booleans and whitespace-only values) so validators
    can assume plain strings.  Unknown parameters are preserved in
    :attr:`extras` under their original header/key names.
    """

    element_id: str = ""
    category: str = ""
    family: str = ""
    type_: str = ""
    level: str = ""
    fire_rating: str = ""
    asset_id: str = ""
    material: str = ""
    extras: dict[str, str] = field(default_factory=dict)
    #: Zero-based position of the element in its source file.
    source_index: int = 0

    def get(self, field_name: str) -> str:
        """Return the value for a canonical field name (``""`` if missing)."""
        mapping = {
            FIELD_ELEMENT_ID: self.element_id,
            FIELD_CATEGORY: self.category,
            FIELD_FAMILY: self.family,
            FIELD_TYPE: self.type_,
            FIELD_LEVEL: self.level,
            FIELD_FIRE_RATING: self.fire_rating,
            FIELD_ASSET_ID: self.asset_id,
            FIELD_MATERIAL: self.material,
        }
        return mapping.get(field_name, self.extras.get(field_name, ""))

    def to_dict(self) -> dict[str, str]:
        """Return the element as a dict keyed by canonical field names."""
        return {
            FIELD_ELEMENT_ID: self.element_id,
            FIELD_CATEGORY: self.category,
            FIELD_FAMILY: self.family,
            FIELD_TYPE: self.type_,
            FIELD_LEVEL: self.level,
            FIELD_FIRE_RATING: self.fire_rating,
            FIELD_ASSET_ID: self.asset_id,
            FIELD_MATERIAL: self.material,
            **self.extras,
        }


@dataclass(frozen=True)
class Violation:
    """A single rule violation attached to one element."""

    element_id: str
    field: str
    severity: Severity
    code: str
    message: str
    source_index: int = 0

    def to_dict(self) -> dict[str, object]:
        """Serialize the violation to a JSON-friendly dict."""
        return {
            "element_id": self.element_id,
            "field": self.field,
            "severity": self.severity.value,
            "code": self.code,
            "message": self.message,
            "source_index": self.source_index,
        }


@dataclass(frozen=True)
class CategoryStats:
    """Compliance statistics for one category."""

    category: str
    total_elements: int
    compliant_elements: int
    non_compliant_elements: int
    compliance_percentage: float | None
    critical_count: int = 0
    warning_count: int = 0
    info_count: int = 0

    def to_dict(self) -> dict[str, object]:
        """Serialize the statistics to a JSON-friendly dict."""
        return {
            "category": self.category,
            "total_elements": self.total_elements,
            "compliant_elements": self.compliant_elements,
            "non_compliant_elements": self.non_compliant_elements,
            "compliance_percentage": self.compliance_percentage,
            "critical_count": self.critical_count,
            "warning_count": self.warning_count,
            "info_count": self.info_count,
        }


@dataclass
class ValidationReport:
    """Result of validating a collection of BIM elements."""

    total_elements: int
    compliant_elements: int
    non_compliant_elements: int
    compliance_percentage: float | None
    violations: list[Violation] = field(default_factory=list)
    category_stats: list[CategoryStats] = field(default_factory=list)
    source_file: str | None = None

    @property
    def severity_counts(self) -> dict[str, int]:
        """Count violations per severity, always with all three keys."""
        counts = {severity.value: 0 for severity in Severity}
        for violation in self.violations:
            counts[violation.severity.value] += 1
        return counts

    def to_dict(self) -> dict[str, object]:
        """Serialize the report to a JSON-friendly dict."""
        return {
            "source_file": self.source_file,
            "total_elements": self.total_elements,
            "compliant_elements": self.compliant_elements,
            "non_compliant_elements": self.non_compliant_elements,
            "compliance_percentage": self.compliance_percentage,
            "severity_counts": self.severity_counts,
            "category_stats": [stats.to_dict() for stats in self.category_stats],
            "violations": [violation.to_dict() for violation in self.violations],
        }
