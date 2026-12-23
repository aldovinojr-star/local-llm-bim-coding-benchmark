"""File parsing: CSV and JSON -> :class:`BimElement` lists.

Parsers own all format concerns (encoding, headers, malformed records);
they never apply validation rules.  Only wholly unusable input raises
:class:`ParseError`; recoverable problems (missing columns, non-object
JSON entries) are reported on :class:`ParseResult` and handled downstream.
"""

from __future__ import annotations

import csv
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence

from .models import BimElement, ParseError, REQUIRED_FIELDS

logger = logging.getLogger(__name__)


@dataclass
class ParseResult:
    """Outcome of parsing one input file."""

    elements: list[BimElement] = field(default_factory=list)
    missing_columns: list[str] = field(default_factory=list)
    malformed_rows: list[str] = field(default_factory=list)
    source_file: str = ""

    @property
    def element_count(self) -> int:
        """Number of elements successfully parsed."""
        return len(self.elements)


def parse_csv(path: str | Path) -> ParseResult:
    """Parse a CSV file of BIM elements.

    Headers are stripped of surrounding whitespace and matched
    case-sensitively against the required field names.  A header-only file
    yields an empty result (valid empty dataset).  Columns that are absent
    are reported in ``missing_columns`` and every parsed element simply
    has those fields set to ``None``.

    Args:
        path: Path to the ``.csv`` file.

    Returns:
        A :class:`ParseResult`.

    Raises:
        ParseError: If the file is missing, empty (no header row) or
            cannot be read as CSV.
    """
    csv_path = Path(path)
    if not csv_path.is_file():
        raise ParseError(f"Input file not found: {csv_path}")
    try:
        handle = csv_path.open(newline="", encoding="utf-8-sig")
    except OSError as exc:
        raise ParseError(f"Could not open {csv_path}: {exc}") from exc

    with handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ParseError(f"CSV file {csv_path} is empty or has no header row")
        headers = [(name.strip() if isinstance(name, str) else name) for name in reader.fieldnames]
        reader.fieldnames = headers
        missing = [name for name in REQUIRED_FIELDS if name not in headers]
        if missing:
            logger.warning("CSV %s is missing columns: %s", csv_path, ", ".join(missing))

        elements: list[BimElement] = []
        for index, row in enumerate(reader):
            if row is None:
                continue
            # Skip wholly blank lines instead of creating phantom elements.
            if not any(
                isinstance(value, str) and value.strip() for value in row.values() if value is not None
            ) and all(value is None for value in row.values()):
                continue
            if all(value in (None, "") for value in row.values()):
                continue
            cleaned: dict[str, Any] = {}
            for key, value in row.items():
                if key is None:  # Surplus columns beyond the header.
                    continue
                cleaned[key.strip() if isinstance(key, str) else key] = value
            elements.append(BimElement.from_mapping(cleaned, source_index=index))
    logger.info("Parsed %d elements from CSV %s", len(elements), csv_path)
    return ParseResult(elements=elements, missing_columns=missing, source_file=str(csv_path))


def _elements_from_json_payload(payload: Any, source: Path) -> tuple[list[BimElement], list[str]]:
    """Extract the element list from a decoded JSON document."""
    if isinstance(payload, list):
        entries: Sequence[Any] = payload
    elif isinstance(payload, Mapping):
        for key in ("elements", "data", "items"):
            if isinstance(payload.get(key), list):
                entries = payload[key]
                break
        else:
            raise ParseError(
                f"JSON file {source} must contain a list, or an object with an "
                f"'elements' list; got object with keys {sorted(payload)}"
            )
    else:
        raise ParseError(
            f"JSON file {source} must contain a JSON array or object, "
            f"got {type(payload).__name__}"
        )

    elements: list[BimElement] = []
    malformed: list[str] = []
    for index, entry in enumerate(entries):
        if isinstance(entry, Mapping):
            elements.append(BimElement.from_mapping(entry, source_index=index))
        else:
            malformed.append(f"Entry at index {index} is not an object: {entry!r}")
            logger.warning("Skipping non-object JSON entry at index %d in %s", index, source)
    return elements, malformed


def parse_json(path: str | Path) -> ParseResult:
    """Parse a JSON file of BIM elements.

    Accepts a top-level array, or an object wrapping the array under
    ``"elements"``, ``"data"`` or ``"items"``.  Non-object entries are
    skipped and recorded in ``malformed_rows``.

    Args:
        path: Path to the ``.json`` file.

    Returns:
        A :class:`ParseResult`.

    Raises:
        ParseError: If the file is missing or contains malformed JSON.
    """
    json_path = Path(path)
    if not json_path.is_file():
        raise ParseError(f"Input file not found: {json_path}")
    try:
        payload = json.loads(json_path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ParseError(f"JSON file {json_path} is malformed: {exc}") from exc
    except OSError as exc:
        raise ParseError(f"Could not read {json_path}: {exc}") from exc

    elements, malformed = _elements_from_json_payload(payload, json_path)
    logger.info("Parsed %d elements from JSON %s", len(elements), json_path)
    return ParseResult(
        elements=elements, malformed_rows=malformed, source_file=str(json_path)
    )


def parse_file(path: str | Path) -> ParseResult:
    """Parse a file, dispatching on its extension (``.csv`` or ``.json``).

    Args:
        path: Path to the input file.

    Returns:
        A :class:`ParseResult`.

    Raises:
        ParseError: If the extension is unsupported or parsing fails.
    """
    suffix = Path(path).suffix.lower()
    if suffix == ".csv":
        return parse_csv(path)
    if suffix == ".json":
        return parse_json(path)
    raise ParseError(f"Unsupported input format {suffix!r} for {path}; expected .csv or .json")
