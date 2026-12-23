"""External validation-rule configuration.

Rules live in a JSON file (see ``config/rules.json``) so project teams can
tune required fields, valid levels and fire ratings without code changes.
:func:`load_config` parses and validates that file; :func:`default_config`
returns an equivalent built-in configuration used when no file is given.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

from .errors import BIMConfigError, BIMInputError
from .models import REQUIRED_FIELDS

logger = logging.getLogger(__name__)

DEFAULT_LEVELS: tuple[str, ...] = ("Basement", "L0", "L1", "L2", "L3", "Roof")
DEFAULT_FIRE_RATINGS: tuple[str, ...] = (
    "None",
    "30 min",
    "60 min",
    "90 min",
    "120 min",
)
#: Material tokens treated as "no real material specified" (Info only).
DEFAULT_GENERIC_MATERIALS: tuple[str, ...] = ("Generic", "Unknown", "TBD", "N/A")


@dataclass(frozen=True)
class CategoryRule:
    """Category-specific validation rules.

    ``required_fields`` replaces the global required list for this
    category when non-empty.  ``valid_levels`` / ``valid_fire_ratings``
    replace the global lists when non-empty.  ``fire_rating_required``
    is informational (the requirement is normally expressed through
    ``required_fields``); validators use it to decide whether an invalid
    fire rating is Critical (fire-rated category) or a Warning.
    """

    name: str
    required_fields: tuple[str, ...] = ()
    valid_levels: tuple[str, ...] = ()
    valid_fire_ratings: tuple[str, ...] = ()
    fire_rating_required: bool = False


@dataclass(frozen=True)
class ValidationConfig:
    """Complete, validated set of validation rules."""

    required_parameters: tuple[str, ...] = REQUIRED_FIELDS
    valid_levels: tuple[str, ...] = DEFAULT_LEVELS
    valid_fire_ratings: tuple[str, ...] = DEFAULT_FIRE_RATINGS
    generic_materials: tuple[str, ...] = DEFAULT_GENERIC_MATERIALS
    category_rules: dict[str, CategoryRule] = field(default_factory=dict)


def default_config() -> ValidationConfig:
    """Return the built-in default configuration.

    Mirrors ``config/rules.json`` shipped with the project.
    """
    def _rule(name: str, fire: bool, ratings: tuple[str, ...]) -> CategoryRule:
        return CategoryRule(
            name=name,
            required_fields=REQUIRED_FIELDS,
            valid_levels=DEFAULT_LEVELS,
            valid_fire_ratings=ratings,
            fire_rating_required=fire,
        )

    return ValidationConfig(
        category_rules={
            "Walls": _rule("Walls", True, ("30 min", "60 min", "90 min", "120 min")),
            "Doors": _rule("Doors", True, ("30 min", "60 min", "90 min")),
            "Windows": _rule("Windows", False, ("None", "30 min", "60 min")),
            "Floors": _rule("Floors", False, DEFAULT_FIRE_RATINGS),
            "Columns": _rule("Columns", False, DEFAULT_FIRE_RATINGS),
            "Beams": _rule("Beams", False, DEFAULT_FIRE_RATINGS),
            "Ducts": _rule("Ducts", False, DEFAULT_FIRE_RATINGS),
            "Pipes": _rule("Pipes", False, DEFAULT_FIRE_RATINGS),
        }
    )


def _string_tuple(raw: object, key: str) -> tuple[str, ...]:
    """Validate that ``raw`` is a list of non-empty strings."""
    if not isinstance(raw, list) or not raw:
        raise BIMConfigError(f"Configuration key '{key}' must be a non-empty list.")
    values = []
    for item in raw:
        if not isinstance(item, str) or not item.strip():
            raise BIMConfigError(
                f"Configuration key '{key}' must contain only non-empty strings."
            )
        values.append(item.strip())
    return tuple(values)


def load_config(path: str | Path) -> ValidationConfig:
    """Load and validate a JSON rules file.

    Raises:
        BIMInputError: if the file cannot be read.
        BIMConfigError: if the file is not valid JSON or has an invalid
            structure.
    """
    file_path = Path(path)
    try:
        text = file_path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise BIMInputError(f"Cannot read configuration file: {file_path}") from exc
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise BIMConfigError(f"Configuration file is not valid JSON: {exc}") from exc
    if not isinstance(raw, dict):
        raise BIMConfigError("Configuration root must be a JSON object.")

    defaults = default_config()
    required = (
        _string_tuple(raw["required_parameters"], "required_parameters")
        if "required_parameters" in raw
        else defaults.required_parameters
    )
    levels = (
        _string_tuple(raw["valid_levels"], "valid_levels")
        if "valid_levels" in raw
        else defaults.valid_levels
    )
    fire_ratings = (
        _string_tuple(raw["valid_fire_ratings"], "valid_fire_ratings")
        if "valid_fire_ratings" in raw
        else defaults.valid_fire_ratings
    )
    generic = (
        _string_tuple(raw["generic_materials"], "generic_materials")
        if "generic_materials" in raw
        else defaults.generic_materials
    )

    category_rules: dict[str, CategoryRule] = {}
    raw_rules = raw.get("category_rules", {})
    if not isinstance(raw_rules, dict):
        raise BIMConfigError("Configuration key 'category_rules' must be an object.")
    for name, rule_raw in raw_rules.items():
        if not isinstance(name, str) or not name.strip():
            raise BIMConfigError("Category rule names must be non-empty strings.")
        if not isinstance(rule_raw, dict):
            raise BIMConfigError(f"Category rule '{name}' must be an object.")
        fire_required = rule_raw.get("fire_rating_required", False)
        if not isinstance(fire_required, bool):
            raise BIMConfigError(
                f"Category rule '{name}': 'fire_rating_required' must be a boolean."
            )
        category_rules[name.strip()] = CategoryRule(
            name=name.strip(),
            required_fields=_string_tuple(rule_raw["required_fields"], f"{name}.required_fields")
            if "required_fields" in rule_raw
            else (),
            valid_levels=_string_tuple(rule_raw["valid_levels"], f"{name}.valid_levels")
            if "valid_levels" in rule_raw
            else (),
            valid_fire_ratings=_string_tuple(
                rule_raw["valid_fire_ratings"], f"{name}.valid_fire_ratings"
            )
            if "valid_fire_ratings" in rule_raw
            else (),
            fire_rating_required=fire_required,
        )

    logger.debug("Loaded validation config from %s (%d categories)", file_path, len(category_rules))
    return ValidationConfig(
        required_parameters=required,
        valid_levels=levels,
        valid_fire_ratings=fire_ratings,
        generic_materials=generic,
        category_rules=category_rules,
    )
