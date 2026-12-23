"""Data models for BIM QA/QC validation engine.

Defines the core data structures used throughout the validation pipeline.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Severity(Enum):
    """Violation severity levels."""

    CRITICAL = "Critical"
    WARNING = "Warning"
    INFO = "Info"


@dataclass
class BimElement:
    """Represents a single BIM element with its attributes.

    Attributes:
        element_id: Unique identifier for the element.
        category: BIM category (e.g., Wall, Door, Window).
        family: Family type of the element.
        type_name: Type designation of the element.
        level: Building level where the element is placed.
        fire_rating: Fire resistance rating.
        asset_id: Asset tracking identifier.
        material: Material specification.
        raw_data: Original raw data dictionary from source file.
    """

    element_id: str
    category: str
    family: str
    type_name: str
    level: str
    fire_rating: str
    asset_id: str
    material: str
    raw_data: dict[str, Any] = field(default_factory=dict)


@dataclass
class Violation:
    """Represents a single validation violation.

    Attributes:
        element_id: ID of the element that has the violation.
        rule_id: Identifier of the rule that was violated.
        message: Human-readable violation message.
        severity: Severity level of the violation.
        field_name: Name of the field that has the issue.
    """

    element_id: str
    rule_id: str
    message: str
    severity: Severity
    field_name: str | None = None


@dataclass
class ComplianceResult:
    """Results of compliance validation for a single element.

    Attributes:
        element_id: ID of the element.
        category: Category of the element.
        family: Family type of the element.
        type_name: Type designation.
        level: Building level.
        fire_rating: Fire resistance rating.
        asset_id: Asset identifier.
        material: Material specification.
        is_compliant: Whether the element has any Critical/Warning violations.
        violations: List of violations for this element.
    """

    element_id: str
    category: str
    family: str
    type_name: str
    level: str
    fire_rating: str
    asset_id: str
    material: str
    is_compliant: bool
    violations: list[Violation] = field(default_factory=list)


@dataclass
class ValidationReport:
    """Complete validation report with summary statistics.

    Attributes:
        total_elements: Total number of elements validated.
        compliant_elements: Number of elements with no Critical/Warning violations.
        total_violations: Total number of violations detected.
        violations_by_type: Count of violations grouped by severity.
        compliance_rate: Percentage of compliant elements (0.0-100.0).
        results: List of compliance results per element.
    """

    total_elements: int
    compliant_elements: int
    total_violations: int
    violations_by_type: dict[str, int]
    compliance_rate: float | None
    results: list[ComplianceResult] = field(default_factory=list)