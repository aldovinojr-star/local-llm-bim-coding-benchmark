"""Parsing of BIM element data from CSV and JSON files.

Parsers only *normalize* raw input into :class:`BIMElement` instances;
they never apply validation rules.  Normalization rules:

* ``None`` / JSON ``null`` becomes ``""``.
* Numbers and booleans are converted to their plain string form
  (``3`` -> ``"3"``, ``3.0`` -> ``"3"``, ``True`` -> ``"true"``).
* Values are stripped; whitespace-only values become ``""``.
* Header/key matching is case-insensitive and ignores surrounding
  whitespace; unknown keys are kept in :attr:`BIMElement.extras`.

Malformed input raises :class:`BIMParseError`; unreadable files raise
:class:`BIMInputError`.
"""

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path

from .errors import BIMInputError, BIMParseError
from .models import (
    FIELD_ASSET_ID,
    FIELD_CATEGORY,
    FIELD_ELEMENT_ID,
    FIELD_FAMILY,
    FIELD_FIRE_RATING,
    FIELD_LEVEL,
    FIELD_MATERIAL,
    FIELD_TYPE,
    BIMElement,
)

logger = logging.getLogger(__name__)

_CANONICAL: dict[str, str] = {
    name.lower(): name
    for name in (
        FIELD_ELEMENT_ID,
        FIELD_CATEGORY,
        FIELD_FAMILY,
        FIELD_TYPE,
        FIELD_LEVEL,
        FIELD_FIRE_RATING,
        FIELD_ASSET_ID,
        FIELD_MATERIAL,
    )
}
_KWARG: dict[str, str] = {
    FIELD_ELEMENT_ID: "element_id",
    FIELD_CATEGORY: "category",
    FIELD_FAMILY: "family",
    FIELD_TYPE: "type_",
    FIELD_LEVEL: "level",
    FIELD_FIRE_RATING: "fire_rating",
    FIELD_ASSET_ID: "asset_id",
    FIELD_MATERIAL: "material",
}


def normalize_value(value: object) -> str:
    """Normalize one raw value to a stripped string (``""`` if empty)."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _build_element(raw: dict[object, object], source_index: int) -> BIMElement:
    """Build a :class:`BIMElement` from a raw mapping."""
    kwargs: dict[str, object] = {"source_index": source_index}
    extras: dict[str, str] = {}
    for key, value in raw.items():
        if not isinstance(key, str):
            raise BIMParseError(
                f"Row {source_index + 1}: field names must be strings, got {key!r}."
            )
        canonical = _CANONICAL.get(key.strip().lower())
        if canonical is not None:
            kwargs[_KWARG[canonical]] = normalize_value(value)
        else:
            extras[key.strip()] = normalize_value(value)
    return BIMElement(extras=extras, **kwargs)  # type: ignore[arg-type]


def read_csv_elements(path: str | Path) -> list[BIMElement]:
    """Read BIM elements from a CSV file.

    Raises:
        BIMParseError: empty file, missing/duplicate header names, or a
            row with more values than the header.
    """
    file_path = Path(path)
    try:
        handle = file_path.open(newline="", encoding="utf-8-sig")
    except OSError as exc:
        raise BIMInputError(f"Cannot read input file: {file_path}") from exc
    with handle:
        try:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                raise BIMParseError(f"CSV file is empty or has no header row: {file_path}")
            headers = [h.strip() if isinstance(h, str) else h for h in reader.fieldnames]
            if not headers or any(not h for h in headers):
                raise BIMParseError(f"CSV file has an empty header name: {file_path}")
            if len(set(headers)) != len(headers):
                raise BIMParseError(f"CSV file has duplicate header names: {file_path}")
            elements: list[BIMElement] = []
            for index, row in enumerate(reader):
                if row.get(None):
                    raise BIMParseError(
                        f"CSV row {index + 2} has more values than the header row."
                    )
                elements.append(_build_element(row, index))
        except UnicodeDecodeError as exc:
            raise BIMParseError(f"CSV file is not valid UTF-8: {file_path}") from exc
    logger.debug("Parsed %d elements from CSV %s", len(elements), file_path)
    return elements


def read_json_elements(path: str | Path) -> list[BIMElement]:
    """Read BIM elements from a JSON file.

    Accepts either a top-level list of objects or an object with an
    ``"elements"`` list.
    """
    file_path = Path(path)
    try:
        text = file_path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise BIMInputError(f"Cannot read input file: {file_path}") from exc
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise BIMParseError(f"JSON file is not valid JSON: {exc}") from exc
    if isinstance(raw, dict):
        if "elements" not in raw:
            raise BIMParseError('JSON object input must contain an "elements" list.')
        raw = raw["elements"]
    if not isinstance(raw, list):
        raise BIMParseError("JSON input must be a list of element objects.")
    elements: list[BIMElement] = []
    for index, item in enumerate(raw):
        if not isinstance(item, dict):
            raise BIMParseError(f"JSON element at index {index} is not an object.")
        elements.append(_build_element(item, index))
    logger.debug("Parsed %d elements from JSON %s", len(elements), file_path)
    return elements


def load_elements(path: str | Path) -> list[BIMElement]:
    """Load BIM elements from a CSV or JSON file, chosen by extension."""
    file_path = Path(path)
    suffix = file_path.suffix.lower()
    if suffix == ".csv":
        return read_csv_elements(file_path)
    if suffix == ".json":
        return read_json_elements(file_path)
    raise BIMParseError(
        f"Unsupported input file extension {suffix!r} for {file_path}; "
        "expected .csv or .json."
    )
