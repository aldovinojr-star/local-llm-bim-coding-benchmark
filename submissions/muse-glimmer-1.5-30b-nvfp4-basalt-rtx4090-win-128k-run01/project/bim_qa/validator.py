"""Pure validation logic — deliberately independent of file parsing.

:func:`validate_elements` consumes already-parsed :class:`BIMElement`
objects and a :class:`ValidationConfig`, and returns a
:class:`ValidationResult`.  It performs no I/O, so it can be called from
the CLI, a future FastAPI endpoint, or IfcOpenShell/Revit adapters that
build ``BIMElement`` objects from their own data sources.

Severity policy:
    * Missing required field, duplicate ElementID/AssetID, invalid
      fire rating -> ``Critical``
    * Invalid level, unknown category -> ``Warning``
    * Generic placeholder family/material -> ``Info`` (never affects
      compliance)
"""

from __future__ import annotations

from collections import Counter
from typing import Iterable, Sequence

from .models import (
    BIMElement,
    CategoryStatistics,
    ElementResult,
    Severity,
    ValidationConfig,
    ValidationResult,
    ValidationSummary,
    Violation,
)


def calculate_compliance(compliant: int, total: int) -> float | None:
    """Compliance percentage, or ``None`` for an empty dataset."""
    if total <= 0:
        return None
    return round(compliant / total * 100, 2)


def _present(element: BIMElement, field_name: str) -> str | None:
    """Return a stripped field value, or ``None`` when missing/blank."""
    value = element.get(field_name)
    if value is None:
        return None
    stripped = str(value).strip()
    return stripped or None


def _effective_required_fields(config: ValidationConfig, category: str | None) -> tuple[str, ...]:
    """Global required fields plus any category-specific extras."""
    rule = config.rule_for(category)
    if rule is None or not rule.required_fields:
        return config.required_fields
    merged = list(config.required_fields)
    for field_name in rule.required_fields:
        if field_name not in merged:
            merged.append(field_name)
    return tuple(merged)


def _check_element(
    element: BIMElement,
    config: ValidationConfig,
    seen_element_ids: dict[str, int],
    seen_asset_ids: dict[str, int],
) -> list[Violation]:
    """Validate one element, flagging duplicates after the first sighting."""
    violations: list[Violation] = []

    def add(field: str | None, severity: Severity, rule: str, message: str) -> None:
        violations.append(
            Violation(
                element_id=element.element_id,
                row=element.row,
                category=element.category,
                field=field,
                severity=severity,
                rule=rule,
                message=message,
            )
        )

    category = _present(element, "Category")

    for field_name in _effective_required_fields(config, category):
        if _present(element, field_name) is None:
            add(
                field_name,
                Severity.CRITICAL,
                "MISSING_REQUIRED_FIELD",
                f"Required field '{field_name}' is missing or empty.",
            )

    if element.element_id:
        if element.element_id in seen_element_ids:
            add(
                "ElementID",
                Severity.CRITICAL,
                "DUPLICATE_ELEMENT_ID",
                f"Duplicate ElementID '{element.element_id}' "
                f"(first seen at row {seen_element_ids[element.element_id]}).",
            )
        else:
            seen_element_ids[element.element_id] = element.row or 0

    if element.asset_id:
        if element.asset_id in seen_asset_ids:
            add(
                "AssetID",
                Severity.CRITICAL,
                "DUPLICATE_ASSET_ID",
                f"Duplicate AssetID '{element.asset_id}' "
                f"(first seen at row {seen_asset_ids[element.asset_id]}).",
            )
        else:
            seen_asset_ids[element.asset_id] = element.row or 0

    if category is not None and config.categories and config.rule_for(category) is None:
        add(
            "Category",
            Severity.WARNING,
            "UNKNOWN_CATEGORY",
            f"Category '{category}' has no category-specific rules in the configuration.",
        )

    fire_rating = _present(element, "FireRating")
    if fire_rating is not None:
        allowed = config.allowed_fire_ratings_for(category)
        if allowed and fire_rating not in allowed:
            add(
                "FireRating",
                Severity.CRITICAL,
                "INVALID_FIRE_RATING",
                f"FireRating '{fire_rating}' is not allowed for category "
                f"'{category or 'unknown'}' (allowed: {', '.join(allowed)}).",
            )

    level = _present(element, "Level")
    if level is not None:
        allowed_levels = config.allowed_levels_for(category)
        if allowed_levels and level not in allowed_levels:
            add(
                "Level",
                Severity.WARNING,
                "INVALID_LEVEL",
                f"Level '{level}' is not a valid level for category "
                f"'{category or 'unknown'}' (allowed: {', '.join(allowed_levels)}).",
            )

    family = _present(element, "Family")
    if family is not None and family in config.generic_family_values:
        add(
            "Family",
            Severity.INFO,
            "GENERIC_FAMILY",
            f"Family '{family}' is a generic placeholder value.",
        )
    material = _present(element, "Material")
    if material is not None and material in config.generic_material_values:
        add(
            "Material",
            Severity.INFO,
            "GENERIC_MATERIAL",
            f"Material '{material}' is a generic placeholder value.",
        )
    return violations


def _category_statistics(
    element_results: Sequence[ElementResult],
) -> tuple[CategoryStatistics, ...]:
    grouped: dict[str, list[ElementResult]] = {}
    for result in element_results:
        grouped.setdefault(result.element.category or "(missing)", []).append(result)
    stats: list[CategoryStatistics] = []
    for category in sorted(grouped):
        members = grouped[category]
        compliant = sum(1 for r in members if r.compliant)
        stats.append(
            CategoryStatistics(
                category=category,
                total_elements=len(members),
                compliant_elements=compliant,
                non_compliant_elements=len(members) - compliant,
                compliance_percentage=calculate_compliance(compliant, len(members)),
                total_violations=sum(len(r.violations) for r in members),
            )
        )
    return tuple(stats)


def validate_elements(
    elements: Iterable[BIMElement], config: ValidationConfig
) -> ValidationResult:
    """Validate *elements* against *config* and return a full result."""
    element_list = list(elements)
    seen_element_ids: dict[str, int] = {}
    seen_asset_ids: dict[str, int] = {}
    element_results = tuple(
        ElementResult(
            element=element,
            violations=tuple(
                _check_element(element, config, seen_element_ids, seen_asset_ids)
            ),
        )
        for element in element_list
    )
    all_violations = tuple(v for result in element_results for v in result.violations)
    total = len(element_results)
    compliant = sum(1 for r in element_results if r.compliant)
    by_severity = Counter(v.severity.value for v in all_violations)
    summary = ValidationSummary(
        total_elements=total,
        compliant_elements=compliant,
        non_compliant_elements=total - compliant,
        compliance_percentage=calculate_compliance(compliant, total),
        total_violations=len(all_violations),
        violations_by_severity={
            severity.value: by_severity.get(severity.value, 0) for severity in Severity
        },
    )
    return ValidationResult(
        element_results=element_results,
        violations=all_violations,
        summary=summary,
        category_statistics=_category_statistics(element_results),
    )
