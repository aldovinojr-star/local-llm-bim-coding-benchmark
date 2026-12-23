"""Parsing of CSV and JSON BIM element files.

Parsers only normalise raw source data into :class:`~bim_qa.models.Element`
objects. They perform no rule validation. Normalisation rules:

* strings are stripped; whitespace-only values become ``None``
* JSON ``null`` becomes ``None``
* JSON numbers/booleans become strings (``true``/``false`` for booleans)
* JSON objects/arrays become compact, key-sorted JSON strings
* CSV headers are matched case-insensitively to the canonical names
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from .models import REQUIRED_FIELDS, Element


class ParseError(Exception):
    """Raised when an input file is missing, malformed, or unsupported."""


_CANONICAL_KEYS: dict[str, str] = {
    "elementid": "ElementID",
    "category": "Category",
    "family": "Family",
    "type": "Type",
    "level": "Level",
    "firerating": "FireRating",
    "assetid": "AssetID",
    "material": "Material",
    "description": "Description",
    "manufacturer": "Manufacturer",
    "hardware": "Hardware",
    "ductsize": "DuctSize",
    "diameter": "Diameter",
}


def normalize_value(value: Any) -> str | None:
    """Normalise one raw value to a stripped string or ``None``."""
    if value is None:
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        stripped = value.strip()
        return stripped if stripped else None
    if isinstance(value, (dict, list)):
        return json.dumps(value, sort_keys=True, ensure_ascii=False)
    return str(value).strip() or None


def _canonical_key(header: str) -> str:
    """Map a header/key to its canonical spelling when known."""
    return _CANONICAL_KEYS.get(header.strip().lower(), header.strip())


def parse_csv(path: str | Path) -> list[Element]:
    """Parse a CSV file into elements.

    Raises :class:`ParseError` for a missing file, an empty file, a
    duplicate column, a missing required column, or unreadable content.
    Blank rows are skipped.
    """
    path = Path(path)
    try:
        handle = path.open(newline="", encoding="utf-8-sig")
    except FileNotFoundError as exc:
        raise ParseError(f"Input file not found: {path}") from exc
    except OSError as exc:
        raise ParseError(f"Cannot read input file {path}: {exc}") from exc

    with handle:
        try:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                raise ParseError(f"CSV file is empty: {path}")
            raw_headers = reader.fieldnames
            if any(h is None or h.strip() == "" for h in raw_headers):
                raise ParseError(f"CSV file {path} has an empty column name.")
            canonical = [_canonical_key(h) for h in raw_headers]
            if len(set(canonical)) != len(canonical):
                raise ParseError(f"CSV file {path} has duplicate column names.")
            missing = [name for name in REQUIRED_FIELDS if name not in canonical]
            if missing:
                raise ParseError(
                    f"CSV file {path} is missing required columns: "
                    + ", ".join(missing)
                )
            elements: list[Element] = []
            for row_number, raw_row in enumerate(reader, start=2):
                values = [
                    v
                    for key, v in raw_row.items()
                    if key is not None
                ]
                if all(
                    v is None or (isinstance(v, str) and v.strip() == "")
                    for v in values
                ):
                    continue
                fields = {
                    canon: normalize_value(raw_row.get(raw_header))
                    for raw_header, canon in zip(raw_headers, canonical)
                }
                elements.append(
                    Element(fields=fields, row_number=row_number, source=str(path))
                )
            return elements
        except ParseError:
            raise
        except (csv.Error, UnicodeDecodeError) as exc:
            raise ParseError(f"Malformed CSV file {path}: {exc}") from exc


def parse_json(path: str | Path) -> list[Element]:
    """Parse a JSON file into elements.

    Accepts either a top-level array of objects or an object with an
    ``"elements"`` array. Missing keys are not a parse error; they
    become missing values for the validator. Non-object entries and
    malformed JSON raise :class:`ParseError`.
    """
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError as exc:
        raise ParseError(f"Input file not found: {path}") from exc
    except OSError as exc:
        raise ParseError(f"Cannot read input file {path}: {exc}") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ParseError(f"Invalid JSON in file {path}: {exc}") from exc

    if isinstance(data, dict) and "elements" in data:
        items = data["elements"]
        if not isinstance(items, list):
            raise ParseError(f"JSON file {path}: 'elements' must be an array.")
    elif isinstance(data, list):
        items = data
    else:
        raise ParseError(
            f"JSON file {path} must be an array of elements or an object "
            "with an 'elements' array."
        )

    elements: list[Element] = []
    for index, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            raise ParseError(
                f"JSON file {path}: element at position {index} is not an object."
            )
        fields = {
            _canonical_key(str(key)): normalize_value(value)
            for key, value in item.items()
        }
        elements.append(Element(fields=fields, row_number=index, source=str(path)))
    return elements


def parse_file(path: str | Path) -> list[Element]:
    """Dispatch to the CSV or JSON parser based on the file extension."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return parse_csv(path)
    if suffix == ".json":
        return parse_json(path)
    raise ParseError(
        f"Unsupported input file type '{suffix or '(no extension)'}' for {path}; "
        "expected .csv or .json."
    )
