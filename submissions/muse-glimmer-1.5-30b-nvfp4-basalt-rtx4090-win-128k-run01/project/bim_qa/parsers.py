"""File parsing for BIM element data (CSV and JSON).

Parsers are the only layer that touches raw file formats.  They normalise
every value to ``str | None`` (numbers become their string form, nulls,
whitespace-only strings, booleans, lists and dicts become ``None``) and
raise :class:`ParseError` for structural problems (missing file, missing
columns, malformed JSON, non-object JSON records).  The validator never
sees raw types.
"""

from __future__ import annotations

import csv
import json
import logging
import math
from pathlib import Path
from typing import Any

from .models import BIMElement, REQUIRED_FIELDS

logger = logging.getLogger(__name__)


class ParseError(ValueError):
    """Raised when an input file cannot be parsed into BIM elements."""


def normalize_value(value: Any) -> str | None:
    """Normalise one raw cell/value to ``str | None``.

    ``None``, booleans, containers and non-finite numbers become ``None``;
    numbers become their decimal string (integral floats lose the ``.0``);
    strings are stripped and empty results become ``None``.
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            return None
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value)
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    return None


# Canonical field -> accepted raw keys (matched case-insensitively).
_KEY_ALIASES: dict[str, tuple[str, ...]] = {
    "ElementID": ("ElementID", "element_id", "elementid"),
    "Category": ("Category", "category"),
    "Family": ("Family", "family"),
    "Type": ("Type", "type"),
    "Level": ("Level", "level"),
    "FireRating": ("FireRating", "fire_rating", "firerating"),
    "AssetID": ("AssetID", "asset_id", "assetid"),
    "Material": ("Material", "material"),
}


def _lookup(record: dict[str, Any], canonical: str) -> Any:
    """Fetch *canonical* from *record*, case-insensitively, via aliases."""
    lowered = {str(k).strip().lower(): v for k, v in record.items()}
    for alias in _KEY_ALIASES[canonical]:
        if alias.lower() in lowered:
            return lowered[alias.lower()]
    return None


def _build_element(record: dict[str, Any], *, row: int | None, source: str) -> BIMElement:
    return BIMElement(
        element_id=normalize_value(_lookup(record, "ElementID")),
        category=normalize_value(_lookup(record, "Category")),
        family=normalize_value(_lookup(record, "Family")),
        type=normalize_value(_lookup(record, "Type")),
        level=normalize_value(_lookup(record, "Level")),
        fire_rating=normalize_value(_lookup(record, "FireRating")),
        asset_id=normalize_value(_lookup(record, "AssetID")),
        material=normalize_value(_lookup(record, "Material")),
        row=row,
        source=source,
    )


def load_csv(path: str | Path) -> list[BIMElement]:
    """Load BIM elements from a CSV file.

    The header must contain every field in ``REQUIRED_FIELDS``; extra
    columns are ignored and completely blank rows are skipped.
    """
    csv_path = Path(path)
    if not csv_path.is_file():
        raise ParseError(f"Input file not found: {csv_path}")
    try:
        handle = csv_path.open(newline="", encoding="utf-8-sig")
    except OSError as exc:
        raise ParseError(f"Could not open CSV file {csv_path}: {exc}") from exc
    with handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ParseError(f"CSV file {csv_path} is empty (no header row)")
        # Normalise headers: strip surrounding whitespace.
        reader.fieldnames = [(name or "").strip() for name in reader.fieldnames]
        missing = [f for f in REQUIRED_FIELDS if f not in reader.fieldnames]
        if missing:
            raise ParseError(
                f"CSV file {csv_path} is missing required columns: {', '.join(missing)}"
            )
        elements: list[BIMElement] = []
        for line_number, raw_row in enumerate(reader, start=2):
            if raw_row is None:
                continue
            values = [v for k, v in raw_row.items() if k not in (None, "")]
            if not values or all(v is None or str(v).strip() == "" for v in values):
                continue  # Skip completely blank rows.
            record = {k: v for k, v in raw_row.items() if isinstance(k, str)}
            elements.append(_build_element(record, row=line_number, source=str(csv_path)))
    logger.info("Parsed %d elements from CSV %s", len(elements), csv_path)
    return elements


def load_json(path: str | Path) -> list[BIMElement]:
    """Load BIM elements from a JSON file containing an array of objects."""
    json_path = Path(path)
    if not json_path.is_file():
        raise ParseError(f"Input file not found: {json_path}")
    try:
        raw = json.loads(json_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ParseError(f"Malformed JSON in {json_path}: {exc}") from exc
    if not isinstance(raw, list):
        raise ParseError(f"JSON file {json_path} must contain an array of element objects")
    elements: list[BIMElement] = []
    for index, item in enumerate(raw, start=1):
        if not isinstance(item, dict):
            raise ParseError(
                f"JSON file {json_path}: record {index} is not a JSON object"
            )
        elements.append(_build_element(item, row=index, source=str(json_path)))
    logger.info("Parsed %d elements from JSON %s", len(elements), json_path)
    return elements


def load_file(path: str | Path) -> list[BIMElement]:
    """Load BIM elements, dispatching on the ``.csv`` / ``.json`` suffix."""
    input_path = Path(path)
    suffix = input_path.suffix.lower()
    if suffix == ".csv":
        return load_csv(input_path)
    if suffix == ".json":
        return load_json(input_path)
    raise ParseError(
        f"Unsupported input format {suffix or '(none)'!r} for {input_path}; "
        "expected a .csv or .json file"
    )
