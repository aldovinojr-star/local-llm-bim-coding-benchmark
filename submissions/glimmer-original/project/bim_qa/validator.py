"""Validation engine: pure logic over :class:`BimElement` objects.

The validator knows nothing about CSV/JSON, files or reports, so it can be
driven by any adapter (CLI, FastAPI, IfcOpenShell, Revit).  All thresholds
and severities come from :class:`ValidationConfig`.
"""

from __future__ import annotations

import logging
import re
from collections import Counter, defaultdict
from typing import Sequence

from .config import CategoryRule, ValidationConfig
from .models import (
    BimElement,
    CategoryStatistics,
    ElementResult,
    Severity,
    ValidationResult,
    Violation,
)

logger = logging.getLogger(__name__)

_FIRE_RATING_RE = re.compile(
    r"^\s*(\d+(?:\.\d+)?)\s*(min|mins|minute|minutes|hr|h|hour|hours)?\s*$",
    re.IGNORECASE,
)
_NONE_LIKE = {"none", "n/a", "na", "nil", "-", "--"}


def canonical_fire_rating(value: str) -> str | None:
    """Canonicalise a fire rating to ``"None"`` or ``"<minutes> min"``.

    Handles ``"60"``, ``"60 min"``, ``"60 minutes"``, ``"1 hr"``,
    ``"2 hours"`` and ``"None"``.  Returns ``None`` when unparseable.
    """
    text = value.strip().lower()
    if text in _NONE_LIKE:
        return "None"
    match = _FIRE_RATING_RE.match(text)
    if not match:
        return None
    amount, unit = float(match.group(1)), (match.group(2) or "").lower()
    minutes = amount * 60 if unit in ("hr", "h", "hour", "hours") else amount
    if minutes != int(minutes):
        return None
    return f"{int(minutes)} min"


def _canonical_set(values: Sequence[str]) -> set[str]:
    """Canonicalise a collection of fire ratings, dropping unparseable ones."""
    result = set()
    for value in values:
        canonical = canonical_fire_rating(value)
        if canonical is not None:
            result.add(canonical)
    return result


