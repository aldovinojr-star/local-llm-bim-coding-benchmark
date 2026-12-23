"""Shared fixtures and helpers for the BIM QA test suite."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from bim_qa import BimElement, load_config
from bim_qa.config import config_from_dict

ROOT = Path(__file__).resolve().parent.parent


def make_element(**overrides: object) -> BimElement:
    """Return a fully compliant Wall element, with any fields overridden."""
    data: dict[str, object] = {
        "ElementID": "E-1",
        "Category": "Walls",
        "Family": "Concrete Wall",
        "Type": "200mm Solid",
        "Level": "L1",
        "FireRating": "60 min",
        "AssetID": "A-1",
        "Material": "Concrete",
    }
    data.update(overrides)
    return BimElement.from_mapping(data)


@pytest.fixture()
def config():
    return load_config(ROOT / "config" / "rules.json")


@pytest.fixture()
def minimal_config():
    return config_from_dict({})


@pytest.fixture()
def sample_csv() -> Path:
    return ROOT / "data" / "sample_elements.csv"


@pytest.fixture()
def sample_json() -> Path:
    return ROOT / "data" / "sample_elements.json"


def write_json(path: Path, payload: object) -> Path:
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path
