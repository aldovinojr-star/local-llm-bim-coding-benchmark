"""Configuration loader for validation rules.

Loads category-specific validation rules from external JSON configuration files.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class ValidationRule:
    """Definition of a single validation rule.

    Attributes:
        rule_id: Unique identifier for the rule.
        field_name: Name of the field to validate.
        rule_type: Type of validation (required, unique, valid_values, regex).
        severity: Severity level when rule is violated.
        parameters: Additional parameters for the rule.
    """

    rule_id: str
    field_name: str
    rule_type: str
    severity: str
    parameters: dict[str, Any] = field(default_factory=dict)


@dataclass
class CategoryRules:
    """Validation rules for a specific category.

    Attributes:
        category: Name of the category.
        rules: List of validation rules for this category.
    """

    category: str
    rules: list[ValidationRule] = field(default_factory=list)


@dataclass
class ValidationConfig:
    """Complete validation configuration.

    Attributes:
        global_rules: Rules that apply to all categories.
        categories: Category-specific rules.
    """

    global_rules: list[ValidationRule] = field(default_factory=list)
    categories: dict[str, CategoryRules] = field(default_factory=dict)


def load_config(config_path: str | Path) -> ValidationConfig:
    """Load validation configuration from JSON file.

    Args:
        config_path: Path to the configuration file.

    Returns:
        Parsed validation configuration.

    Raises:
        ConfigurationError: If config file is invalid or missing.
    """
    path = Path(config_path)
    if not path.exists():
        raise ConfigurationError(f"Configuration file not found: {config_path}")

    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        raise ConfigurationError(f"Invalid JSON in configuration file: {e}")
    except IOError as e:
        raise ConfigurationError(f"Cannot read configuration file: {e}")

    return _parse_config(data)


def _parse_config(data: dict[str, Any]) -> ValidationConfig:
    """Parse configuration dictionary into ValidationConfig.

    Args:
        data: Raw configuration dictionary.

    Returns:
        Parsed validation configuration.
    """
    config = ValidationConfig()

    # Parse global rules
    global_rules = data.get("global_rules", [])
    config.global_rules = [_parse_rule(r) for r in global_rules if isinstance(r, dict)]

    # Parse categories
    for cat_name, cat_data in data.get("categories", {}).items():
        if not isinstance(cat_data, dict):
            continue
        rules = [
            _parse_rule(r) for r in cat_data.get("rules", []) if isinstance(r, dict)
        ]
        config.categories[cat_name] = CategoryRules(
            category=cat_name, rules=rules
        )

    return config


def _parse_rule(rule_data: dict[str, Any]) -> ValidationRule:
    """Parse a single rule dictionary into ValidationRule.

    Args:
        rule_data: Raw rule dictionary.

    Returns:
        Parsed validation rule.

    Raises:
        ConfigurationError: If rule is invalid.
    """
    if "id" not in rule_data:
        raise ConfigurationError("Rule missing 'id' field")

    return ValidationRule(
        rule_id=str(rule_data["id"]),
        field_name=str(rule_data.get("field", "")),
        rule_type=str(rule_data.get("type", "")),
        severity=str(rule_data.get("severity", "Warning")),
        parameters=rule_data.get("parameters", {}),
    )


class ConfigurationError(Exception):
    """Raised when configuration is invalid."""

    pass