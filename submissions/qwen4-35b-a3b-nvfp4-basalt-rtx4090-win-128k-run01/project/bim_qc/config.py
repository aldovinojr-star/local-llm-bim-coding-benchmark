"""Loading and validation of the external rule configuration.

The configuration is a JSON file describing:

- globally required fields,
- duplicate-detection severities,
- allowed fire ratings and levels,
- category-specific rules (extra required fields, allowed materials, ...),
- informational (Info) rule triggers.

:class:`RuleConfig` is validated eagerly so misconfiguration fails fast at
startup with a clear error rather than surfacing as silent bad behaviour.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from bim_qc.models import Severity

logger = logging.getLogger(__name__)

VALID_SEVERITIES = {s.value for s in Severity}
DEFAULT_REQUIRED_FIELDS: tuple[str, ...] = (
    "ElementID",
    "Category",
    "Family",
    "Type",
    "Level",
    "FireRating",
    "AssetID",
    "Material",
)


class ConfigError(Exception):
    """Raised when the rule configuration file is missing or invalid."""


@dataclass(frozen=True)
class CategoryRule:
    """Category-specific validation rules.

    Attributes:
        name:            BIM category name (e.g. ``"Wall"``).
        required_fields: Extra fields mandatory for this category, on top of
                         the global required fields.
        allowed_materials: Optional allow-list of material values; when set,
                           any other material triggers a Warning.
        fire_rating_required: Whether a fire rating value is mandatory.
    """

    name: str
    required_fields: tuple[str, ...] = ()
    allowed_materials: Optional[frozenset[str]] = None
    fire_rating_required: bool = False


@dataclass(frozen=True)
class InfoRule:
    """An informational (Info-severity) check driven by configuration.

    Attributes:
        name:    Rule identifier (e.g. ``"placeholder_asset"``).
        field:   Element field to inspect.
        values:  Normalized (upper-case) values that trigger the rule.
        message: Human-readable finding message.
    """

    name: str
    field: str
    values: frozenset[str]
    message: str


@dataclass(frozen=True)
class RuleConfig:
    """Validated rule configuration used by the validation engine."""

    required_fields: tuple[str, ...] = DEFAULT_REQUIRED_FIELDS
    duplicate_severities: dict[str, Severity] = field(default_factory=dict)
    allowed_fire_ratings: frozenset[str] = frozenset()
    fire_rating_severity: Severity = Severity.CRITICAL
    fire_rating_required_categories: frozenset[str] = frozenset()
    allowed_levels: frozenset[str] = frozenset()
    level_severity: Severity = Severity.CRITICAL
    category_rules: dict[str, CategoryRule] = field(default_factory=dict)
    info_rules: dict[str, InfoRule] = field(default_factory=dict)


def _parse_severity(raw: Any, context: str) -> Severity:
    """Coerce a raw severity string into a :class:`Severity`, or raise."""
    if not isinstance(raw, str) or raw not in VALID_SEVERITIES:
        raise ConfigError(
            f"Invalid severity {raw!r} in {context}; "
            f"expected one of {sorted(VALID_SEVERITIES)}"
        )
    return Severity(raw)


def _parse_string_list(raw: Any, context: str) -> list[str]:
    """Validate that ``raw`` is a non-empty-ish list of strings."""
    if not isinstance(raw, list) or not all(isinstance(x, str) for x in raw):
        raise ConfigError(f"{context} must be a list of strings, got {raw!r}")
    return raw


def load_config(path: str | Path) -> RuleConfig:
    """Load and validate the rule configuration from ``path``.

    Args:
        path: Filesystem path to the JSON configuration file.

    Returns:
        A validated :class:`RuleConfig` instance.

    Raises:
        ConfigError: If the file does not exist, is not valid JSON, or
                     fails structural validation.
    """
    return parse_config_dict(_read_config_file(Path(path)))


def _read_config_file(path: Path) -> dict[str, Any]:
    """Read the configuration file and return its parsed JSON object."""
    if not path.is_file():
        raise ConfigError(f"Configuration file not found: {path}")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Configuration file is not valid JSON: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError("Configuration root must be a JSON object")
    return raw


def parse_config_dict(raw: dict[str, Any]) -> RuleConfig:
    """Build a :class:`RuleConfig` from an already-parsed dict (internal)."""
    required = _parse_string_list(
        raw.get("required_fields", list(DEFAULT_REQUIRED_FIELDS)), "required_fields"
    )
    if not required:
        raise ConfigError("required_fields must not be empty")

    dup_raw = raw.get("duplicate_severities", {})
    if not isinstance(dup_raw, dict):
        raise ConfigError("duplicate_severities must be a JSON object")
    duplicate_severities: dict[str, Severity] = {}
    for field_name, sev in dup_raw.items():
        if not isinstance(field_name, str):
            raise ConfigError("duplicate_severities keys must be strings")
        duplicate_severities[field_name] = _parse_severity(
            sev, f"duplicate_severities.{field_name}"
        )

    fire_raw = raw.get("fire_rating", {})
    if not isinstance(fire_raw, dict):
        raise ConfigError("fire_rating must be a JSON object")
    allowed_fire = frozenset(
        _parse_string_list(fire_raw.get("allowed_values", []), "fire_rating.allowed_values")
    )
    fire_sev = _parse_severity(
        fire_raw.get("severity", Severity.CRITICAL.value), "fire_rating.severity"
    )
    fire_required_cats = frozenset(
        _parse_string_list(
            fire_raw.get("required_categories", []), "fire_rating.required_categories"
        )
    )

    level_raw = raw.get("levels", {})
    if not isinstance(level_raw, dict):
        raise ConfigError("levels must be a JSON object")
    allowed_levels = frozenset(
        _parse_string_list(level_raw.get("allowed_values", []), "levels.allowed_values")
    )
    level_sev = _parse_severity(level_raw.get("severity", Severity.CRITICAL.value), "levels.severity")

    cat_raw = raw.get("category_rules", {})
    if not isinstance(cat_raw, dict):
        raise ConfigError("category_rules must be a JSON object")
    category_rules: dict[str, CategoryRule] = {}
    for cat_name, cat_def in cat_raw.items():
        if not isinstance(cat_name, str) or not isinstance(cat_def, dict):
            raise ConfigError(
                f"category_rules entries must map category names to objects (got {cat_name!r})"
            )
        extra_fields = tuple(
            _parse_string_list(
                cat_def.get("required_fields", []),
                f"category_rules.{cat_name}.required_fields",
            )
        )
        allowed_materials_raw = cat_def.get("allowed_materials")
        allowed_materials: Optional[frozenset[str]] = None
        if allowed_materials_raw is not None:
            allowed_materials = frozenset(
                _parse_string_list(
                    allowed_materials_raw,
                    f"category_rules.{cat_name}.allowed_materials",
                )
            )
        category_rules[cat_name] = CategoryRule(
            name=cat_name,
            required_fields=extra_fields,
            allowed_materials=allowed_materials,
            fire_rating_required=bool(cat_def.get("fire_rating_required", False)),
        )

    info_raw = raw.get("info_rules", {})
    if not isinstance(info_raw, dict):
        raise ConfigError("info_rules must be a JSON object")
    info_rules: dict[str, InfoRule] = {}
    for rule_name, rule_def in info_raw.items():
        if not isinstance(rule_name, str) or not isinstance(rule_def, dict):
            raise ConfigError(
                f"info_rules entries must map rule names to objects (got {rule_name!r})"
            )
        field_name = rule_def.get("field")
        message = rule_def.get("message")
        values_raw = rule_def.get("values")
        if not isinstance(field_name, str) or not field_name:
            raise ConfigError(f"info_rules.{rule_name}.field must be a non-empty string")
        if not isinstance(message, str) or not message:
            raise ConfigError(f"info_rules.{rule_name}.message must be a non-empty string")
        info_rules[rule_name] = InfoRule(
            name=rule_name,
            field=field_name,
            values=frozenset(
                v.upper()
                for v in _parse_string_list(
                    values_raw if values_raw is not None else [],
                    f"info_rules.{rule_name}.values",
                )
            ),
            message=message,
        )

    return RuleConfig(
        required_fields=tuple(required),
        duplicate_severities=duplicate_severities,
        allowed_fire_ratings=allowed_fire,
        fire_rating_severity=fire_sev,
        fire_rating_required_categories=fire_required_cats,
        allowed_levels=allowed_levels,
        level_severity=level_sev,
        category_rules=category_rules,
        info_rules=info_rules,
    )


# Backwards-compatible aliases kept minimal and explicit.
config_from_dict = parse_config_dict

