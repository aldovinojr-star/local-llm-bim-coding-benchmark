"""Pure validation engine for BIM elements.

The engine consumes :class:`~bim_qaqc.models.BIMElement` objects and a
:class:`~bim_qaqc.config.RuleConfig` and produces
:class:`~bim_qaqc.models.Violation` objects.  It performs **no file I/O**, so
it can be embedded in FastAPI request handlers, IfcOpenShell pipelines or
Revit add-ins without any parsing dependency.
"""

from __future__ import annotations

import logging
from collections import Counter
from typing import Sequence

from .config import RuleConfig
from .models import BIMElement, Violation, severity_rank

logger = logging.getLogger(__name__)

#: Field -> rule id mapping for naming-convention pattern checks.
_PATTERN_RULES = {
    "ElementID": "element_id_pattern",
    "AssetID": "asset_id_pattern",
}


class ValidationEngine:
    """Validate BIM elements against an external rule configuration.

    Detected rule families:

    * ``required_field_missing``  -- globally required field absent/empty.
    * ``category_field_missing``  -- category-specific required field absent.
    * ``duplicate_element_id``    -- ElementID appears more than once.
    * ``duplicate_asset_id``      -- AssetID appears more than once.
    * ``invalid_fire_rating``     -- rating not allowed (globally or per category).
    * ``invalid_level``           -- level not allowed (globally or per category).
    * ``unknown_category``        -- category absent from the configuration.
    * ``element_id_pattern`` / ``asset_id_pattern`` -- naming conventions.

    Example:
        >>> from bim_qaqc.config import load_rule_config
        >>> engine = ValidationEngine(load_rule_config("config/default_rules.json"))
        >>> violations = engine.validate(elements)  # doctest: +SKIP
    """

    def __init__(self, config: RuleConfig) -> None:
        """Store the rule configuration used for all validations."""
        self._config = config

    @property
    def config(self) -> RuleConfig:
        """The rule configuration backing this engine."""
        return self._config

    def validate(self, elements: Sequence[BIMElement]) -> list[Violation]:
        """Validate *elements* and return findings sorted by position/severity.

        Args:
            elements: Dataset elements in source order.

        Returns:
            All violations, sorted by source index, then severity rank
            (Critical first), then rule id.
        """
        violations: list[Violation] = []
        for element in elements:
            violations.extend(self._check_element(element))
        violations.extend(self._check_duplicates(elements))
        violations.sort(
            key=lambda v: (v.source_index, severity_rank(v.severity), v.rule_id)
        )
        logger.debug(
            "Validated %d element(s); found %d violation(s).",
            len(elements),
            len(violations),
        )
        return violations

    # ------------------------------------------------------------------ #
    # Per-element checks
    # ------------------------------------------------------------------ #
    def _check_element(self, element: BIMElement) -> list[Violation]:
        """Run all per-element checks for a single element."""
        config = self._config
        findings: list[Violation] = []

        for field_name in config.required_fields:
            if element.is_missing(field_name):
                findings.append(
                    self._violation(
                        element,
                        "required_field_missing",
                        f"Required field '{field_name}' is missing or empty.",
                    )
                )

        category_rules = config.categories.get(element.category)
        if element.category and category_rules is None:
            findings.append(
                self._violation(
                    element,
                    "unknown_category",
                    f"Category '{element.category}' is not defined in the "
                    f"rule configuration.",
                )
            )
        elif category_rules is not None:
            for field_name in category_rules.required_fields:
                if element.is_missing(field_name):
                    findings.append(
                        self._violation(
                            element,
                            "category_field_missing",
                            f"Category '{element.category}' requires field "
                            f"'{field_name}', which is missing or empty.",
                        )
                    )

        findings.extend(self._check_fire_rating(element, category_rules))
        findings.extend(self._check_level(element, category_rules))
        findings.extend(self._check_patterns(element))
        return findings

    def _check_fire_rating(
        self, element: BIMElement, category_rules
    ) -> list[Violation]:
        """Validate FireRating against category-specific or global allow-list."""
        fire = element.normalized("FireRating")
        if not fire:
            return []
        allowed = (
            category_rules.valid_fire_ratings
            if category_rules is not None
            and category_rules.valid_fire_ratings is not None
            else self._config.valid_fire_ratings
        )
        if not _matches_any(fire, allowed):
            category = element.category or "<unknown>"
            return [
                self._violation(
                    element,
                    "invalid_fire_rating",
                    f"Fire rating '{fire}' is not valid for category "
                    f"'{category}'. Allowed values: {', '.join(allowed)}.",
                )
            ]
        return []

    def _check_level(self, element: BIMElement, category_rules) -> list[Violation]:
        """Validate Level against category-specific or global allow-list."""
        value = element.normalized("Level")
        if not value:
            return []
        allowed = (
            category_rules.valid_levels
            if category_rules is not None
            and category_rules.valid_levels is not None
            else self._config.valid_levels
        )
        if not _matches_any(value, allowed):
            return [
                self._violation(
                    element,
                    "invalid_level",
                    f"Level '{value}' is not valid. Allowed values: "
                    f"{', '.join(allowed)}.",
                )
            ]
        return []

    def _check_patterns(self, element: BIMElement) -> list[Violation]:
        """Validate ElementID/AssetID against configured naming patterns."""
        findings: list[Violation] = []
        for field_name, rule_id in _PATTERN_RULES.items():
            pattern = self._config.id_patterns.get(field_name)
            value = element.normalized(field_name)
            if pattern is not None and value and not pattern.fullmatch(value):
                findings.append(
                    self._violation(
                        element,
                        rule_id,
                        f"Value '{value}' for '{field_name}' does not match "
                        f"the required pattern '{pattern.pattern}'.",
                    )
                )
        return findings

    # ------------------------------------------------------------------ #
    # Dataset-level checks
    # ------------------------------------------------------------------ #
    def _check_duplicates(self, elements: Sequence[BIMElement]) -> list[Violation]:
        """Flag repeated ElementIDs and AssetIDs.

        The first occurrence of an identifier is treated as the original;
        every subsequent occurrence produces one violation, so an id seen
        *n* times yields *n - 1* findings.
        """
        findings: list[Violation] = []
        for field_name, rule_id in (
            ("ElementID", "duplicate_element_id"),
            ("AssetID", "duplicate_asset_id"),
        ):
            counts = Counter(
                element.normalized(field_name)
                for element in elements
                if element.normalized(field_name)
            )
            seen: Counter[str] = Counter()
            for element in elements:
                value = element.normalized(field_name)
                if not value or counts[value] <= 1:
                    continue
                seen[value] += 1
                if seen[value] > 1:
                    findings.append(
                        self._violation(
                            element,
                            rule_id,
                            f"{field_name} '{value}' appears "
                            f"{counts[value]} times in the dataset; "
                            f"duplicate occurrences are invalid.",
                        )
                    )
        return findings

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #
    def _violation(
        self, element: BIMElement, rule_id: str, message: str
    ) -> Violation:
        """Build a :class:`Violation` with the configured severity."""
        return Violation(
            rule_id=rule_id,
            severity=self._config.severity_for(rule_id),
            message=message,
            element_id=element.label,
            category=element.category,
            source_index=element.source_index,
        )


def _matches_any(value: str, allowed: Sequence[str]) -> bool:
    """Case-insensitive, whitespace-tolerant membership test."""
    needle = value.strip().casefold()
    return any(needle == candidate.strip().casefold() for candidate in allowed)
