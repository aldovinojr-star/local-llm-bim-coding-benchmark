"""Shared fixtures / factories for the BIM QA/QC test suite."""

from __future__ import annotations

import pytest

from bim_qa.models import BIMElement, CategoryRule, ValidationConfig


def make_element(**overrides) -> BIMElement:
    """Build a valid, compliant BIMElement, overriding given fields."""
    values = dict(
        element_id="EL-001",
        category="Walls",
        family="Brick Wall",
        type="200mm",
        level="L1",
        fire_rating="90",
        asset_id="AST-001",
        material="Concrete",
        row=2,
    )
    values.update(overrides)
    return BIMElement(**values)


@pytest.fixture
def sample_config() -> ValidationConfig:
    """A small in-memory config covering Walls and Doors."""
    return ValidationConfig(
        required_fields=(
            "ElementID", "Category", "Family", "Type",
            "Level", "FireRating", "AssetID", "Material",
        ),
        valid_fire_ratings=("0", "30", "60", "90", "120", "180", "240"),
        valid_levels=("Basement", "L0", "L1", "L2", "L3", "L4", "L5", "Roof"),
        categories={
            "Walls": CategoryRule(
                allowed_fire_ratings=("0", "60", "90", "120", "180"),
                allowed_levels=("Basement", "L0", "L1", "L2", "L3", "L4", "L5", "Roof"),
            ),
            "Doors": CategoryRule(
                allowed_fire_ratings=("30", "60", "90", "120"),
                allowed_levels=("Basement", "L0", "L1", "L2", "L3", "L4", "L5"),
            ),
        },
        generic_material_values=("Generic", "Unknown", "TBD", "N/A"),
        generic_family_values=("Generic", "Unknown", "TBD"),
    )


@pytest.fixture
def default_config_path():
    """Absolute path to the shipped default rules file."""
    from pathlib import Path

    return Path(__file__).resolve().parent.parent / "config" / "default_rules.json"
