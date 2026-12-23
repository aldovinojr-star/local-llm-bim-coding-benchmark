"""Pure validation logic, independent of file parsing.

:func:`validate_elements` consumes :class:`BIMElement` instances and a
:class:`ValidationConfig` and returns a :class:`ValidationReport`.  It
performs no I/O, which makes it directly reusable by FastAPI,
IfcOpenShell or Revit adapters that supply elements in memory.

Severity policy
---------------
* ``MISSING_REQUIRED`` — Critical (global or category-specific required
  field is empty).
* ``DUPLICATE_ELEMENT_ID`` — Critical (second and later occurrences).
* ``DUPLICATE_ASSET_ID`` — Warning (second and later occurrences).
* ``INVALID_FIRE_RATING`` — Critical when the category requires a fire
  rating, otherwise Warning.
* ``INVALID_LEVEL`` — Warning.
* ``UNKNOWN_CATEGORY`` — Warning (category not present in the config).
* ``GENERIC_MATERIAL`` — Info (material is a placeholder such as "TBD").

An element is compliant when it has no Critical or Warning violation.
Info violations never affect compliance.
"""

from __future__ import annotations

import logging
from collections import Counter

from .config import CategoryRule, ValidationConfig
from .models import (
    FIELD_ASSET_ID,
    FIELD_CATEGORY,
    FIELD_ELEMENT_ID,
    FIELD_FIRE_RATING,
    FIELD_LEVEL,
    FIELD_MATERIAL,
    BIMElement,
    CategoryStats,
    Severity,
    ValidationReport,
    Violation,
)

logger = logging.getLogger(__name__)


def _matches(value: str, allowed: tuple[str, ...]) -> bool:
    """Case-insensitive membership check against an allowed-value list."""
    lowered = value.strip().lower()
    return any(lowered == option.lower() for option in allowed)


def _lookup_rule(config: ValidationConfig, category: str) -> CategoryRule | None:
    """Return the category rule for ``category`` (case-insensitive) or None."""
    for name, rule in config.category_rules.items():
        if name.lower() == category.strip().lower():
            return rule
    return None


def validate_element(
    element: BIMElement,
    config: ValidationConfig,
    seen_element_ids: Counter[str] | None = None,
    seen_asset_ids: Counter[str] | None = None,
) -> list[Violation]:
    """Validate a single element, optionally tracking duplicate IDs.

    ``seen_element_ids`` / ``seen_asset_ids`` are counters of IDs seen
    *before* this element; callers validating a batch pass shared
    counters so duplicates are detected across the dataset.
    """
    violations: list[Violation] = []
    rule = _lookup_rule(config, element.category) if element.category else None

    def add(field: str, severity: Severity, code: str, message: str) -> None:
        violations.append(
            Violation(
                element_id=element.element_id,
                field=field,
                severity=severity,
                code=code,
                message=message,
                source_index=element.source_index,
            )
        )

    # Duplicate identifiers (only non-empty IDs; first occurrence is clean).
    if element.element_id and seen_element_ids is not None and seen_element_ids[element.element_id]:
        add(FIELD_ELEMENT_ID, Severity.CRITICAL, "DUPLICATE_ELEMENT_ID",
            f"Duplicate ElementID '{element.element_id}'.")
    if element.asset_id and seen_asset_ids is not None and seen_asset_ids[element.asset_id]:
        add(FIELD_ASSET_ID, Severity.WARNING, "DUPLICATE_ASSET_ID",
            f"Duplicate AssetID '{element.asset_id}'.")

    # Required fields (category rule overrides the global list when set).
    required = rule.required_fields if rule is not None and rule.required_fields else config.required_parameters
    for field_name in required:
        if not element.get(field_name).strip():
            add(field_name, Severity.CRITICAL, "MISSING_REQUIRED",
                f"Required parameter '{field_name}' is missing or empty.")

    if not element.category:
        # Already reported as missing; do not double-report as unknown.
        pass
    elif rule is None:
        add(FIELD_CATEGORY, Severity.WARNING, "UNKNOWN_CATEGORY",
            f"Category '{element.category}' has no configured validation rules.")

    # Level validity (only when present; absence is a missing-required issue).
    if element.level:
        allowed_levels = rule.valid_levels if rule is not None and rule.valid_levels else config.valid_levels
        if not _matches(element.level, allowed_levels):
            add(FIELD_LEVEL, Severity.WARNING, "INVALID_LEVEL",
                f"Level '{element.level}' is not a valid level. "
                f"Allowed: {', '.join(allowed_levels)}.")

    # Fire-rating validity (only when present).
    if element.fire_rating:
        allowed_ratings = (
            rule.valid_fire_ratings
            if rule is not None and rule.valid_fire_ratings
            else config.valid_fire_ratings
        )
        if not _matches(element.fire_rating, allowed_ratings):
            severity = (
                Severity.CRITICAL
                if rule is not None and rule.fire_rating_required
                else Severity.WARNING
            )
            add(FIELD_FIRE_RATING, severity, "INVALID_FIRE_RATING",
                f"FireRating '{element.fire_rating}' is not valid for category "
                f"'{element.category or 'Unknown'}'. Allowed: {', '.join(allowed_ratings)}.")

    # Advisory checks (Info only).
    if element.material and _matches(element.material, config.generic_materials):
        add(FIELD_MATERIAL, Severity.INFO, "GENERIC_MATERIAL",
            f"Material '{element.material}' is a placeholder, not a specified material.")

    return violations


