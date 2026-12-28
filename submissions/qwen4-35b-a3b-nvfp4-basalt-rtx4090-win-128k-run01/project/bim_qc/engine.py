"""The core BIM QA/QC validation engine.

The engine consumes plain dictionaries (as produced by :mod:`bim_qc.parsers`
or by any other source such as a REST payload or an IFC import) and applies
the rules defined in a :class:`~bim_qc.config.RuleConfig`. It performs no
file I/O itself.

Checks performed:
- missing required values (including whitespace-only and null values),
- duplicate ElementIDs and AssetIDs,
- invalid fire ratings (allow-list and category requirements),
- invalid levels (allow-list),
- category-specific required fields and material allow-lists,
- informational rules (Info severity; never affect compliance).
"""

from __future__ import annotations

import logging
from typing import Any, Iterable, Optional

from bim_qc.config import RuleConfig
from bim_qc.models import CategoryStats, Severity, ValidationReport, Violation

logger = logging.getLogger(__name__)

# Rule identifiers
RULE_REQUIRED_MISSING = "REQ-MISSING"
RULE_TYPE_INVALID = "TYPE-INVALID"
RULE_DUPLICATE_ELEMENT = "DUP-ELEMENT"
RULE_DUPLICATE_ASSET = "DUP-ASSET"
RULE_FIRE_INVALID = "FIRE-INVALID"
RULE_FIRE_MISSING_CATEGORY = "FIRE-MISSING-CATEGORY"
RULE_LEVEL_INVALID = "LEVEL-INVALID"
RULE_CATEGORY_REQUIRED = "CAT-REQUIRED"
RULE_MATERIAL_NOT_ALLOWED = "MAT-NOT-ALLOWED"
RULE_INFO = "INFO"

# Values treated as null-like after string normalization.
_NULL_TOKENS = frozenset({"", "none", "null", "nan", "n/a"})


def _normalize_key(key: Any) -> str:
    """Normalize a field name to a stripped string."""
    return str(key).strip() if key is not None else ""


def _normalize_value(value: Any) -> tuple[Optional[str], bool]:
    """Normalize a raw field value.

    Returns:
        A ``(value, type_invalid)`` tuple. Scalars (str/int/float/bool) are
        converted to stripped strings; ``None`` and null-like tokens become
        ``None``; non-scalar values (dict/list) are reported as type-invalid
        and treated as missing.
    """
    if value is None:
        return None, False
    if isinstance(value, bool):
        return ("True" if value else "False"), False
    if isinstance(value, (int, float)):
        return str(value), False
    if isinstance(value, str):
        stripped = value.strip()
        if stripped.lower() in _NULL_TOKENS:
            return None, False
        return stripped, False
    # dict, list, or any other unsupported container type
    return None, True


