"""Category-specific validation rules loaded from a JSON file.

Validation rules are deliberately externalised so projects can change
acceptable levels, fire ratings, required fields, and allowed
materials without changing code.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .models import REQUIRED_FIELDS


class ConfigError(Exception):
    """Raised when a rules configuration file is missing or invalid."""


@dataclass(frozen=True)
class CategoryRules:
    """Rules that override or extend the global rules for one category."""

    required_fields: tuple[str, ...] = ()
    optional_fields: tuple[str, ...] = ()
    valid_levels: tuple[str, ...] | None = None
    valid_fire_ratings: tuple[str, ...] | None = None
    fire_rating_required: bool | None = None
    allowed_materials: tuple[str, ...] | None = None


@dataclass(frozen=True)
class RuleConfig:
    """Global rules plus per-category overrides."""

    version: str = "1.0"
    required_fields: tuple[str, ...] = REQUIRED_FIELDS
    optional_fields: tuple[str, ...] = ("Description", "Manufacturer")
    valid_levels: tuple[str, ...] = ("L0", "L1", "L2", "L3", "L4", "Roof", "Basement")
    valid_fire_ratings: tuple[str, ...] = (
        "30 min",
        "60 min",
        "90 min",
        "120 min",
        "180 min",
        "240 min",
        "Non-combustible",
        "N/A",
    )
    categories: dict[str, CategoryRules] = field(default_factory=dict)

    def get_category_rules(self, category: str | None) -> CategoryRules | None:
        """Return rules for ``category`` (case-insensitive), or ``None``."""
        if not category:
            return None
        for name, rules in self.categories.items():
            if name.lower() == category.strip().lower():
                return rules
        return None

    def effective_required_fields(self, category: str | None) -> tuple[str, ...]:
        """Global required fields plus category additions, de-duplicated."""
        fields: list[str] = list(self.required_fields)
        rules = self.get_category_rules(category)
        if rules is not None:
            for extra in rules.required_fields:
                if extra not in fields:
                    fields.append(extra)
            if rules.fire_rating_required is False and "FireRating" in fields:
                fields.remove("FireRating")
        return tuple(fields)

    def effective_optional_fields(self, category: str | None) -> tuple[str, ...]:
        rules = self.get_category_rules(category)
        if rules is None:
            return tuple(self.optional_fields)
        merged: list[str] = list(self.optional_fields)
        for extra in rules.optional_fields:
            if extra not in merged:
                merged.append(extra)
        return tuple(merged)

    def effective_valid_levels(self, category: str | None) -> tuple[str, ...]:
        rules = self.get_category_rules(category)
        if rules is not None and rules.valid_levels is not None:
            return rules.valid_levels
        return self.valid_levels

    def effective_valid_fire_ratings(self, category: str | None) -> tuple[str, ...]:
        rules = self.get_category_rules(category)
        if rules is not None and rules.valid_fire_ratings is not None:
            return rules.valid_fire_ratings
        return self.valid_fire_ratings


def default_config() -> RuleConfig:
    """Return built-in rules equivalent to ``config/rules.json``.

    Used when the CLI is invoked without ``--config`` so the tool is
    runnable out of the box while remaining fully configurable.
    """
    return RuleConfig(
        categories={
            "Walls": CategoryRules(
                allowed_materials=("Concrete", "Brick", "Masonry", "Gypsum", "Steel"),
                valid_fire_ratings=(
                    "30 min",
                    "60 min",
                    "90 min",
                    "120 min",
                    "180 min",
                    "240 min",
                    "Non-combustible",
                ),
            ),
            "Doors": CategoryRules(
                required_fields=("Hardware",),
                allowed_materials=("Steel", "Wood", "Aluminium", "Aluminum", "Composite"),
                valid_fire_ratings=(
                    "30 min",
                    "60 min",
                    "90 min",
                    "120 min",
                    "Non-combustible",
                ),
            ),
            "Windows": CategoryRules(
                allowed_materials=("Glass", "Aluminium", "Aluminum", "uPVC"),
                valid_fire_ratings=("N/A", "30 min", "60 min"),
                fire_rating_required=False,
            ),
            "Floors": CategoryRules(
                allowed_materials=("Concrete", "Steel", "Timber", "Tile", "Stone"),
                valid_fire_ratings=(
                    "30 min",
                    "60 min",
                    "90 min",
                    "120 min",
                    "180 min",
                    "240 min",
                    "Non-combustible",
                ),
            ),
            "Ceilings": CategoryRules(
                allowed_materials=("Gypsum", "Mineral Fibre", "Metal"),
                valid_fire_ratings=("30 min", "60 min", "90 min", "N/A"),
                fire_rating_required=False,
            ),
            "Ducts": CategoryRules(
                required_fields=("DuctSize",),
                allowed_materials=("Steel", "Galvanised Steel", "Aluminium"),
                valid_fire_ratings=(
                    "30 min",
                    "60 min",
                    "90 min",
                    "120 min",
                    "N/A",
                ),
            ),
            "Pipes": CategoryRules(
                required_fields=("Diameter",),
                allowed_materials=("Steel", "PVC", "Copper", "PEX"),
                valid_fire_ratings=("N/A",),
                fire_rating_required=False,
            ),
            "Furniture": CategoryRules(
                allowed_materials=("Timber", "Steel", "Plastic", "Fabric"),
                valid_fire_ratings=("N/A",),
                fire_rating_required=False,
            ),
            "Electrical Fixtures": CategoryRules(
                allowed_materials=("Steel", "Plastic", "Glass"),
                valid_fire_ratings=("N/A",),
                fire_rating_required=False,
            ),
        }
    )


def _as_str_tuple(value: Any, context: str) -> tuple[str, ...]:
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise ConfigError(f"Config field '{context}' must be a list of strings.")
    return tuple(value)


def _parse_category_rules(name: str, raw: Any) -> CategoryRules:
    if not isinstance(raw, dict):
        raise ConfigError(f"Category '{name}' must be an object.")
    def _optional_tuple(key: str) -> tuple[str, ...] | None:
        if key not in raw or raw[key] is None:
            return None
        return _as_str_tuple(raw[key], f"categories.{name}.{key}")

    fire_required = raw.get("fire_rating_required")
    if fire_required is not None and not isinstance(fire_required, bool):
        raise ConfigError(
            f"categories.{name}.fire_rating_required must be a boolean."
        )
    return CategoryRules(
        required_fields=_as_str_tuple(raw.get("required_fields", []), f"categories.{name}.required_fields"),
        optional_fields=_as_str_tuple(raw.get("optional_fields", []), f"categories.{name}.optional_fields"),
        valid_levels=_optional_tuple("valid_levels"),
        valid_fire_ratings=_optional_tuple("valid_fire_ratings"),
        fire_rating_required=fire_required,
        allowed_materials=_optional_tuple("allowed_materials"),
    )


def load_config(path: str | Path) -> RuleConfig:
    """Load and validate a JSON rules file, raising ``ConfigError``."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise ConfigError(f"Config file not found: {path}") from exc
    except OSError as exc:
        raise ConfigError(f"Cannot read config file {path}: {exc}") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Invalid JSON in config file {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"Config file {path} must contain a JSON object.")

    categories_raw = data.get("categories", {})
    if not isinstance(categories_raw, dict):
        raise ConfigError("Config field 'categories' must be an object.")
    categories = {
        str(name): _parse_category_rules(str(name), raw)
        for name, raw in categories_raw.items()
    }
    version = data.get("version", "1.0")
    if not isinstance(version, str):
        raise ConfigError("Config field 'version' must be a string.")
    return RuleConfig(
        version=version,
        required_fields=_as_str_tuple(
            data.get("required_fields", list(REQUIRED_FIELDS)), "required_fields"
        ),
        optional_fields=_as_str_tuple(
            data.get("optional_fields", ["Description", "Manufacturer"]),
            "optional_fields",
        ),
        valid_levels=_as_str_tuple(
            data.get("valid_levels", ["L0", "L1", "L2", "L3", "L4", "Roof", "Basement"]),
            "valid_levels",
        ),
        valid_fire_ratings=_as_str_tuple(
            data.get(
                "valid_fire_ratings",
                [
                    "30 min",
                    "60 min",
                    "90 min",
                    "120 min",
                    "180 min",
                    "240 min",
                    "Non-combustible",
                    "N/A",
                ],
            ),
            "valid_fire_ratings",
        ),
        categories=categories,
    )
