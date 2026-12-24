"""File parsing for BIM element datasets (CSV and JSON).

This module is the *only* I/O boundary of the engine.  It converts raw file
content into normalised :class:`~bim_qaqc.models.BIMElement` objects and
reports structural problems (missing files, malformed rows, missing columns,
unsupported value types) via :class:`BIMDataError`.

Validation logic lives elsewhere (:mod:`bim_qaqc.validators`) so that future
integrations (FastAPI, IfcOpenShell, Revit) can build ``BIMElement`` lists in
memory and bypass this module entirely.
"""

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
from typing import Any

from .models import BIMElement, NULL_SENTINELS as _NULL_SENTINELS

logger = logging.getLogger(__name__)

#: Columns every dataset must provide (the required QA/QC parameters).
REQUIRED_CORE_COLUMNS: tuple[str, ...] = (
    "ElementID",
    "Category",
    "Family",
    "Type",
    "Level",
    "FireRating",
    "AssetID",
    "Material",
)



class BIMDataError(Exception):
    """Raised when input data cannot be read or is structurally invalid."""


def load_elements(path: str | Path) -> list[BIMElement]:
    """Load BIM elements from a CSV or JSON file.

    Args:
        path: Path to a ``.csv`` or ``.json`` dataset.

    Returns:
        A list of normalised elements in source order (possibly empty).

    Raises:
        BIMDataError: If the file is missing, has an unsupported extension,
            is structurally malformed, or lacks required columns.
    """
    file_path = Path(path)
    if not file_path.is_file():
        raise BIMDataError(f"Input file not found: {file_path}")

    suffix = file_path.suffix.lower()
    if suffix == ".csv":
        return _parse_csv(file_path)
    if suffix == ".json":
        return _parse_json(file_path)
    raise BIMDataError(
        f"Unsupported input file type '{suffix or '<none>'}' "
        f"(expected .csv or .json): {file_path}"
    )


def _normalise_value(raw: Any, field_name: str, source_index: int) -> str:
    """Normalise one raw value to a stripped string.

    ``None``/``"null"``/``"none"`` collapse to ``""``.  Numeric and boolean
    scalars are coerced with ``str()`` so inconsistent data types do not crash
    the pipeline.  Containers (lists/dicts) are rejected because they cannot
    represent a meaningful element attribute.
    """
    if raw is None:
        return ""
    if isinstance(raw, str):
        value = raw.strip()
    elif isinstance(raw, (int, float, bool)):
        value = str(raw)
    else:
        raise BIMDataError(
            f"Unsupported value type '{type(raw).__name__}' for field "
            f"'{field_name}' at element index {source_index}; expected a "
            f"scalar value."
        )
    if value.lower() in _NULL_SENTINELS:
        return ""
    return value


def _parse_csv(path: Path) -> list[BIMElement]:
    """Parse a CSV dataset with strict header and row-shape checking."""
    try:
        # utf-8-sig transparently strips a leading byte-order mark.
        with path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.reader(handle)
            try:
                header = next(reader)
            except StopIteration:
                raise BIMDataError(f"CSV file is empty (no header row): {path}")
            header = [column.strip() for column in header]
            duplicates = sorted(
                {name for name in header if header.count(name) > 1 and name}
            )
            if duplicates:
                raise BIMDataError(
                    f"CSV file '{path}' has duplicate column name(s): "
                    f"{', '.join(duplicates)}."
                )
            missing = [
                column
                for column in REQUIRED_CORE_COLUMNS
                if column not in header
            ]
            if missing:
                raise BIMDataError(
                    f"CSV file '{path}' is missing required column(s): "
                    f"{', '.join(missing)}."
                )

            elements: list[BIMElement] = []
            for line_number, row in enumerate(reader, start=2):
                if not row or (len(row) == 1 and not row[0].strip()):
                    continue  # tolerate blank lines
                if len(row) != len(header):
                    raise BIMDataError(
                        f"Malformed CSV row at line {line_number} of "
                        f"'{path}': expected {len(header)} columns, "
                        f"got {len(row)}."
                    )
                values = {
                    name: _normalise_value(value, name, line_number - 2)
                    for name, value in zip(header, row)
                }
                elements.append(
                    BIMElement(source_index=line_number - 2, values=values)
                )
    except OSError as exc:
        raise BIMDataError(f"Could not read CSV file '{path}': {exc}") from exc

    logger.info("Parsed %d element(s) from CSV file '%s'.", len(elements), path)
    return elements


def _parse_json(path: Path) -> list[BIMElement]:
    """Parse a JSON dataset: a top-level array of element objects."""
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise BIMDataError(f"Could not read JSON file '{path}': {exc}") from exc

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise BIMDataError(f"Invalid JSON in '{path}': {exc}") from exc

    if not isinstance(payload, list):
        raise BIMDataError(
            f"JSON root of '{path}' must be an array of element objects, "
            f"got {type(payload).__name__}."
        )

    elements: list[BIMElement] = []
    for index, item in enumerate(payload):
        if not isinstance(item, dict):
            raise BIMDataError(
                f"Element at index {index} in '{path}' is not a JSON object "
                f"(got {type(item).__name__})."
            )
        values = {
            str(key): _normalise_value(value, str(key), index)
            for key, value in item.items()
        }
        elements.append(BIMElement(source_index=index, values=values))

    logger.info("Parsed %d element(s) from JSON file '%s'.", len(elements), path)
    return elements
