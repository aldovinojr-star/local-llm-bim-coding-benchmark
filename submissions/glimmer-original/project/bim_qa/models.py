"""Core domain models for the BIM QA/QC validation engine.

This module is deliberately free of any file-parsing or reporting logic so
that the validation rules can be reused from FastAPI, IfcOpenShell or Revit
adapters in the future.  Parsers convert external data into :class:`BimElement`
instances; the validator consumes only those instances.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping, Optional

#: The eight parameters every BIM element is expected to carry.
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
    """Severity assigned to a validation violation."""

    CRITICAL = "Critical"
    WARNING = "Warning"
    INFO = "Info"

    @classmethod
    def from_string(cls, value: str) -> "Severity":
        """Parse a severity from configuration text (case-insensitive).

        Args:
            value: Severity name, e.g. ``"Critical"`` or ``"critical"``.

        Returns:
            The matching :class:`Severity` member.

        Raises:
            ValueError: If ``value`` is not a recognised severity.
        """
        try:
            return cls(value.strip().capitalize())
        except (ValueError, AttributeError) as exc:
            raise ValueError(f"Unknown severity: {value!r}") from exc


class BIMValidationError(Exception):
    """Base class for all errors raised by the validation engine."""


class ParseError(BIMValidationError):
    """Raised when an input file cannot be parsed at all."""


class ConfigError(BIMValidationError):
    """Raised when a validation configuration file is invalid."""


def _normalize_value(raw: Any) -> tuple[Optional[str], bool]:
    """Normalise one raw value to ``str | None``.

    Args:
        raw: The raw value from a CSV row or JSON object.

    Returns:
        A ``(value, invalid_type)`` pair.  ``value`` is ``None`` for
        ``None``, whitespace-only strings and values of unsupported types
        (booleans, lists, dicts); ``invalid_type`` is ``True`` only for
        unsupported types, so callers can distinguish "absent" from
        "present but unusable".
    """
    if raw is None:
        return None, False
    if isinstance(raw, bool):  # bool is a subclass of int; check first.
        return None, True
    if isinstance(raw, str):
        stripped = raw.strip()
        return (stripped or None), False
    if isinstance(raw, (int, float)):
        return str(raw), False
    return None, True


@dataclass(frozen=True)
class BimElement:
    """A single BIM element, normalised for validation.

    All eight required fields are ``Optional[str]``; ``None`` means the
    value was missing, null, whitespace-only or of an unusable type.
    Non-required keys from the source record are preserved in ``extra``.
    """

    element_id: Optional[str] = None
    category: Optional[str] = None
    family: Optional[str] = None
    type_: Optional[str] = None  # ``type`` shadows a builtin.
    level: Optional[str] = None
    fire_rating: Optional[str] = None
    asset_id: Optional[str] = None
    material: Optional[str] = None
    source_index: int = 0
    extra: dict[str, Any] = field(default_factory=dict)
    invalid_type_fields: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        # Frozen dataclass: store a defensive copy of mutable ``extra``.
        object.__setattr__(self, "extra", dict(self.extra))

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any], source_index: int = 0) -> "BimElement":
        """Build an element from a raw mapping, e.g. a CSV row or JSON object.

        Header names are matched case-sensitively after stripping surrounding
        whitespace, so ``" ElementID "`` still maps correctly.  Unrecognised
        keys land in ``extra`` unchanged.

        Args:
            mapping: Raw key/value pairs.
            source_index: Zero-based position in the source file.

        Returns:
            A normalised :class:`BimElement`.
        """
        cleaned: dict[str, Any] = {}
        for key, value in mapping.items():
            if isinstance(key, str):
                cleaned[key.strip()] = value

        values: dict[str, Optional[str]] = {}
        invalid: list[str] = []
        for name in REQUIRED_FIELDS:
            value, bad_type = _normalize_value(cleaned.get(name))
            values[name] = value
            if bad_type:
                invalid.append(name)
        extra = {k: v for k, v in cleaned.items() if k not in REQUIRED_FIELDS}
        return cls(
            element_id=values["ElementID"],
            category=values["Category"],
            family=values["Family"],
            type_=values["Type"],
            level=values["Level"],
            fire_rating=values["FireRating"],
            asset_id=values["AssetID"],
            material=values["Material"],
            source_index=source_index,
            extra=extra,
            invalid_type_fields=tuple(invalid),
        )

    def get_field(self, name: str) -> Optional[str]:
        """Return the normalised value for a required field name."""
        return {
            "ElementID": self.element_id,
            "Category": self.category,
            "Family": self.family,
            "Type": self.type_,
            "Level": self.level,
            "FireRating": self.fire_rating,
            "AssetID": self.asset_id,
            "Material": self.material,
        }.get(name)


@dataclass(frozen=True)
class Violation:
    """One validation finding against one element."""

    element_id: Optional[str]
    category: Optional[str]
    field: str
    rule: str
    severity: Severity
    message: str
    value: Optional[str] = None
    source_index: int = 0

    def to_dict(self) -> dict[str, Any]:
        """Serialise the violation for JSON reports."""
        return {
            "element_id": self.element_id,
            "category": self.category,
            "field": self.field,
            "rule": self.rule,
            "severity": self.severity.value,
            "message": self.message,
            "value": self.value,
            "source_index": self.source_index,
        }


@dataclass
class ElementResult:
    """Validation outcome for a single element."""

    element_id: Optional[str]
    category: Optional[str]
    source_index: int
    violations: list[Violation] = field(default_factory=list)

    @property
    def compliant(self) -> bool:
        """True when the element has no Critical or Warning violations."""
        return not any(
            v.severity in (Severity.CRITICAL, Severity.WARNING) for v in self.violations
        )


@dataclass
class CategoryStatistics:
    """Aggregated compliance statistics for one category."""

    category: str
    total: int
    compliant: int
    compliance_percentage: Optional[float]
    critical: int = 0
    warning: int = 0
    info: int = 0

    def to_dict(self) -> dict[str, Any]:
        """Serialise the statistics for JSON reports."""
        return {
            "category": self.category,
            "total_elements": self.total,
            "compliant_elements": self.compliant,
            "compliance_percentage": self.compliance_percentage,
            "critical": self.critical,
            "warning": self.warning,
            "info": self.info,
        }


@dataclass
class ValidationResult:
    """Aggregate outcome of validating a collection of elements."""

    element_results: list[ElementResult] = field(default_factory=list)
    violations: list[Violation] = field(default_factory=list)
    category_statistics: dict[str, CategoryStatistics] = field(default_factory=dict)
    source_file: Optional[str] = None

    @property
    def total_elements(self) -> int:
        """Number of elements validated."""
        return len(self.element_results)

    @property
    def compliant_elements(self) -> int:
        """Number of compliant elements (no Critical/Warning violations)."""
        return sum(1 for result in self.element_results if result.compliant)

    @property
    def compliance_percentage(self) -> Optional[float]:
        """``compliant / total * 100``; ``None`` for an empty dataset."""
        if not self.element_results:
            return None
        return round(self.compliant_elements / self.total_elements * 100, 2)

    def count_by_severity(self, severity: Severity) -> int:
        """Count violations of one severity across the whole dataset."""
        return sum(1 for v in self.violations if v.severity == severity)
