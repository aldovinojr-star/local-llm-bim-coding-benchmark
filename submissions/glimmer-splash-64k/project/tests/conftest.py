"""Shared fixtures and factories for the BIM QA/QC test suite."""

from __future__ import annotations

from pathlib import Path

import pytest

from bim_qaqc.config import default_config, load_config
from bim_qaqc.models import BIMElement

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_CSV = PROJECT_ROOT / "data" / "sample_elements.csv"
SAMPLE_JSON = PROJECT_ROOT / "data" / "sample_elements.json"
RULES_JSON = PROJECT_ROOT / "config" / "rules.json"


def make_element(**overrides: object) -> BIMElement:
    """Return a fully compliant BIMElement, optionally overriding fields."""
    values: dict[str, object] = {
        "element_id": "E-001",
        "category": "Walls",
        "family": "Basic Wall",
        "type_": "Interior - 150mm",
        "level": "L1",
        "fire_rating": "60 min",
        "asset_id": "A-001",
        "material": "Concrete",
        "source_index": 0,
    }
    values.update(overrides)
    return BIMElement(**values)  # type: ignore[arg-type]


@pytest.fixture()
def config():
    return default_config()


@pytest.fixture()
def file_config():
    return load_config(RULES_JSON)


@pytest.fixture()
def compliant_element():
    return make_element()