def validate_elements(
    elements: list[BIMElement],
    config: ValidationConfig,
    source_file: str | None = None,
) -> ValidationReport:
    """Validate a batch of elements and build a :class:`ValidationReport`."""
    seen_element_ids: Counter[str] = Counter()
    seen_asset_ids: Counter[str] = Counter()
    all_violations: list[Violation] = []

    for element in elements:
        all_violations.extend(
            validate_element(element, config, seen_element_ids, seen_asset_ids)
        )
        if element.element_id:
            seen_element_ids[element.element_id] += 1
        if element.asset_id:
            seen_asset_ids[element.asset_id] += 1

    non_compliant_indexes = {
        v.source_index
        for v in all_violations
        if v.severity in (Severity.CRITICAL, Severity.WARNING)
    }
    compliant = sum(1 for e in elements if e.source_index not in non_compliant_indexes)
    compliance = round(compliant / len(elements) * 100, 2) if elements else None
    logger.info(
        "Validated %d elements: %d compliant (compliance=%s), %d violations",
        len(elements), compliant, compliance, len(all_violations),
    )

    # Category statistics in first-seen category order.
    category_stats: list[CategoryStats] = []
    seen_categories: dict[str, list[BIMElement]] = {}
    for element in elements:
        key = element.category if element.category else "Unknown"
        seen_categories.setdefault(key, []).append(element)
    for category, members in seen_categories.items():
        member_indexes = {e.source_index for e in members}
        member_compliant = sum(1 for i in member_indexes if i not in non_compliant_indexes)
        member_violations = [
            v for v in all_violations if v.source_index in member_indexes
        ]
        category_stats.append(
            CategoryStats(
                category=category,
                total_elements=len(members),
                compliant_elements=member_compliant,
                non_compliant_elements=len(members) - member_compliant,
                compliance_percentage=(
                    round(member_compliant / len(members) * 100, 2) if members else None
                ),
                critical_count=sum(1 for v in member_violations if v.severity is Severity.CRITICAL),
                warning_count=sum(1 for v in member_violations if v.severity is Severity.WARNING),
                info_count=sum(1 for v in member_violations if v.severity is Severity.INFO),
            )
        )

    return ValidationReport(
        total_elements=len(elements),
        compliant_elements=compliant,
        non_compliant_elements=len(elements) - compliant,
        compliance_percentage=compliance,
        violations=all_violations,
        category_stats=category_stats,
        source_file=source_file,
    )
