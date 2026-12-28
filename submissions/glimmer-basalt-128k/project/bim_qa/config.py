"""External JSON configuration for category-specific validation rules.

Configuration schema::

    {
      "required_fields": ["ElementID", ...],
      "global": {
        "allowed_levels": ["L01", "L02"],
        "valid_fire_ratings": ["60 min", "EI 60"]
      },
      "categories": {
        "Doors": {
          "required_fields": ["FireRating", "Material"],
          "fire_rating_required": true,
          "allowed_levels": ["L01"],
          "valid_fire_ratings": ["60 min"]
        }
      }
    }

A category rule overrides the global lists when it provides them.
An empty (or absent) per-category list falls back to the global list.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class ConfigError(ValueError):
    """Raised when a rules configuration file is missing or malformed."""


@dataclass(frozen=True)
class CategoryRule:
    """Validation rules for a single BIM category."""

    required_fields: tuple[str, ...] = ()
    allowed_levels: tuple[str, ...] = ()
    valid_fire_ratings: tuple[str, ...] = ()
    fire_rating_required: bool = False


@dataclass(frozen=True)
class RulesConfig:
    """Complete set of validation rules."""

    required_fields: tuple[str, ...]
    categories: dict[str, CategoryRule] = field(default_factory=dict)
    global_allowed_levels: tuple[str, ...] = ()
    global_valid_fire_ratings: tuple[str, ...] = ()

    def get_category_rule(self, category: str | None) -> CategoryRule | None:
        """Return the rule for ``category`` (case-insensitive), if any."""
        if not category:
            return None
        for name, rule in self.categories.items():
            if name.casefold() == category.casefold():
                return rule
        return None

    def allowed_levels_for(self, category: str | None) -> tuple[str, ...]:
        """Effective allowed levels: category override, else global."""
        rule = self.get_category_rule(category)
        if rule is not None and rule.allowed_levels:
            return rule.allowed_levels
        return self.global_allowed_levels

    def valid_fire_ratings_for(self, category: str | None) -> tuple[str, ...]:
        """Effective valid fire ratings: category override, else global."""
        rule = self.get_category_rule(category)
        if rule is not None and rule.valid_fire_ratings:
            return rule.valid_fire_ratings
        return self.global_valid_fire_ratings

    def fire_rating_required_for(self, category: str | None) -> bool:
        """Whether a fire rating is mandatory for ``category``."""
        rule = self.get_category_rule(category)
        return bool(rule is not None and rule.fire_rating_required)

    def required_fields_for(self, category: str | None) -> tuple[str, ...]:
        """Global plus category-specific required fields, de-duplicated."""
        merged: list[str] = list(self.required_fields)
        rule = self.get_category_rule(category)
        if rule is not None:
            for name in rule.required_fields:
                if name not in merged:
                    merged.append(name)
        return tuple(merged)

    def known_fields(self) -> set[str]:
        """All fields named by this configuration (for extra-field checks)."""
        known = set(self.required_fields)
        for rule in self.categories.values():
            known.update(rule.required_fields)
        return known


def _string_tuple(value: Any, *, context: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ConfigError(f"{context} must be a list of strings")
    return tuple(value)


def _category_rule(value: Any, *, context: str) -> CategoryRule:
    if not isinstance(value, dict):
        raise ConfigError(f"{context} must be an object")
    fire_rating_required = value.get("fire_rating_required", False)
    if not isinstance(fire_rating_required, bool):
        raise ConfigError(f"{context}.fire_rating_required must be a boolean")
    return CategoryRule(
        required_fields=_string_tuple(
            value.get("required_fields"), context=f"{context}.required_fields"
        ),
        allowed_levels=_string_tuple(
            value.get("allowed_levels"), context=f"{context}.allowed_levels"
        ),
        valid_fire_ratings=_string_tuple(
            value.get("valid_fire_ratings"),
            context=f"{context}.valid_fire_ratings",
        ),
        fire_rating_required=fire_rating_required,
    )


def parse_config(data: Any) -> RulesConfig:
    """Build a :class:`RulesConfig` from decoded JSON data.

    Raises:
        ConfigError: If the structure or value types are invalid.
    """
    if not isinstance(data, dict):
        raise ConfigError("configuration root must be a JSON object")

    required_fields = _string_tuple(
        data.get("required_fields"), context="required_fields"
    )
    if not required_fields:
        raise ConfigError("configuration requires a non-empty 'required_fields' list")

    global_section = data.get("global", {})
    if not isinstance(global_section, dict):
        raise ConfigError("'global' must be an object")
    global_allowed_levels = _string_tuple(
        global_section.get("allowed_levels"), context="global.allowed_levels"
    )
    global_valid_fire_ratings = _string_tuple(
        global_section.get("valid_fire_ratings"),
        context="global.valid_fire_ratings",
    )

    categories_section = data.get("categories", {})
    if not isinstance(categories_section, dict):
        raise ConfigError("'categories' must be an object")
    categories = {
        name: _category_rule(rule, context=f"categories.{name}")
        for name, rule in categories_section.items()
    }
    logger.debug("Parsed configuration: %d categories", len(categories))
    return RulesConfig(
        required_fields=required_fields,
        categories=categories,
        global_allowed_levels=global_allowed_levels,
        global_valid_fire_ratings=global_valid_fire_ratings,
    )


def load_config(path: str | Path) -> RulesConfig:
    """Load a rules configuration from a JSON file.

    Raises:
        ConfigError: If the file is missing, unreadable or malformed.
    """
    path = Path(path)
    try:
        raw_text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError as exc:
        raise ConfigError(f"configuration file not found: {path}") from exc
    except OSError as exc:
        raise ConfigError(f"cannot read configuration file {path}: {exc}") from exc
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ConfigError(f"malformed JSON in configuration file {path}: {exc}") from exc
    return parse_config(data)


def default_config() -> RulesConfig:
    """Return the built-in rules used when no configuration is supplied."""
    return parse_config(
        {
            "required_fields": [
                "ElementID",
                "Category",
                "Family",
                "Type",
                "Level",
                "FireRating",
                "AssetID",
                "Material",
            ],
            "global": {
                "allowed_levels": ["Ground", "L01", "L02", "L03", "L04", "L05", "Roof"],
                "valid_fire_ratings": [
                    "30 min", "45 min", "60 min", "90 min", "120 min",
                    "1 hr", "2 hr", "EI 30", "EI 45", "EI 60", "EI 90",
                    "EI 120", "R 30", "R 45", "R 60", "R 90", "R 120", "NR",
                ],
            },
            "categories": {
                "Doors": {
                    "required_fields": ["FireRating", "Material"],
                    "fire_rating_required": True,
                },
                "Walls": {
                    "required_fields": ["FireRating", "Material"],
                    "fire_rating_required": True,
                },
                "Floors": {"required_fields": ["Material"]},
                "Columns": {"required_fields": ["Material"]},
                "Beams": {"required_fields": ["Material"]},
                "Windows": {"required_fields": ["Material"]},
                "Plumbing Fixtures": {"required_fields": ["Material"]},
                "Electrical Fixtures": {"required_fields": ["Material"]},
            },
        }
    )
