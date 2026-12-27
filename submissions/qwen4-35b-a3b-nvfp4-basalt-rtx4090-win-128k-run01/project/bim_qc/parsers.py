"""File-format parsers for BIM element data (CSV and JSON).

Parsing is deliberately isolated from validation: parsers turn any supported
input file into a plain ``list[dict[str, Any]]`` of raw element records.
The validation engine then normalizes and checks those records. This keeps
the core reusable for future FastAPI / IfcOpenShell / Revit integrations
that will supply elements programmatically instead of from disk.
"""

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class ParseError(Exception):
    """Raised when an input file cannot be parsed into element records."""


def parse_file(path: str | Path) -> list[dict[str, Any]]:
    """Parse a CSV or JSON file into a list of raw element dicts.

    The file type is chosen by extension (``.json`` vs. everything else,
    treated as CSV).

    Args:
        path: Path to the input file.

    Returns:
        A list of element dictionaries (possibly empty for empty datasets).

    Raises:
        ParseError: If the file is missing, unreadable, malformed, or lacks
                    the structural requirements of its format.
    """
    path = Path(path)
    if not path.is_file():
        raise ParseError(f"Input file not found: {path}")
    try:
        if path.suffix.lower() == ".json":
            return parse_json_file(path)
        return parse_csv_file(path)
    except ParseError:
        raise
    except (OSError, UnicodeDecodeError) as exc:
        raise ParseError(f"Cannot read {path}: {exc}") from exc


def parse_csv_file(path: Path) -> list[dict[str, Any]]:
    """Parse a CSV file into element dicts.

    Headers are whitespace-normalized. Rows with missing trailing values
    yield ``None`` for those fields (handled downstream as missing values).

    Raises:
        ParseError: If the file is empty (no header row) or contains a
                    malformed/undecodable row.
    """
    elements: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ParseError(f"CSV file is empty or has no header row: {path}")
        header = [(name or "").strip() for name in reader.fieldnames]
        if not any(header):
            raise ParseError(f"CSV file has an empty header row: {path}")
        for line_no, row in enumerate(reader, start=2):
            record: dict[str, Any] = {}
            for original, normalized in zip(reader.fieldnames or [], header):
                value = row.get(original)
                if isinstance(value, list):  # csv restkey overflow
                    value = ",".join(str(v) for v in value)
                record[normalized] = value
            elements.append(record)
            logger.debug("Parsed CSV row %d from %s", line_no, path)
    return elements


def parse_json_file(path: Path) -> list[dict[str, Any]]:
    """Parse a JSON file into element dicts.

    Accepts either a top-level JSON array of elements or an object with an
    ``"elements"`` key holding the array.

    Raises:
        ParseError: If the file is not valid JSON, or its structure does not
                    match one of the accepted shapes, or an element is not
                    a JSON object.
    """
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ParseError(f"JSON file is not valid JSON ({path}): {exc}") from exc

    if isinstance(raw, dict):
        if "elements" not in raw:
            raise ParseError(
                f"JSON object must contain an 'elements' array: {path}"
            )
        raw = raw["elements"]
    if not isinstance(raw, list):
        raise ParseError(
            f"JSON root must be an array of elements or an object with "
            f"'elements': {path}"
        )
    elements: list[dict[str, Any]] = []
    for index, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ParseError(
                f"Element at index {index} in {path} is not a JSON object"
            )
        elements.append(item)
    return elements


def detect_format(path: str | Path) -> str:
    """Return ``"json"`` or ``"csv"`` for the given file path."""
    return "json" if Path(path).suffix.lower() == ".json" else "csv"
