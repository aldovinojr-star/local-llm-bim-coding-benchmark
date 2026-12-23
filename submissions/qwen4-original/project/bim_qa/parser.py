"""File parsing module for BIM data.

Handles reading and parsing of BIM element data from CSV and JSON files
with robust error handling for malformed files and inconsistent data types.
"""

import csv
import json
from pathlib import Path
from typing import Any

from .models import BimElement


class ParseError(Exception):
    """Raised when file parsing fails."""

    pass


def parse_csv(file_path: str | Path) -> list[BimElement]:
    """Parse BIM data from CSV file.

    Args:
        file_path: Path to CSV file.

    Returns:
        List of BimElement instances.

    Raises:
        ParseError: If file cannot be read or parsed.
    """
    path = Path(file_path)

    if not path.exists():
        raise ParseError(f"File not found: {file_path}")

    if not path.is_file():
        raise ParseError(f"Expected a file, got: {file_path}")

    elements: list[BimElement] = []
    fieldnames: list[str] = []

    try:
        with open(path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            fieldnames = list(reader.fieldnames or [])

            if not fieldnames:
                raise ParseError("CSV file has no header row")

            for row_num, row in enumerate(reader, start=2):
                try:
                    element = _row_to_element(row, fieldnames, row_num)
                    if element is not None:
                        elements.append(element)
                except Exception as e:
                    # Skip rows with errors but log them
                    continue

    except IOError as e:
        raise ParseError(f"Cannot read file: {e}")
    except csv.Error as e:
        raise ParseError(f"Invalid CSV format: {e}")

    return elements


def parse_json(file_path: str | Path) -> list[BimElement]:
    """Parse BIM data from JSON file.

    Args:
        file_path: Path to JSON file.

    Returns:
        List of BimElement instances.

    Raises:
        ParseError: If file cannot be read or parsed.
    """
    path = Path(file_path)

    if not path.exists():
        raise ParseError(f"File not found: {file_path}")

    if not path.is_file():
        raise ParseError(f"Expected a file, got: {file_path}")

    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        raise ParseError(f"Invalid JSON format: {e}")
    except IOError as e:
        raise ParseError(f"Cannot read file: {e}")

    if not isinstance(data, list):
        raise ParseError("JSON root must be an array")

    elements: list[BimElement] = []

    for i, item in enumerate(data):
        if not isinstance(item, dict):
            continue

        try:
            element = _dict_to_element(item)
            if element is not None:
                elements.append(element)
        except Exception:
            # Skip invalid items
            continue

    return elements


def _row_to_element(
    row: dict[str, str], fieldnames: list[str], row_num: int
) -> BimElement | None:
    """Convert CSV row to BimElement.

    Args:
        row: Raw row dictionary.
        fieldnames: List of expected field names.
        row_num: Row number for error messages.

    Returns:
        BimElement if row is valid, None otherwise.
    """
    # Extract fields with default values for missing columns
    element_id = _clean_value(row.get("ElementID", ""))
    category = _clean_value(row.get("Category", ""))
    family = _clean_value(row.get("Family", ""))
    type_name = _clean_value(row.get("Type", ""))
    level = _clean_value(row.get("Level", ""))
    fire_rating = _clean_value(row.get("FireRating", ""))
    asset_id = _clean_value(row.get("AssetID", ""))
    material = _clean_value(row.get("Material", ""))

    # Skip rows with empty element_id or category
    if not element_id or not category:
        return None

    # Normalize severity to handle potential variations
    raw_data = dict(row)

    return BimElement(
        element_id=element_id,
        category=category,
        family=family,
        type_name=type_name,
        level=level,
        fire_rating=fire_rating,
        asset_id=asset_id,
        material=material,
        raw_data=raw_data,
    )


def _dict_to_element(data: dict[str, Any]) -> BimElement | None:
    """Convert JSON dictionary to BimElement.

    Args:
        data: Raw dictionary from JSON.

    Returns:
        BimElement if valid, None otherwise.
    """
    # Extract fields with default values
    element_id = _clean_value(str(data.get("ElementID", "")))
    category = _clean_value(str(data.get("Category", "")))
    family = _clean_value(str(data.get("Family", "")))
    type_name = _clean_value(str(data.get("Type", "")))
    level = _clean_value(str(data.get("Level", "")))
    fire_rating = _clean_value(str(data.get("FireRating", "")))
    asset_id = _clean_value(str(data.get("AssetID", "")))
    material = _clean_value(str(data.get("Material", "")))

    if not element_id or not category:
        return None

    return BimElement(
        element_id=element_id,
        category=category,
        family=family,
        type_name=type_name,
        level=level,
        fire_rating=fire_rating,
        asset_id=asset_id,
        material=material,
        raw_data=data,
    )


def _clean_value(value: Any) -> str:
    """Clean and normalize a value.

    Args:
        value: Value to clean.

    Returns:
        Cleaned string value.
    """
    if value is None:
        return ""

    if isinstance(value, list):
        # Handle list values (e.g., multiple materials)
        return ";".join(str(v) for v in value)

    # Convert to string and preserve whitespace for validation
    return str(value)


def detect_file_type(file_path: str | Path) -> str:
    """Detect and return the type of BIM data file.

    Args:
        file_path: Path to (potentially) an BIM data file.

    Returns:
        File type string: 'csv', 'json', or 'unknown'.
    """
    path = Path(file_path)

    if not path.exists():
        raise ParseError(f"File not found: {file_path}")

    suffix = path.suffix.lower()
    if suffix == ".csv":
        return "csv"
    if suffix in (".json", ".jsn"):
        return "json"

    # Try sniffing content first
    return _sniff_file_type(path)


def _sniff_file_type(path: Path) -> str:
    """Sniff file type by reading first non-empty line.

    Args:
        path: File path.

    Returns:
        Detected file type.
    """
    try:
        with open(path, encoding="utf-8") as f:
            for _ in range(10):
                line = f.readline()
                if line.strip():
                    # Check if looks like JSON array or object
                    if line.strip().startswith("[") or line.strip().startswith("{"):
                        return "json"
                    # Default to csv
                    return "csv"
    except IOError:
        pass

    return "unknown"


def parse_file(file_path: str | Path) -> list[BimElement]:
    """Parse BIM file from either CSV or JSON.

    Args:
        file_path: Path to input file.

    Returns:
        List of BimElement instances.
    """
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix == ".csv":
        return parse_csv(path)
    if suffix == ".json":
        return parse_json(path)

    # Try both
    try:
        return parse_csv(path)
    except ParseError:
        try:
            return parse_json(path)
        except ParseError:
            raise ParseError(f"Cannot parse file as CSV or JSON: {file_path}")