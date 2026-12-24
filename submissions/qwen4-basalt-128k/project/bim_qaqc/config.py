"""Loading and validation of the external rule configuration (JSON).

The configuration drives category-specific validation rules.  Loading is
strict: any structural problem raises :class:`ConfigError` with an actionable
message instead of failing later during validation.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .models import Severity

logger = logging.getLogger(__name__)

#: Fallback severities applied when the configuration does not override them.
DEFAULT_SEVERITIES: dict[str, Severity] = {
    "required_field_missing": Severity.CRITICAL,
    "category_field_missing": Severity.CRITICAL,
    "duplicate_element_id": Severity.CRITICAL,
    "duplicate_asset_id": Severity.WARNING,
    "invalid_fire_rating": Severity.CRITICAL,
    "invalid_level": Severity.WARNING,
    "unknown_category": Severity.INFO,
    "element_id_pattern": Severity.WARNING,
    "asset_id_pattern": Severity.INFO,
}

_KNOWN_CATEGORY_KEYS = frozenset(
    {"required_fields", "valid_fire_ratings", "valid_levels"}
)


class ConfigError(Exception):
    """Raised when the rule configuration file is missing or invalid."""


@dataclass(frozen=True)
class CategoryRules:
    """Category-specific rule overrides.

    Attributes:
        name: Category name (e.g. ``"Door"``).
        required_fields: Extra fields mandatory for this category, on top of
            the global ``required_fields``.
        valid_fire_ratings: Allowed fire ratings for this category.  When set
            it *replaces* the global list for elements of this category.
        valid_levels: Allowed levels for this category; replaces the global
            list when set.
    """

    name: str
    required_fields: tuple[str, ...] = ()
    valid_fire_ratings: tuple[str, ...] | None = None
    valid_levels: tuple[str, ...] | None = None


@dataclass(frozen=True)
class RuleConfig:
    """Fully parsed and validated rule configuration.

    Attributes:
        version: Configuration version string.
        required_fields: Globally required element fields.
        valid_fire_ratings: Globally allowed fire ratings.
        valid_levels: Globally allowed levels.
        categories: Category-specific rules keyed by category name.
        id_patterns: Compiled regex patterns keyed by field name.
        severities: Effective severity per rule id (defaults merged with
            configuration overrides).
        source_path: Origin of the configuration, for logging/diagnostics.
    """

    version: str
    required_fields: tuple[str, ...]
    valid_fire_ratings: tuple[str, ...]
    valid_levels: tuple[str, ...]
    categories: dict[str, CategoryRules]
    id_patterns: dict[str, re.Pattern[str]]
    severities: dict[str, Severity]
    source_path: Path | None = None

    def severity_for(self, rule_id: str) -> Severity:
        """Return the effective severity for *rule_id*."""
        return self.severities.get(
            rule_id, DEFAULT_SEVERITIES.get(rule_id, Severity.WARNING)
        )


def load_rule_config(path: str | Path) -> RuleConfig:
    """Load and validate a JSON rule configuration from *path*.

    Args:
        path: Filesystem path to the configuration file.

    Returns:
        The parsed :class:`RuleConfig`.

    Raises:
        ConfigError: If the file is missing, not valid JSON, or violates the
            configuration schema.
    """
    file_path = Path(path)
    try:
        raw = file_path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise ConfigError(f"Rule configuration file not found: {file_path}")
    except OSError as exc:
        raise ConfigError(f"Could not read rule configuration '{file_path}': {exc}")

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ConfigError(
            f"Invalid JSON in rule configuration '{file_path}': {exc}"
        ) from exc

    if not isinstance(payload, dict):
        raise ConfigError(
            f"Rule configuration root must be a JSON object, got "
            f"{type(payload).__name__} in '{file_path}'."
        )

    version = str(payload.get("version", "1.0"))
    required_fields = _require_str_list(payload, "required_fields", file_path)
    valid_fire_ratings = _require_str_list(
        payload, "valid_fire_ratings", file_path
    )
    valid_levels = _require_str_list(payload, "valid_levels", file_path)

    categories = _parse_categories(payload.get("categories", {}), file_path)
    id_patterns = _parse_id_patterns(payload.get("id_patterns", {}), file_path)
    severities = _parse_severities(payload.get("severities", {}), file_path)

    config = RuleConfig(
        version=version,
        required_fields=tuple(required_fields),
        valid_fire_ratings=tuple(valid_fire_ratings),
        valid_levels=tuple(valid_levels),
        categories=categories,
        id_patterns=id_patterns,
        severities=severities,
        source_path=file_path,
    )
    logger.debug(
        "Loaded rule configuration '%s' (version %s, %d categories).",
        file_path,
        version,
        len(categories),
    )
    return config


def _require_str_list(payload: dict[str, Any], key: str, source: Path) -> list[str]:
    """Return a required non-empty list of strings from *payload*."""
    if key not in payload:
        raise ConfigError(f"Rule configuration '{source}' is missing key '{key}'.")
    value = payload[key]
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ConfigError(
            f"Key '{key}' in '{source}' must be a list of strings."
        )
    if not value:
        raise ConfigError(f"Key '{key}' in '{source}' must not be empty.")
    return value


def _optional_str_list(
    holder: dict[str, Any], key: str, source: Path, context: str
) -> list[str] | None:
    """Return an optional list of strings, validating its shape."""
    if key not in holder:
        return None
    value = holder[key]
    if value is None:
        return None
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ConfigError(
            f"'{key}' in {context} of '{source}' must be a list of strings."
        )
    return value


def _parse_categories(
    raw: Any, source: Path
) -> dict[str, CategoryRules]:
    """Parse and validate the ``categories`` section."""
    if not isinstance(raw, dict):
        raise ConfigError(
            f"'categories' in '{source}' must be a JSON object keyed by "
            f"category name."
        )
    categories: dict[str, CategoryRules] = {}
    for name, body in raw.items():
        context = f"categories['{name}']"
        if not isinstance(name, str) or not name.strip():
            raise ConfigError(f"Category name must be a non-empty string in '{source}'.")
        if not isinstance(body, dict):
            raise ConfigError(f"{context} in '{source}' must be a JSON object.")
        unknown = set(body) - _KNOWN_CATEGORY_KEYS
        if unknown:
            raise ConfigError(
                f"{context} in '{source}' contains unknown key(s): "
                f"{', '.join(sorted(unknown))}. Allowed keys: "
                f"{', '.join(sorted(_KNOWN_CATEGORY_KEYS))}."
            )
        extra_required = _optional_str_list(body, "required_fields", source, context)
        fire = _optional_str_list(body, "valid_fire_ratings", source, context)
        levels = _optional_str_list(body, "valid_levels", source, context)
        categories[name.strip()] = CategoryRules(
            name=name.strip(),
            required_fields=tuple(extra_required or ()),
            valid_fire_ratings=tuple(fire) if fire is not None else None,
            valid_levels=tuple(levels) if levels is not None else None,
        )
    return categories


def _parse_id_patterns(raw: Any, source: Path) -> dict[str, re.Pattern[str]]:
    """Compile and validate the ``id_patterns`` section."""
    if not isinstance(raw, dict):
        raise ConfigError(f"'id_patterns' in '{source}' must be a JSON object.")
    patterns: dict[str, re.Pattern[str]] = {}
    for field_name, pattern in raw.items():
        if not isinstance(pattern, str):
            raise ConfigError(
                f"id_patterns['{field_name}'] in '{source}' must be a string."
            )
        try:
            patterns[field_name] = re.compile(pattern)
        except re.error as exc:
            raise ConfigError(
                f"id_patterns['{field_name}'] in '{source}' is not a valid "
                f"regular expression: {exc}"
            ) from exc
    return patterns


def _parse_severities(raw: Any, source: Path) -> dict[str, Severity]:
    """Merge configured severity overrides over the built-in defaults."""
    severities = dict(DEFAULT_SEVERITIES)
    if not isinstance(raw, dict):
        raise ConfigError(f"'severities' in '{source}' must be a JSON object.")
    valid_values = {s.value: s for s in Severity}
    for rule_id, value in raw.items():
        if rule_id not in DEFAULT_SEVERITIES:
            raise ConfigError(
                f"severities['{rule_id}'] in '{source}' is not a known rule "
                f"id. Known rules: {', '.join(sorted(DEFAULT_SEVERITIES))}."
            )
        if value not in valid_values:
            raise ConfigError(
                f"severities['{rule_id}'] in '{source}' must be one of "
                f"{sorted(valid_values)}, got {value!r}."
            )
        severities[rule_id] = valid_values[value]
    return severities