class ValidationEngine:
    """Applies a :class:`RuleConfig` to a collection of raw element dicts."""

    def __init__(self, config: RuleConfig) -> None:
        self._config = config

    # -- public API -----------------------------------------------------

    def validate(
        self, elements: Iterable[dict[str, Any]], input_files: Optional[list[str]] = None
    ) -> ValidationReport:
        """Validate every element and return a complete :class:`ValidationReport`.

        Args:
            elements: Raw element records (dicts of arbitrary values).
            input_files: Optional list of source file names recorded in the report.

        Returns:
            A report with per-element violations, category statistics and
            compliance counts.
        """
        config = self._config
        report = ValidationReport(input_files=list(input_files or []))
        seen_element_ids: dict[str, int] = {}
        seen_asset_ids: dict[str, int] = {}

        for index, raw in enumerate(elements):
            element_violations = self._validate_element(
                raw, index, seen_element_ids, seen_asset_ids
            )
            report.violations.extend(element_violations)

            values = self.normalize_element(raw)
            category = values.get("Category") or "unknown"
            stats = report.category_stats.setdefault(category, CategoryStats())
            stats.total_elements += 1
            blocking = [
                v
                for v in element_violations
                if v.severity in (Severity.CRITICAL, Severity.WARNING)
            ]
            stats.critical += sum(
                1 for v in element_violations if v.severity is Severity.CRITICAL
            )
            stats.warning += sum(
                1 for v in element_violations if v.severity is Severity.WARNING
            )
            stats.info += sum(
                1 for v in element_violations if v.severity is Severity.INFO
            )
            if not blocking:
                stats.compliant_elements += 1
                report.compliant_elements += 1
            report.total_elements += 1

        logger.info(
            "Validated %d elements: %d compliant, %d violations",
            report.total_elements,
            report.compliant_elements,
            len(report.violations),
        )
        return report

    # -- helpers --------------------------------------------------------

    @staticmethod
    def normalize_element(raw: dict[str, Any]) -> dict[str, Optional[str]]:
        """Normalize an element dict: strip keys, trim values, null-like -> None."""
        normalized: dict[str, Optional[str]] = {}
        for key, value in raw.items():
            normalized[_normalize_key(key)] = _normalize_value(value)[0]
        return normalized

    def _validate_element(
        self,
        raw: dict[str, Any],
        index: int,
        seen_element_ids: dict[str, int],
        seen_asset_ids: dict[str, int],
    ) -> list[Violation]:
        """Run all rule checks against a single raw element."""
        config = self._config
        violations: list[Violation] = []
        values: dict[str, Optional[str]] = {}
        type_invalid_keys: set[str] = set()
        for key, value in raw.items():
            norm_key = _normalize_key(key)
            norm_value, type_invalid = _normalize_value(value)
            values[norm_key] = norm_value
            if type_invalid:
                type_invalid_keys.add(norm_key)

        element_id = values.get("ElementID") or f"row-{index + 1}"
        category = values.get("Category") or "unknown"

        def add(rule_id: str, severity: Severity, message: str) -> None:
            violations.append(
                Violation(rule_id, element_id, category, severity, message)
            )

        # 1. Unsupported (non-scalar) value types.
        for key in sorted(type_invalid_keys):
            add(
                RULE_TYPE_INVALID,
                Severity.WARNING,
                f"Field '{key}' has an unsupported value type "
                f"(object/array); treated as missing",
            )

        # 2. Globally required fields.
        for field_name in config.required_fields:
            if values.get(field_name) is None:
                add(
                    RULE_REQUIRED_MISSING,
                    Severity.CRITICAL,
                    f"Missing required value for '{field_name}'",
                )

        # 3. Category-specific required fields.
        cat_rule = config.category_rules.get(category)
        if cat_rule is not None:
            for field_name in cat_rule.required_fields:
                # Skip fields already covered by the global required check
                # to avoid duplicate findings for the same problem.
                if field_name in config.required_fields:
                    continue
                if values.get(field_name) is None:
                    add(
                        RULE_CATEGORY_REQUIRED,
                        Severity.CRITICAL,
                        f"Category '{category}' requires '{field_name}'",
                    )
            # 4. Category material allow-list.
            material = values.get("Material")
            if (
                cat_rule.allowed_materials is not None
                and material is not None
                and material not in cat_rule.allowed_materials
            ):
                add(
                    RULE_MATERIAL_NOT_ALLOWED,
                    Severity.WARNING,
                    f"Material '{material}' is not allowed for category "
                    f"'{category}' (allowed: "
                    f"{', '.join(sorted(cat_rule.allowed_materials))})",
                )
            # 5. Category fire-rating requirement (stricter than global list).
            if (
                cat_rule.fire_rating_required
                and values.get("FireRating") is None
                and "FireRating" not in config.required_fields
            ):
                add(
                    RULE_FIRE_MISSING_CATEGORY,
                    Severity.CRITICAL,
                    f"Category '{category}' requires a FireRating value",
                )
        elif category != "unknown":
            # 6. Unknown category -> informational only.
            add(
                RULE_INFO,
                Severity.INFO,
                f"Category '{category}' is not defined in the rule "
                f"configuration; only global rules were applied",
            )

        # 7. Fire rating allow-list.
        fire = values.get("FireRating")
        if fire is not None and config.allowed_fire_ratings:
            if fire not in config.allowed_fire_ratings:
                add(
                    RULE_FIRE_INVALID,
                    config.fire_rating_severity,
                    f"Fire rating '{fire}' is not valid (allowed: "
                    f"{', '.join(sorted(config.allowed_fire_ratings))})",
                )

        # 8. Level allow-list.
        level = values.get("Level")
        if level is not None and config.allowed_levels:
            if level not in config.allowed_levels:
                add(
                    RULE_LEVEL_INVALID,
                    config.level_severity,
                    f"Level '{level}' is not valid (allowed: "
                    f"{', '.join(sorted(config.allowed_levels))})",
                )

        # 9. Informational rules (never affect compliance).
        for info_rule in config.info_rules.values():
            value = values.get(info_rule.field)
            if value is not None and value.upper() in info_rule.values:
                add(RULE_INFO, Severity.INFO, info_rule.message)

        # 10. Duplicate detection.
        elem_id_raw = values.get("ElementID")
        if elem_id_raw is not None:
            if elem_id_raw in seen_element_ids:
                severity = config.duplicate_severities.get(
                    "ElementID", Severity.CRITICAL
                )
                add(
                    RULE_DUPLICATE_ELEMENT,
                    severity,
                    f"Duplicate ElementID '{elem_id_raw}' "
                    f"(first seen in element {seen_element_ids[elem_id_raw]})",
                )
            else:
                seen_element_ids[elem_id_raw] = index + 1

        asset_id_raw = values.get("AssetID")
        if asset_id_raw is not None:
            if asset_id_raw in seen_asset_ids:
                severity = config.duplicate_severities.get(
                    "AssetID", Severity.WARNING
                )
                add(
                    RULE_DUPLICATE_ASSET,
                    severity,
                    f"Duplicate AssetID '{asset_id_raw}' "
                    f"(first seen in element {seen_asset_ids[asset_id_raw]})",
                )
            else:
                seen_asset_ids[asset_id_raw] = index + 1

        return violations
