"""CSV and JSON file parsing.

Parsers only read files and return raw record mappings. They do not
validate values: missing columns, whitespace-only values, nulls and
inconsistent types are preserved so :mod:`bim_qa.validators` can report
them as findings instead of the parser crashing.
"""

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class ParseError(ValueError):
    """Raised when an input file is malformed or of an unsupported type."""


def load_csv(path: str | Path) -> list[dict[str, Any]]:
    """Read a CSV file as a list of record mappings.

    Header names are stripped of surrounding whitespace. Rows that are
    entirely empty are skipped. A missing column is *not* an error here;
    the resulting records simply lack that key and validation flags it.

    Raises:
        FileNotFoundError: If ``path`` does not exist.
        ParseError: If the file has no header row.
    """
    path = Path(path)
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ParseError(f"CSV file is empty or missing a header row: {path}")
        fieldnames = [name.strip() if isinstance(name, str) else name for name in reader.fieldnames]
        if not any(fieldnames):
            raise ParseError(f"CSV file is missing a header row: {path}")
        records: list[dict[str, Any]] = []
        for raw_row in reader:
            row: dict[str, Any] = {}
            for key, value in raw_row.items():
                if key is None:
                    # Values beyond the header width: no column to attach
                    # them to. Drop them rather than failing the file.
                    continue
                row[key.strip() if isinstance(key, str) else key] = value
            if all(value is None or (isinstance(value, str) and value.strip() == "")
                   for value in row.values()):
                continue
            records.append(row)
    logger.debug("Loaded %d CSV record(s) from %s", len(records), path)
    return records


def load_json(path: str | Path) -> list[dict[str, Any]]:
    """Read a JSON file as a list of record mappings.

    Accepts a top-level JSON array, or an object with an ``"elements"``
    array. Value types are preserved (numbers, booleans and ``null``)
    so the validator can normalise and report them.

    Raises:
        FileNotFoundError: If ``path`` does not exist.
        ParseError: If the JSON is malformed or not a list of objects.
    """
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ParseError(f"malformed JSON in {path}: {exc}") from exc
    if isinstance(data, dict):
        if "elements" not in data:
            raise ParseError(
                f"JSON top level must be an array or an object with an "
                f"'elements' array: {path}"
            )
        data = data["elements"]
    if not isinstance(data, list):
        raise ParseError(f"JSON top level must be an array: {path}")
    for item in data:
        if not isinstance(item, dict):
            raise ParseError(f"JSON array entries must be objects: {path}")
    records = list(data)
    logger.debug("Loaded %d JSON record(s) from %s", len(records), path)
    return records


def load_input(path: str | Path) -> list[dict[str, Any]]:
    """Load records from a ``.csv`` or ``.json`` file, by extension.

    Raises:
        FileNotFoundError: If ``path`` does not exist.
        ParseError: For malformed files or unsupported extensions.
    """
    suffix = Path(path).suffix.lower()
    if suffix == ".csv":
        return load_csv(path)
    if suffix == ".json":
        return load_json(path)
    raise ParseError(f"unsupported input file extension '{suffix}': {path}")
