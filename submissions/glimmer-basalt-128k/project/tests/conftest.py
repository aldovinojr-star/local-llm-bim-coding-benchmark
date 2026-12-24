"""Shared fixtures and record builders for the test suite."""

from __future__ import annotations

from bim_qa.config import RulesConfig, parse_config


def make_config(**overrides: object) -> RulesConfig:
    """Build a small, deterministic rules configuration."""
    data: dict[str, object] = {
        "required_fields": [
            "ElementID", "Category", "Family", "Type",
            "Level", "FireRating", "AssetID", "Material",
        ],
        "global": {
            "allowed_levels": ["Ground", "L01", "L02", "L03", "Roof"],
            "valid_fire_ratings": ["30 min", "60 min", "90 min", "120 min", "1 hr", "2 hr", "EI 60", "EI 90", "NR"],
        },
        "categories": {
            "Doors": {"required_fields": ["FireRating", "Material"], "fire_rating_required": True},
            "Walls": {"required_fields": ["FireRating", "Material"], "fire_rating_required": True},
            "Floors": {"required_fields": ["Material"], "fire_rating_required": False},
            "Columns": {"required_fields": ["Material"], "fire_rating_required": False},
            "Windows": {"required_fields": ["Material"], "fire_rating_required": False},
        },
    }
    data.update(overrides)
    return parse_config(data)


def make_record(**overrides: object) -> dict[str, object]:
    """Return a fully compliant Doors record, with optional overrides."""
    record: dict[str, object] = {
        "ElementID": "E-001",
        "Category": "Doors",
        "Family": "Wooden Single Doors",
        "Type": "Fire Door 60",
        "Level": "L01",
        "FireRating": "60 min",
        "AssetID": "A-001",
        "Material": "Pine",
    }
    record.update(overrides)
    return record
