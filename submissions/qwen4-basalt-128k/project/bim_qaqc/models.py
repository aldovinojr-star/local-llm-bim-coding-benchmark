"""Core data models for the BIM QA/QC validation engine.

This module is intentionally free of any I/O or third-party dependencies so it
can be imported from web services, plugin hosts (Revit) or IFC pipelines
(IfcOpenShell) without side effects.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Mapping


class Severity(str, Enum):
    """Severity levels assigned to validation findings.

    * ``CRITICAL`` -- blocks compliance (e.g. missing required data,
      duplicate ElementIDs, invalid fire ratings).
    * ``WARNING``  -- blocks compliance (e.g. duplicate AssetIDs,
      invalid levels, naming-convention violations).
    * ``INFO``     -- informational only; does *not* affect compliance.
    """

    CRITICAL = "Critical"
    WARNING = "Warning"
    INFO = "Info"


#: Sort weight per severity (lower sorts first).
SEVERITY_WEIGHT: Mapping[Severity, int] = {
    Severity.CRITICAL: 0,
    Severity.WARNING: 1,
    Severity.INFO: 2,
}


def severity_rank(severity: Severity) -> int:
    """Return the sort rank of *severity* (Critical first)."""
    return SEVERITY_WEIGHT[severity]


#: Case-insensitive sentinel values treated as null across the whole engine.
NULL_SENTINELS: frozenset[str] = frozenset({"null", "none"})


@dataclass(frozen=True)
class Violation:
    """A single validation finding tied to one BIM element.

    Attributes:
        rule_id: Machine-readable rule identifier (e.g. ``"invalid_level"``).
        severity: Severity of the finding.
        message: Human-readable description of the problem.
        element_id: ElementID value, or a ``<row N>`` placeholder when the
            ElementID itself is missing.
        category: Category value of the offending element (may be empty).
        source_index: 0-based position of the element in the source dataset.
            Used to attribute violations to elements even when ElementIDs are
            missing or duplicated.
    """

    rule_id: str
    severity: Severity
    message: str
    element_id: str
    category: str
    source_index: int

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable representation of the violation."""
        return {
            "rule": self.rule_id,
            "severity": self.severity.value,
            "message": self.message,
            "element_id": self.element_id,
            "category": self.category,
            "element_index": self.source_index,
        }


@dataclass(frozen=True)
class BIMElement:
    """A normalised BIM element ready for validation.

    Values are stored as strings.  :meth:`normalized` additionally strips
    whitespace and collapses null-like sentinels (:data:`NULL_SENTINELS`) to
    ``""`` so that missing-data semantics are identical whether elements came
    from the file parser or were constructed directly by an integration
    (FastAPI, IfcOpenShell, Revit).

    Attributes:
        source_index: 0-based position of the element in the source dataset.
        values: Mapping of field name to string value.
    """

    source_index: int
    values: Mapping[str, str]

    def get(self, name: str, default: str = "") -> str:
        """Return the raw value for *name* (``default`` when absent)."""
        return self.values.get(name, default)

    def normalized(self, name: str) -> str:
        """Return the value stripped of whitespace and null sentinels.

        Empty strings and values whose case-folded form is ``"null"`` or
        ``"none"`` are reported as ``""`` (missing).
        """
        value = self.get(name).strip()
        return "" if value.casefold() in NULL_SENTINELS else value

    def is_missing(self, name: str) -> bool:
        """Return ``True`` when *name* is absent, empty, blank or null-like."""
        return not self.normalized(name)

    @property
    def element_id(self) -> str:
        """The ElementID value (empty string when missing)."""
        return self.normalized("ElementID")

    @property
    def category(self) -> str:
        """The Category value (empty string when missing)."""
        return self.normalized("Category")

    @property
    def label(self) -> str:
        """Display label used in reports: ElementID or a row placeholder."""
        return self.element_id or f"<row {self.source_index + 1}>"
