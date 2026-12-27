"""Pytest configuration: make the project root importable and share fixtures."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bim_qc.config import parse_config_dict  # noqa: E402


@pytest.fixture()
def base_config_dict() -> dict[str, Any]:
    """A minimal, valid rule configuration as a dict."""
    return {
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
        "duplicate_severities": {"ElementID": "Critical", "AssetID": "Warning"},
        "fire_rating": {
            "allowed_values": ["1h", "2h", "4h"],
            "severity": "Critical",
        },
        "levels": {
            "allowed_values": ["Level 0", "Level 1", "Level 2", "Level 3"],
            "severity": "Critical",
        },
        "category_rules": {
            "Wall": {
                "required_fields": [],
                "fire_rating_required": True,
                "allowed_materials": ["Concrete", "Brick"],
            },
        },
        "info_rules": {},
    }


@pytest.fixture()
def config(base_config_dict):
    """A validated RuleConfig built from the base config dict."""
    return parse_config_dict(base_config_dict)


@pytest.fixture()
def valid_element() -> dict[str, Any]:
    """A fully valid BIM element record."""
    return {
        "ElementID": "W-001",
        "Category": "Wall",
        "Family": "Basic Wall",
        "Type": "Generic 200",
        "Level": "Level 1",
        "FireRating": "2h",
        "AssetID": "AST-1001",
        "Material": "Concrete",
    }


@pytest.fixture()
def engine(config):
    """A ValidationEngine bound to the base test configuration."""
    from bim_qc.engine import ValidationEngine

    return ValidationEngine(config)
