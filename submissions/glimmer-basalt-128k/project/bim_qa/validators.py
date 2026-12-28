"""Pure validation of BIM element records.

This module knows nothing about files: it consumes an iterable of
record mappings (as produced by :mod:`bim_qa.parsers`, or directly by
an API / IfcOpenShell / Revit adapter) plus a :class:`RulesConfig`,
and returns a :class:`ValidationReport`.

Severity policy
---------------
Critical: missing ElementID, Category or Level; duplicate ElementID
or AssetID; missing FireRating when the category requires it;
invalid FireRating; invalid Level.
Warning: missing other required fields (including FireRating when the
category does not require it); unknown category.
Info: whitespace trimming and type coercion during normalisation, and
extra fields not named by the configuration. Info never affects
compliance.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Iterable, Mapping
from typing import Any

from bim_qa.config import RulesConfig, default_config
from bim_qa.models import (
    BimElement,
    CategoryStatistics,
    Severity,
    ValidationReport,
    Violation,
)

logger = logging.getLogger(__name__)

# String values treated as "no value" after stripping.
MISSING_SENTINELS = {"", "null", "none", "n/a", "na"}

# Missing fields with these names are Critical; all other missing
# required fields are Warning (FireRating is promoted separately).
CRITICAL_MISSING_FIELDS = {"ElementID", "Category", "Level"}

# Canonical field names keyed by a key with case, spaces and
# underscores removed, so ``element_id``, ``Element ID`` and
# ``ElementID`` all map to ``ElementID``.
_CANONICAL_KEYS = {
    "elementid": "ElementID",
    "category": "Category",
    "family": "Family",
    "type": "Type",
    "level": "Level",
    "firerating": "FireRating",
    "assetid": "AssetID",
    "material": "Material",
}

_FIRE_RATING_PATTERNS = (
    re.compile(r"^(?:ei\s?|r\s?)?(30|45|60|90|120)\s?(?:min(?:s)?|hr(?:s)?|h|hours?)$", re.IGNORECASE),
    re.compile(r"^(?:ei\s?|r\s?)?(30|45|60|90|120)$", re.IGNORECASE),
    re.compile(r"^(1|2)\s?(?:hr(?:s)?|h|hours?)$", re.IGNORECASE),
)

_LEVEL_PATTERN = re.compile(
    r"^(L\d{1,2}|Level\s*\d{1,2}|Ground|Basement(?:\s*\d*)?|Roof)$",
    re.IGNORECASE,
)


def _canonical_key(key: Any) -> str:
    if not isinstance(key, str):
        return str(key)
    compact = re.sub(r"[\s_]+", "", key.strip()).lower()
    return _CANONICAL_KEYS.get(compact, key.strip())


def _normalise_value(value: Any, field_name: str) -> tuple[str | None, list[tuple[str, str]]]:
    """Normalise one raw value.

    Returns ``(normalised_value, info_notes)`` where each note is a
    ``(code, message)`` pair for an Info-level finding.
    """
    notes: list[tuple[str, str]] = []
    if value is None:
        return None, notes
    if isinstance(value, bool):
        notes.append(("type_coerced", f"{field_name} value {value!r} was coerced to a string"))
        return str(value), notes
    if isinstance(value, (int, float)):
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        notes.append(("type_coerced", f"{field_name} numeric value {value!r} was coerced to a string"))
        if field_name == "Level" and isinstance(value, int) and value >= 0:
            return f"L{value:02d}", notes
        return str(value), notes
    if isinstance(value, str):
        stripped = value.strip()
        if stripped.lower() in MISSING_SENTINELS:
            return None, notes
        if stripped != value:
            notes.append(("whitespace_trimmed", f"{field_name} value had surrounding whitespace"))
        return stripped, notes
    # Lists, dicts and other unexpected types have no usable scalar value.
    notes.append(("invalid_value_type", f"{field_name} value of type {type(value).__name__} cannot be used"))
    return None, notes


def _normalise_record(record: Mapping[str, Any], index: int) -> tuple[BimElement, list[Violation]]:
    values: dict[str, str | None] = {}
    pending_notes: list[tuple[str, str, str]] = []
    for raw_key, raw_value in record.items():
        field_name = _canonical_key(raw_key)
        normalised, notes = _normalise_value(raw_value, field_name)
        values[field_name] = normalised
        pending_notes.extend((field_name, code, message) for code, message in notes)
    element = BimElement(index=index, values=values)
    violations = [
        Violation(
            element_id=element.element_id,
            category=element.category,
            field=field_name,
            severity=Severity.INFO,
            code=code,
            message=message,
        )
        for field_name, code, message in pending_notes
    ]
    return element, violations


def _is_valid_fire_rating(value: str, allowed: Iterable[str]) -> bool:
    collapsed = re.sub(r"\s+", " ", value.strip())
    if any(collapsed.casefold() == allowed_value.strip().casefold()
           for allowed_value in allowed):
        return True
    return any(pattern.match(collapsed) for pattern in _FIRE_RATING_PATTERNS)


def _is_valid_level(value: str, allowed: Iterable[str]) -> bool:
    allowed_list = list(allowed)
    if allowed_list:
        return any(value.casefold() == allowed_value.strip().casefold()
                   for allowed_value in allowed_list)
    return bool(_LEVEL_PATTERN.match(value.strip()))


def _violation(element: BimElement, field_name: str, severity: Severity,
               code: str, message: str) -> Violation:
    return Violation(
        element_id=element.element_id,
        category=element.category,
        field=field_name,
        severity=severity,
        code=code,
        message=message,
    )


def validate_elements(
    records: Iterable[Mapping[str, Any]],
    config: RulesConfig | None = None,
) -> ValidationReport:
    """Validate BIM element records against ``config``.

    Args:
        records: Mappings with field names such as ``ElementID``.
        config: Rules to apply; the built-in defaults when ``None``.

    Raises:
        TypeError: If a record is not a mapping.
    """
    if config is None:
        config = default_config()
    known_fields = config.known_fields()
    seen_element_ids: dict[str, int] = {}
    seen_asset_ids: dict[str, int] = {}
    violations: list[Violation] = []
    per_element_blocking: list[bool] = []  # True if Critical/Warning present
    category_totals: dict[str, int] = {}
    category_compliant: dict[str, int] = {}

    for index, record in enumerate(records):
        if not isinstance(record, Mapping):
            raise TypeError(f"record at index {index} is not a mapping: {type(record).__name__}")
        element, record_violations = _normalise_record(record, index)
        found: list[Violation] = list(record_violations)
        category = element.category
        rule = config.get_category_rule(category)

        # Extra fields named by no rule (Info only).
        for field_name in element.values:
            if field_name not in known_fields:
                found.append(_violation(
                    element, field_name, Severity.INFO, "extra_field",
                    f"Field '{field_name}' is not part of the validation configuration",
                ))

        # Unknown category.
        if category is not None and config.categories and rule is None:
            found.append(_violation(
                element, "Category", Severity.WARNING, "unknown_category",
                f"Category '{category}' is not defined in the configuration",
            ))

        # Missing required values.
        for field_name in config.required_fields_for(category):
            if element.get(field_name) is None:
                if field_name == "FireRating":
                    severity = (Severity.CRITICAL if config.fire_rating_required_for(category)
                                else Severity.WARNING)
                elif field_name in CRITICAL_MISSING_FIELDS:
                    severity = Severity.CRITICAL
                else:
                    severity = Severity.WARNING
                found.append(_violation(
                    element, field_name, severity, f"missing_{field_name.lower()}",
                    f"Required field '{field_name}' is missing or empty",
                ))

        # Invalid fire rating (only when a value is present).
        fire_rating = element.get("FireRating")
        if fire_rating is not None and not _is_valid_fire_rating(
            fire_rating, config.valid_fire_ratings_for(category)
        ):
            found.append(_violation(
                element, "FireRating", Severity.CRITICAL, "invalid_fire_rating",
                f"Fire rating '{fire_rating}' is not valid for category '{category or 'Unknown'}'",
            ))

        # Invalid level (only when a value is present).
        level = element.get("Level")
        if level is not None and not _is_valid_level(level, config.allowed_levels_for(category)):
            found.append(_violation(
                element, "Level", Severity.CRITICAL, "invalid_level",
                f"Level '{level}' is not valid for category '{category or 'Unknown'}'",
            ))

        # Duplicates (second and later occurrences; empty values ignored).
        if element.element_id is not None:
            if element.element_id in seen_element_ids:
                found.append(_violation(
                    element, "ElementID", Severity.CRITICAL, "duplicate_element_id",
                    f"Duplicate ElementID '{element.element_id}' (first seen at record {seen_element_ids[element.element_id]})",
                ))
            else:
                seen_element_ids[element.element_id] = index
        asset_id = element.get("AssetID")
        if asset_id is not None:
            if asset_id in seen_asset_ids:
                found.append(_violation(
                    element, "AssetID", Severity.CRITICAL, "duplicate_asset_id",
                    f"Duplicate AssetID '{asset_id}' (first seen at record {seen_asset_ids[asset_id]})",
                ))
            else:
                seen_asset_ids[asset_id] = index

        blocking = any(v.severity in (Severity.CRITICAL, Severity.WARNING) for v in found)
        per_element_blocking.append(blocking)
        violations.extend(found)

        label = category if category is not None else "Unknown"
        category_totals[label] = category_totals.get(label, 0) + 1
        if not blocking:
            category_compliant[label] = category_compliant.get(label, 0) + 1

    total = len(per_element_blocking)
    compliant = sum(1 for blocking in per_element_blocking if not blocking)
    stats = [
        CategoryStatistics(
            category=label,
            total=category_totals[label],
            compliant=category_compliant.get(label, 0),
        )
        for label in sorted(category_totals)
    ]
    logger.info("Validated %d element(s): %d compliant, %d violation(s)", total, compliant, len(violations))
    return ValidationReport(
        total_elements=total,
        compliant_elements=compliant,
        violations=violations,
        category_statistics=stats,
    )
