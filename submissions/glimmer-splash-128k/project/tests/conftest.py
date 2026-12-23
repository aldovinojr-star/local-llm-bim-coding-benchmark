"""Shared fixtures and element factory for tests."""

from pathlib import Path

import pytest

from bim_qa.config import default_config
from bim_qa.models import Element

ROOT = Path(__file__).resolve().parents[1]


def make_element(**overrides: object) -> Element:
    """Build a compliant Walls element, overriding selected fields.

    Pass ``None`` to set a field to missing, or ``""`` to omit it
    from ``fields`` entirely (simulating a missing JSON key).
    """
    fields: dict[str, str | None] = {
        "ElementID": "E-001",
        "Category": "Walls",
        "Family": "Concrete Wall",
        "Type": "200mm",
        "Level": "L1",
        "FireRating": "120 min",
        "AssetID": "AST-001",
        "Material": "Concrete",
        "Description": "Load-bearing wall",
        "Manufacturer": "Acme",
    }
    row_number = overrides.pop("row_number", 1)  # type: ignore[arg-type]
    source = overrides.pop("source", "")  # type: ignore[arg-type]
    for key, value in overrides.items():
        if value == "":
            fields.pop(key, None)
        else:
            fields[key] = value  # type: ignore[assignment]
    return Element(fields=fields, row_number=int(row_number), source=str(source))


@pytest.fixture
def config():
    return default_config()


@pytest.fixture
def root() -> Path:
    return ROOT
