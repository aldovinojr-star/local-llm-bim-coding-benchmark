"""Shared fixtures for tests."""

import pytest
import json
import csv
from pathlib import Path
from typing import Dict, List, Any


@pytest.fixture
def sample_wall_element() -> Dict[str, Any]:
    """Return a sample valid wall element."""
    return {
        "ElementID": "WALL_001",
        "Category": "Wall",
        "Family": "Basic Wall",
        "Type": "Exterior",
        "Level": "1",
        "FireRating": "2-hour",
        "AssetID": "ASSET_001",
        "Material": "Concrete",
    }


@pytest.fixture
def sample_door_element() -> Dict[str, Any]:
    """Return a sample valid door element."""
    return {
        "ElementID": "DOOR_001",
        "Category": "Door",
        "Family": "Single-Flush",
        "Type": "Panel",
        "Level": "1",
        "FireRating": "1-hour",
        "AssetID": "ASSET_002",
        "Material": "Wood",
    }


@pytest.fixture
def sample_window_element() -> Dict[str, Any]:
    """Return a sample valid window element."""
    return {
        "ElementID": "WINDOW_001",
        "Category": "Window",
        "Family": "Fixed",
        "Type": "Square Top",
        "Level": "2",
        "FireRating": "",
        "AssetID": "ASSET_003",
        "Material": "Glass",
    }


@pytest.fixture
def sample_invalid_element() -> Dict[str, Any]:
    """Return a sample invalid element."""
    return {
        "ElementID": "",
        "Category": "Wall",
        "Family": "",
        "Type": "",
        "Level": "",
        "FireRating": "invalid-rating",
        "AssetID": "",
        "Material": "",
    }


@pytest.fixture
def sample_config() -> Dict[str, Any]:
    """Return a sample configuration."""
    return {
        "required_fields": ["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"],
        "category_rules": {
            "Wall": {
                "required_fields": ["FireRating", "Material"],
                "valid_fire_ratings": ["1-hour", "2-hour", "4-hour"],
            },
            "Door": {
                "required_fields": ["FireRating"],
                "valid_fire_ratings": ["20-minute", "45-minute", "1-hour"],
            },
            "Window": {
                "required_fields": [],
                "valid_fire_ratings": [],
            },
        },
        "severity_levels": {
            "missing_required_field": "Critical",
            "invalid_fire_rating": "Critical",
            "invalid_level": "Critical",
            "duplicate_element_id": "Critical",
            "duplicate_asset_id": "Critical",
        },
    }


@pytest.fixture
def config_file(tmp_path, sample_config) -> Path:
    """Create a temporary configuration file."""
    config_path = tmp_path / "rules.json"
    with config_path.open("w") as f:
        json.dump(sample_config, f)
    return config_path


@pytest.fixture
def sample_csv_file(tmp_path, sample_wall_element, sample_door_element, sample_window_element) -> Path:
    """Create a temporary CSV file with sample elements."""
    csv_path = tmp_path / "elements.csv"
    fieldnames = ["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"]
    
    with csv_path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerow(sample_wall_element)
        writer.writerow(sample_door_element)
        writer.writerow(sample_window_element)
    
    return csv_path


@pytest.fixture
def sample_json_file(tmp_path, sample_wall_element, sample_door_element, sample_window_element) -> Path:
    """Create a temporary JSON file with sample elements."""
    json_path = tmp_path / "elements.json"
    elements = [sample_wall_element, sample_door_element, sample_window_element]
    
    with json_path.open("w") as f:
        json.dump(elements, f)
    
    return json_path


@pytest.fixture
def sample_invalid_csv_file(tmp_path) -> Path:
    """Create a temporary CSV file with invalid data."""
    csv_path = tmp_path / "invalid_elements.csv"
    fieldnames = ["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"]
    
    with csv_path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        # Missing ElementID
        writer.writerow({
            "ElementID": "",
            "Category": "Wall",
            "Family": "",
            "Type": "",
            "Level": "",
            "FireRating": "invalid-rating",
            "AssetID": "",
            "Material": "",
        })
    
    return csv_path


@pytest.fixture
def duplicate_id_csv_file(tmp_path) -> Path:
    """Create a CSV file with duplicate ElementIDs."""
    csv_path = tmp_path / "duplicate_ids.csv"
    fieldnames = ["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"]
    
    with csv_path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        # Two elements with same ElementID
        writer.writerow({
            "ElementID": "DUPLICATE_001",
            "Category": "Wall",
            "Family": "Basic Wall",
            "Type": "Exterior",
            "Level": "1",
            "FireRating": "2-hour",
            "AssetID": "ASSET_001",
            "Material": "Concrete",
        })
        writer.writerow({
            "ElementID": "DUPLICATE_001",
            "Category": "Wall",
            "Family": "Basic Wall",
            "Type": "Exterior",
            "Level": "1",
            "FireRating": "2-hour",
            "AssetID": "ASSET_002",
            "Material": "Concrete",
        })
    
    return csv_path


@pytest.fixture
def duplicate_asset_csv_file(tmp_path) -> Path:
    """Create a CSV file with duplicate AssetIDs."""
    csv_path = tmp_path / "duplicate_assets.csv"
    fieldnames = ["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"]
    
    with csv_path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        # Two elements with same AssetID
        writer.writerow({
            "ElementID": "ELEMENT_001",
            "Category": "Wall",
            "Family": "Basic Wall",
            "Type": "Exterior",
            "Level": "1",
            "FireRating": "2-hour",
            "AssetID": "SHARED_ASSET",
            "Material": "Concrete",
        })
        writer.writerow({
            "ElementID": "ELEMENT_002",
            "Category": "Wall",
            "Family": "Basic Wall",
            "Type": "Exterior",
            "Level": "1",
            "FireRating": "2-hour",
            "AssetID": "SHARED_ASSET",
            "Material": "Concrete",
        })
    
    return csv_path


@pytest.fixture
def empty_csv_file(tmp_path) -> Path:
    """Create a temporary empty CSV file."""
    csv_path = tmp_path / "empty.csv"
    csv_path.write_text("ElementID,Category,Family,Type,Level,FireRating,AssetID,Material\n")
    return csv_path