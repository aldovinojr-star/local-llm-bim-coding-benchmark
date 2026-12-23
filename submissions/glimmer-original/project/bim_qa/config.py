"""External JSON configuration for category-specific validation rules.

The configuration file keeps business rules out of code: valid levels,
fire ratings, per-category requirements and severity mappings can be tuned
per project without touching the validator.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from .models import ConfigError, REQUIRED_FIELDS, Severity

logger = logging.getLogger(__name__)

#: Sensible fallbacks used when a key is absent from the config file.
DEFAULT_VALID_LEVELS: tuple[str, ...] = (
    "Ground", "L0", "L1", "L2", "L3", "L4", "L5", "Roof", "Basement", "Mezzanine",
)
DEFAULT_FIRE_RATINGS: tuple[str, ...] = (
    "None", "30 min", "60 min", "90 min", "120 min", "180 min", "240 min",
)

_DEFAULT_MISSING_SEVERITY: dict[str, str] = {
    "ElementID": "Critical",
    "Category": "Critical",
    "AssetID": "Critical",
    "Family": "Warning",
    "Type": "Warning",
    "Level": "Warning",
    "FireRating": "Warning",
    "Material": "Warning",
}


@dataclass(frozen=True)
class CategoryRule:
    """Validation rules for one BIM category."""

    name: str
    required_fields: tuple[str, ...] = ()
    valid_materials: tuple[str, ...] = ()
    allowed_fire_ratings: tuple[str, ...] = ()
    fire_rating_required: bool = False

    def is_material_allowed(self, material: str) -> bool:
        """Case-insensitive membership check; empty list means unrestricted."""
        if not self.valid_materials:
            return True
        needle = material.strip().lower()
        return any(allowed.strip().lower() == needle for allowed in self.valid_materials)


@dataclass(frozen=True)
class ValidationConfig:
    """Fully-resolved validation configuration."""

    required_fields: tuple[str, ...] = REQUIRED_FIELDS
    valid_levels: tuple[str, ...] = DEFAULT_VALID_LEVELS
    valid_fire_ratings: tuple[str, ...] = DEFAULT_FIRE_RATINGS
    missing_severity_by_field: Mapping[str, Severity] = field(
        default_factory=lambda: {k: Severity(v) for k, v in _DEFAULT_MISSING_SEVERITY.items()}
    )
    duplicate_element_id_severity: Severity = Severity.CRITICAL
    duplicate_asset_id_severity: Severity = Severity.WARNING
    invalid_fire_rating_severity: Severity = Severity.CRITICAL
    invalid_level_severity: Severity = Severity.WARNING
    unknown_category_severity: Severity = Severity.WARNING
    invalid_type_severity: Severity = Severity.WARNING
    material_not_allowed_severity: Severity = Severity.WARNING
    category_rules: Mapping[str, CategoryRule] = field(default_factory=dict)

    def level_lookup(self) -> dict[str, str]:
        """Map lower-cased level -> canonical level as written in config."""
        return {level.strip().lower(): level.strip() for level in self.valid_levels}

    def severity_for_missing(self, field_name: str) -> Severity:
        """Severity for a missing required field, defaulting to Warning."""
        return self.missing_severity_by_field.get(field_name, Severity.WARNING)

    def rule_for(self, category: str | None) -> CategoryRule | None:
        """Case-insensitive lookup of a category rule (``None`` if absent)."""
        if not category:
            return None
        for rule in self.category_rules.values():
            if rule.name.lower() == category.strip().lower():
                return rule
        return None

    def allowed_fire_ratings_for(self, category: str | None) -> tuple[str, ...]:
        """Category-specific allowed fire ratings, else the global list."""
        rule = self.rule_for(category)
        if rule is not None and rule.allowed_fire_ratings:
            return rule.allowed_fire_ratings
        return self.valid_fire_ratings


def _severity(raw: Any, context: str) -> Severity:
    try:
        return Severity.from_string(str(raw))
    except ValueError as exc:
        raise ConfigError(f"Invalid severity for {context}: {raw!r}") from exc


def _string_tuple(raw: Any, context: str) -> tuple[str, ...]:
    if raw is None:
        return ()
    if not isinstance(raw, list) or not all(isinstance(item, str) for item in raw):
        raise ConfigError(f"{context} must be a list of strings, got: {raw!r}")
    return tuple(raw)


def _parse_category_rule(name: str, raw: Mapping[str, Any]) -> CategoryRule:
    if not isinstance(raw, Mapping):
        raise ConfigError(f"Category rule for {name!r} must be an object, got: {raw!r}")
    return CategoryRule(
        name=name,
        required_fields=_string_tuple(raw.get("required_fields"), f"{name}.required_fields"),
        valid_materials=_string_tuple(raw.get("valid_materials"), f"{name}.valid_materials"),
        allowed_fire_ratings=_string_tuple(
            raw.get("allowed_fire_ratings"), f"{name}.allowed_fire_ratings"
        ),
        fire_rating_required=bool(raw.get("fire_rating_required", False)),
    )


def config_from_dict(data: Mapping[str, Any]) -> ValidationConfig:
    """Build a :class:`ValidationConfig` from an already-decoded JSON object.

    Absent keys fall back to defaults, so a minimal ``{"valid_levels": [...]}``
    file is valid.  Malformed values raise :class:`ConfigError`.

    Args:
        data: Decoded JSON object.

    Returns:
        The resolved configuration.

    Raises:
        ConfigError: If ``data`` is not an object or holds invalid values.
    """
    if not isinstance(data, Mapping):
        raise ConfigError(f"Configuration root must be a JSON object, got: {type(data).__name__}")

    missing_severity: dict[str, Severity] = {
        k: Severity(v) for k, v in _DEFAULT_MISSING_SEVERITY.items()
    }
    raw_missing = data.get("missing_severity_by_field", {})
    if not isinstance(raw_missing, Mapping):
        raise ConfigError("missing_severity_by_field must be an object")
    for field_name, sev in raw_missing.items():
        missing_severity[str(field_name)] = _severity(sev, f"missing_severity_by_field.{field_name}")

    severities = data.get("severities", {})
    if not isinstance(severities, Mapping):
        raise ConfigError("severities must be an object")
    severity_overrides = {str(k): _severity(v, f"severities.{k}") for k, v in severities.items()}

    raw_rules = data.get("category_rules", {})
    if not isinstance(raw_rules, Mapping):
        raise ConfigError("category_rules must be an object")
    category_rules = {
        str(name): _parse_category_rule(str(name), raw)
        for name, raw in raw_rules.items()
    }

    required = _string_tuple(data.get("required_fields"), "required_fields") or REQUIRED_FIELDS
    valid_levels = _string_tuple(data.get("valid_levels"), "valid_levels") or DEFAULT_VALID_LEVELS
    valid_fire = (
        _string_tuple(data.get("valid_fire_ratings"), "valid_fire_ratings")
        or DEFAULT_FIRE_RATINGS
    )

    def pick(key: str, default: Severity) -> Severity:
        return severity_overrides.get(key, default)

    return ValidationConfig(
        required_fields=required,
        valid_levels=valid_levels,
        valid_fire_ratings=valid_fire,
        missing_severity_by_field=missing_severity,
        duplicate_element_id_severity=pick("duplicate_element_id", Severity.CRITICAL),
        duplicate_asset_id_severity=pick("duplicate_asset_id", Severity.WARNING),
        invalid_fire_rating_severity=pick("invalid_fire_rating", Severity.CRITICAL),
        invalid_level_severity=pick("invalid_level", Severity.WARNING),
        unknown_category_severity=pick("unknown_category", Severity.WARNING),
        invalid_type_severity=pick("invalid_type", Severity.WARNING),
        material_not_allowed_severity=pick("material_not_allowed", Severity.WARNING),
        category_rules=category_rules,
    )


def load_config(path: str | Path) -> ValidationConfig:
    """Load a validation configuration from a JSON file.

    Args:
        path: Path to the JSON configuration file.

    Returns:
        The resolved :class:`ValidationConfig`.

    Raises:
        ConfigError: If the file is missing, unreadable or malformed.
    """
    config_path = Path(path)
    if not config_path.is_file():
        raise ConfigError(f"Configuration file not found: {config_path}")
    try:
        data = json.loads(config_path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Configuration file {config_path} is not valid JSON: {exc}") from exc
    except OSError as exc:
        raise ConfigError(f"Could not read configuration file {config_path}: {exc}") from exc
    logger.info("Loaded validation configuration from %s", config_path)
    return config_from_dict(data)
