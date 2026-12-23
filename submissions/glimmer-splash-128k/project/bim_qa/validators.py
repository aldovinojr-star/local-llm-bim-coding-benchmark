"""Pure validation logic, independent of file parsing and reporting.

``validate_elements`` accepts already-normalised :class:`Element`
objects and a :class:`RuleConfig`, and returns a
:class:`ValidationResult`. No file I/O occurs here, so the same logic
can be wired to FastAPI, IfcOpenShell, or Revit adapters later.
"""

from __future__ import annotations

from .config import RuleConfig
from .models import (
    CategoryStats,
    Element,
    Severity,
    ValidationResult,
    Violation,
    calculate_compliance,
)

GENERIC_MATERIALS: frozenset[str] = frozenset(
    {"generic", "unknown", "tbd", "n/a", "none"}
)


def _is_allowed(value: str, allowed: tuple[str, ...]) -> bool:
    return any(value.strip().lower() == option.strip().lower() for option in allowed)


def validate_elements(
    elements: list[Element], config: RuleConfig
) -> ValidationResult:
    """Validate ``elements`` against ``config``.

    Severity mapping (documented in the README):
    * Missing required value, duplicate ElementID, invalid fire
      rating -> Critical
    * Duplicate AssetID, invalid level, disallowed material -> Warning
    * Unknown category, missing optional value, generic material -> Info
    """
    violations: list[Violation] = []
    non_compliant_indices: set[int] = set()
    seen_element_ids: dict[str, int] = {}
    seen_asset_ids: dict[str, int] = {}

    def add_violation(
        index: int,
        element: Element,
        *,
        field: str,
        code: str,
        severity: Severity,
        message: str,
    ) -> None:
        violations.append(
            Violation(
                element_id=element.element_id,
                row_number=element.row_number,
                category=element.category,
                field=field,
                code=code,
                severity=severity,
                message=message,
            )
        )
        if severity in (Severity.CRITICAL, Severity.WARNING):
            non_compliant_indices.add(index)

    for index, element in enumerate(elements):
        category = element.category
        rules = config.get_category_rules(category)
        if category is not None and rules is None:
            add_violation(
                index,
                element,
                field="Category",
                code="UNKNOWN_CATEGORY",
                severity=Severity.INFO,
                message=f"Category '{category}' is not defined in the rules "
                "configuration; global rules were applied.",
            )

        for field_name in config.effective_required_fields(category):
            if element.is_missing(field_name):
                add_violation(
                    index,
                    element,
                    field=field_name,
                    code="MISSING_REQUIRED",
                    severity=Severity.CRITICAL,
                    message=f"Required field '{field_name}' is missing or empty.",
                )

        level = element.level
        if level is not None and not _is_allowed(
            level, config.effective_valid_levels(category)
        ):
            add_violation(
                index,
                element,
                field="Level",
                code="INVALID_LEVEL",
                severity=Severity.WARNING,
                message=(
                    f"Level '{level}' is not a valid level for category "
                    f"'{category or 'Unknown'}'."
                ),
            )

        fire_rating = element.fire_rating
        if fire_rating is not None and not _is_allowed(
            fire_rating, config.effective_valid_fire_ratings(category)
        ):
            add_violation(
                index,
                element,
                field="FireRating",
                code="INVALID_FIRE_RATING",
                severity=Severity.CRITICAL,
                message=(
                    f"FireRating '{fire_rating}' is not a valid fire rating "
                    f"for category '{category or 'Unknown'}'."
                ),
            )

        material = element.material
        if (
            rules is not None
            and rules.allowed_materials is not None
            and material is not None
            and not _is_allowed(material, rules.allowed_materials)
        ):
            add_violation(
                index,
                element,
                field="Material",
                code="INVALID_MATERIAL",
                severity=Severity.WARNING,
                message=(
                    f"Material '{material}' is not allowed for category "
                    f"'{category or 'Unknown'}'."
                ),
            )
        if material is not None and material.strip().lower() in GENERIC_MATERIALS:
            add_violation(
                index,
                element,
                field="Material",
                code="GENERIC_MATERIAL",
                severity=Severity.INFO,
                message=f"Material '{material}' is generic or unspecified.",
            )

        for field_name in config.effective_optional_fields(category):
            if element.is_missing(field_name):
                add_violation(
                    index,
                    element,
                    field=field_name,
                    code="MISSING_OPTIONAL",
                    severity=Severity.INFO,
                    message=f"Optional field '{field_name}' is missing or empty.",
                )

        if element.element_id is not None:
            if element.element_id in seen_element_ids:
                add_violation(
                    index,
                    element,
                    field="ElementID",
                    code="DUPLICATE_ELEMENT_ID",
                    severity=Severity.CRITICAL,
                    message=(
                        f"Duplicate ElementID '{element.element_id}' "
                        f"(first seen at row {seen_element_ids[element.element_id]})."
                    ),
                )
            else:
                seen_element_ids[element.element_id] = element.row_number

        if element.asset_id is not None:
            if element.asset_id in seen_asset_ids:
                add_violation(
                    index,
                    element,
                    field="AssetID",
                    code="DUPLICATE_ASSET_ID",
                    severity=Severity.WARNING,
                    message=(
                        f"Duplicate AssetID '{element.asset_id}' "
                        f"(first seen at row {seen_asset_ids[element.asset_id]})."
                    ),
                )
            else:
                seen_asset_ids[element.asset_id] = element.row_number

    severity_counts: dict[str, int] = {"Critical": 0, "Warning": 0, "Info": 0}
    for violation in violations:
        severity_counts[violation.severity.value] += 1

    category_statistics: dict[str, CategoryStats] = {}
    for index, element in enumerate(elements):
        label = element.category if element.category is not None else "Unknown"
        stats = category_statistics.setdefault(label, CategoryStats(category=label))
        stats.total += 1
        if index in non_compliant_indices:
            stats.non_compliant += 1
        else:
            stats.compliant += 1

    for violation in violations:
        label = violation.category if violation.category is not None else "Unknown"
        stats = category_statistics.get(label)
        if stats is not None:
            if violation.severity is Severity.CRITICAL:
                stats.critical_count += 1
            elif violation.severity is Severity.WARNING:
                stats.warning_count += 1
            else:
                stats.info_count += 1

    for stats in category_statistics.values():
        stats.compliance_percentage = calculate_compliance(
            stats.compliant, stats.total
        )

    total = len(elements)
    compliant = total - len(non_compliant_indices)
    return ValidationResult(
        total_elements=total,
        compliant_elements=compliant,
        non_compliant_elements=total - compliant,
        compliance_percentage=calculate_compliance(compliant, total),
        violations=tuple(violations),
        category_statistics=category_statistics,
        severity_counts=severity_counts,
    )