class Validator:
    """Validates BIM elements against a :class:`ValidationConfig`."""

    def __init__(self, config: ValidationConfig) -> None:
        self.config = config
        self._level_lookup = config.level_lookup()

    # -- individual checks -------------------------------------------------

    def _check_missing_required(
        self, element: BimElement, rule: CategoryRule | None, violations: list[Violation]
    ) -> None:
        """Flag absent required fields, including category-specific ones."""
        required = list(self.config.required_fields)
        if rule is not None:
            for name in rule.required_fields:
                if name not in required:
                    required.append(name)
        for name in required:
            # Missing FireRating on a fire-rated category is reported once
            # (as Critical) by _check_fire_rating.
            if name == "FireRating" and rule is not None and rule.fire_rating_required:
                continue
            if element.get_field(name) is None:
                violations.append(
                    Violation(
                        element_id=element.element_id,
                        category=element.category,
                        field=name,
                        rule="missing_required",
                        severity=self.config.severity_for_missing(name),
                        message=f"Required field '{name}' is missing or empty",
                        source_index=element.source_index,
                    )
                )

    def _check_invalid_types(self, element: BimElement, violations: list[Violation]) -> None:
        for name in element.invalid_type_fields:
            violations.append(
                Violation(
                    element_id=element.element_id,
                    category=element.category,
                    field=name,
                    rule="invalid_type",
                    severity=self.config.invalid_type_severity,
                    message=f"Field '{name}' has an unusable data type",
                    source_index=element.source_index,
                )
            )

    def _check_level(self, element: BimElement, violations: list[Violation]) -> None:
        if element.level is None:
            return
        canonical = self._level_lookup.get(element.level.lower())
        if canonical is None:
            violations.append(
                Violation(
                    element_id=element.element_id,
                    category=element.category,
                    field="Level",
                    rule="invalid_level",
                    severity=self.config.invalid_level_severity,
                    message=f"Level '{element.level}' is not a valid level",
                    value=element.level,
                    source_index=element.source_index,
                )
            )
        elif canonical != element.level:
            # Valid level, but written in a different case/spelling: Info only.
            violations.append(
                Violation(
                    element_id=element.element_id,
                    category=element.category,
                    field="Level",
                    rule="level_format",
                    severity=Severity.INFO,
                    message=f"Level '{element.level}' should be written as '{canonical}'",
                    value=element.level,
                    source_index=element.source_index,
                )
            )

    def _check_fire_rating(
        self, element: BimElement, rule: CategoryRule | None, violations: list[Violation]
    ) -> None:
        if element.fire_rating is None:
            # A missing FireRating for a fire-rated category is Critical.
            if rule is not None and rule.fire_rating_required:
                violations.append(
                    Violation(
                        element_id=element.element_id,
                        category=element.category,
                        field="FireRating",
                        rule="missing_required",
                        severity=Severity.CRITICAL,
                        message=(
                            f"FireRating is required for category '{element.category}' "
                            "but is missing"
                        ),
                        source_index=element.source_index,
                    )
                )
            return
        canonical = canonical_fire_rating(element.fire_rating)
        allowed = _canonical_set(self.config.allowed_fire_ratings_for(element.category))
        if canonical is None or canonical not in allowed:
            violations.append(
                Violation(
                    element_id=element.element_id,
                    category=element.category,
                    field="FireRating",
                    rule="invalid_fire_rating",
                    severity=self.config.invalid_fire_rating_severity,
                    message=f"FireRating '{element.fire_rating}' is not a valid fire rating",
                    value=element.fire_rating,
                    source_index=element.source_index,
                )
            )
        elif element.fire_rating.strip() != canonical and canonical != "None":
            violations.append(
                Violation(
                    element_id=element.element_id,
                    category=element.category,
                    field="FireRating",
                    rule="fire_rating_format",
                    severity=Severity.INFO,
                    message=(
                        f"FireRating '{element.fire_rating}' should be written as '{canonical}'"
                    ),
                    value=element.fire_rating,
                    source_index=element.source_index,
                )
            )

    def _check_category_rules(
        self, element: BimElement, rule: CategoryRule | None, violations: list[Violation]
    ) -> None:
        if element.category is None:
            return  # Already reported as a missing required field.
        if rule is None:
            violations.append(
                Violation(
                    element_id=element.element_id,
                    category=element.category,
                    field="Category",
                    rule="unknown_category",
                    severity=self.config.unknown_category_severity,
                    message=f"Category '{element.category}' is not defined in the configuration",
                    value=element.category,
                    source_index=element.source_index,
                )
            )
            return
        if element.material is not None and not rule.is_material_allowed(element.material):
            violations.append(
                Violation(
                    element_id=element.element_id,
                    category=element.category,
                    field="Material",
                    rule="material_not_allowed",
                    severity=self.config.material_not_allowed_severity,
                    message=(
                        f"Material '{element.material}' is not allowed for category "
                        f"'{element.category}'"
                    ),
                    value=element.material,
                    source_index=element.source_index,
                )
            )

    # -- main entry point ----------------------------------------------------

    def validate(
        self, elements: Sequence[BimElement], source_file: str | None = None
    ) -> ValidationResult:
        """Validate a sequence of elements.

        Args:
            elements: Elements to validate, in source order.
            source_file: Optional origin label stored on the result.

        Returns:
            A :class:`ValidationResult` with per-element outcomes, all
            violations and per-category statistics.
        """
        logger.info("Validating %d element(s)", len(elements))
        seen_element_ids: Counter[str] = Counter()
        seen_asset_ids: Counter[str] = Counter()
        element_results: list[ElementResult] = []
        all_violations: list[Violation] = []

        for element in elements:
            violations: list[Violation] = []
            rule = self.config.rule_for(element.category)

            self._check_missing_required(element, rule, violations)
            self._check_invalid_types(element, violations)
            self._check_level(element, violations)
            self._check_fire_rating(element, rule, violations)
            self._check_category_rules(element, rule, violations)

            if element.element_id:
                seen_element_ids[element.element_id] += 1
                if seen_element_ids[element.element_id] > 1:
                    violations.append(
                        Violation(
                            element_id=element.element_id,
                            category=element.category,
                            field="ElementID",
                            rule="duplicate_element_id",
                            severity=self.config.duplicate_element_id_severity,
                            message=f"ElementID '{element.element_id}' appears more than once",
                            value=element.element_id,
                            source_index=element.source_index,
                        )
                    )
            if element.asset_id:
                seen_asset_ids[element.asset_id] += 1
                if seen_asset_ids[element.asset_id] > 1:
                    violations.append(
                        Violation(
                            element_id=element.element_id,
                            category=element.category,
                            field="AssetID",
                            rule="duplicate_asset_id",
                            severity=self.config.duplicate_asset_id_severity,
                            message=f"AssetID '{element.asset_id}' appears more than once",
                            value=element.asset_id,
                            source_index=element.source_index,
                        )
                    )
            element_results.append(
                ElementResult(
                    element_id=element.element_id,
                    category=element.category,
                    source_index=element.source_index,
                    violations=violations,
                )
            )
            all_violations.extend(violations)

        return ValidationResult(
            element_results=element_results,
            violations=all_violations,
            category_statistics=self._category_statistics(element_results),
            source_file=source_file,
        )

    @staticmethod
    def _category_statistics(
        element_results: Sequence[ElementResult],
    ) -> dict[str, CategoryStatistics]:
        """Aggregate compliance/violation counts per category (``Unknown`` if unset)."""
        grouped: dict[str, list[ElementResult]] = defaultdict(list)
        for result in element_results:
            grouped[result.category or "Unknown"].append(result)

        stats: dict[str, CategoryStatistics] = {}
        for category in sorted(grouped):
            members = grouped[category]
            compliant = sum(1 for member in members if member.compliant)
            stats[category] = CategoryStatistics(
                category=category,
                total=len(members),
                compliant=compliant,
                compliance_percentage=round(compliant / len(members) * 100, 2),
                critical=sum(1 for m in members for v in m.violations if v.severity == Severity.CRITICAL),
                warning=sum(1 for m in members for v in m.violations if v.severity == Severity.WARNING),
                info=sum(1 for m in members for v in m.violations if v.severity == Severity.INFO),
            )
        return stats
