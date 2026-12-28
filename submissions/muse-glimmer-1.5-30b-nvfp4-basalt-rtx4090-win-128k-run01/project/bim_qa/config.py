"""Loading and validation of the external JSON rule configuration.

Keeping rules in JSON (rather than hard-coded) lets BIM teams tune
category-specific fire-rating / level sets without touching code.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from .models import REQUIRED_FIELDS, CategoryRule, ValidationConfig

logger = logging.getLogger(__name__)


class ConfigError(ValueError):
    """Raised when a configuration file is missing, malformed, or invalid."""


def _string_tuple(value: Any, *, context: str) -> tuple[str, ...]:
    """Coerce a JSON array of scalars to a tuple of stripped strings."""
    if not isinstance(value, list):
        raise ConfigError(f"{context}: expected a JSON array")
    result: list[str] = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, (str, int, float)):
            raise ConfigError(f"{context}: unsupported value {item!r}")
        text = str(int(item)) if isinstance(item, float) and item.is_integer() else str(item).strip()
        if text:
            result.append(text)
    return tuple(result)


def _parse_category_rule(name: str, raw: Any) -> CategoryRule:
    if not isinstance(raw, dict):
        raise ConfigError(f"categories.{name}: expected a JSON object")
    fire = raw.get("allowed_fire_ratings")
    levels = raw.get("allowed_levels")
    required = raw.get("required_fields", ())
    return CategoryRule(
        required_fields=_string_tuple(required, context=f"categories.{name}.required_fields")
        if isinstance(required, list)
        else (),
        allowed_fire_ratings=(
            _string_tuple(fire, context=f"categories.{name}.allowed_fire_ratings")
            if fire is not None
            else None
        ),
        allowed_levels=(
            _string_tuple(levels, context=f"categories.{name}.allowed_levels")
            if levels is not None
            else None
        ),
    )


def load_config(path: str | Path) -> ValidationConfig:
    """Load a :class:`ValidationConfig` from *path*.

    Raises:
        ConfigError: file missing, JSON malformed, or structure invalid.
    """
    config_path = Path(path)
    if not config_path.is_file():
        raise ConfigError(f"Configuration file not found: {config_path}")
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ConfigError(f"Malformed JSON in configuration file {config_path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError("Configuration file must contain a JSON object at the top level")

    required_raw = raw.get("required_fields", list(REQUIRED_FIELDS))
    required_fields = _string_tuple(required_raw, context="required_fields")
    if not required_fields:
        raise ConfigError("required_fields must not be empty")

    valid_fire = _string_tuple(raw.get("valid_fire_ratings", []), context="valid_fire_ratings")
    valid_levels = _string_tuple(raw.get("valid_levels", []), context="valid_levels")

    categories_raw = raw.get("categories", {})
    if not isinstance(categories_raw, dict):
        raise ConfigError("categories: expected a JSON object")
    categories = {
        str(name).strip(): _parse_category_rule(str(name), rule)
        for name, rule in categories_raw.items()
        if str(name).strip()
    }

    generic_materials = (
        _string_tuple(raw["generic_material_values"], context="generic_material_values")
        if "generic_material_values" in raw
        else ("Generic", "Unknown", "TBD", "N/A")
    )
    generic_families = (
        _string_tuple(raw["generic_family_values"], context="generic_family_values")
        if "generic_family_values" in raw
        else ("Generic", "Unknown", "TBD")
    )

    logger.info("Loaded validation config %s (%d categories)", config_path, len(categories))
    return ValidationConfig(
        required_fields=required_fields,
        valid_fire_ratings=valid_fire,
        valid_levels=valid_levels,
        categories=categories,
        generic_material_values=generic_materials,
        generic_family_values=generic_families,
    )
