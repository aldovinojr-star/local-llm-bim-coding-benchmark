"""Shared pytest fixtures and helpers for the BIM QA/QC test suite."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from bim_qaqc.config import RuleConfig, load_rule_config  # noqa: E402
from bim_qaqc.models import BIMElement  # noqa: E402
from bim_qaqc.parser import load_elements  # noqa: E402
from bim_qaqc.validators import ValidationEngine  # noqa: E402

SAMPLE_CSV = PROJECT_ROOT / "data" / "sample_elements.csv"
SAMPLE_JSON = PROJECT_ROOT / "data" / "sample_elements.json"
DEFAULT_RULES = PROJECT_ROOT / "config" / "default_rules.json"

#: Field set that is fully valid under the shipped default rules.
BASE_ELEMENT_FIELDS: dict[str, str] = {
    "ElementID": "DOR-00001",
    "Category": "Door",
    "Family": "Single-Leaf",
    "Type": "D-01",
    "Level": "L01",
    "FireRating": "90MIN",
    "AssetID": "AST-000001",
    "Material": "Steel",
}


def make_element(index: int = 0, **overrides: str | None) -> BIMElement:
    """Build a valid :class:`BIMElement` with optional field overrides.

    Args:
        index: Source index for the element.
        **overrides: Field values to apply.  ``None`` removes the field
            entirely (simulating an absent key), any other value replaces it.
    """
    values = dict(BASE_ELEMENT_FIELDS)
    for key, value in overrides.items():
        if value is None:
            values.pop(key, None)
        else:
            values[key] = value
    return BIMElement(source_index=index, values=values)


@pytest.fixture
def rules_config() -> RuleConfig:
    """The shipped default rule configuration."""
    return load_rule_config(DEFAULT_RULES)


@pytest.fixture
def engine(rules_config: RuleConfig) -> ValidationEngine:
    """A validation engine backed by the shipped default rules."""
    return ValidationEngine(rules_config)


@pytest.fixture
def sample_csv_elements() -> list[BIMElement]:
    """Elements parsed from the synthetic CSV sample."""
    return load_elements(SAMPLE_CSV)


@pytest.fixture
def sample_json_elements() -> list[BIMElement]:
    """Elements parsed from the synthetic JSON sample."""
    return load_elements(SAMPLE_JSON)
