"""Synthetic BIM sample data for testing and demonstration.

Creates realistic building element data for validation testing.
"""

import csv
import json
import random
from pathlib import Path


def create_sample_csv(output_path: str | Path) -> str:
    """Create sample CSV file with BIM element data.

    Args:
        output_path: Path to write CSV file.

    Returns:
        Path to created CSV file.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    elements = [
        # Wall elements (first two are duplicates for testing)
        {"ElementID": "W-001", "Category": "Wall", "Family": "Basic Wall", "Type": "Exterior", "Level": "0", "FireRating": "60", "AssetID": "A-001", "Material": "Concrete"},
        {"ElementID": "W-002", "Category": "Wall", "Family": "Basic Wall", "Type": "Exterior", "Level": "0", "FireRating": "60", "AssetID": "A-002", "Material": "Brick"},
        {"ElementID": "W-003", "Category": "Wall", "Family": "Basic Wall", "Type": "Interior", "Level": "1", "FireRating": "30", "AssetID": "A-003", "Material": "Gypsum"},
        {"ElementID": "W-004", "Category": "Wall", "Family": "Curtain Wall", "Type": "Storefront", "Level": "0", "FireRating": "0", "AssetID": "A-004", "Material": "Glass"},
        {"ElementID": "W-005", "Category": "Wall", "Family": "Basic Wall", "Type": "Interior", "Level": "2", "FireRating": "30", "AssetID": "A-005", "Material": "Wood"},
        
        # Door elements
        {"ElementID": "D-001", "Category": "Door", "Family": "Single-Door", "Type": "Panel", "Level": "0", "FireRating": "90", "AssetID": "A-006", "Material": "Steel"},
        {"ElementID": "D-002", "Category": "Door", "Family": "Double-Door", "Type": "Panel", "Level": "0", "FireRating": "60", "AssetID": "A-007", "Material": "Wood"},
        {"ElementID": "D-003", "Category": "Door", "Family": "Sliding-Door", "Type": "Automatic", "Level": "1", "FireRating": "0", "AssetID": "A-008", "Material": "Aluminum"},
        
        # Window elements
        {"ElementID": "WIN-001", "Category": "Window", "Family": "Fixed Window", "Type": "Picture", "Level": "1", "FireRating": "30", "AssetID": "A-009", "Material": "Glass"},
        {"ElementID": "WIN-002", "Category": "Window", "Family": "Casement Window", "Type": "Single-Sash", "Level": "2", "FireRating": "30", "AssetID": "A-010", "Material": "Wood"},
        {"ElementID": "WIN-003", "Category": "Window", "Family": "Sliding Window", "Type": "Track", "Level": "0", "FireRating": "0", "AssetID": "A-011", "Material": "uPVC"},
        
        # Slab elements
        {"ElementID": "S-001", "Category": "Slab", "Family": "Floor Slab", "Type": "Regular", "Level": "0", "FireRating": "120", "AssetID": "A-012", "Material": "Concrete"},
        {"ElementID": "S-002", "Category": "Slab", "Family": "Roof Slab", "Type": "Insulated", "Level": "0", "FireRating": "90", "AssetID": "A-013", "Material": "Concrete"},
        
        # Beam elements
        {"ElementID": "B-001", "Category": "Beam", "Family": "W-Beam", "Type": "Wide Flange", "Level": "0", "FireRating": "0", "AssetID": "A-014", "Material": "Steel"},
        {"ElementID": "B-002", "Category": "Beam", "Family": "L-Beam", "Type": "Angle", "Level": "1", "FireRating": "0", "AssetID": "A-015", "Material": "Steel"},
        
        # Column elements
        {"ElementID": "C-001", "Category": "Column", "Family": "Rectangular Column", "Type": "Column", "Level": "0", "FireRating": "0", "AssetID": "A-016", "Material": "Concrete"},
        {"ElementID": "C-002", "Category": "Column", "Family": "Round Column", "Type": "Column", "Level": "1", "FireRating": "0", "AssetID": "A-017", "Material": "Concrete"},
        
        # Floor elements
        {"ElementID": "F-001", "Category": "Floor", "Family": "Finished Floor", "Type": "Tile", "Level": "0", "FireRating": "0", "AssetID": "A-018", "Material": "Tile"},
        {"ElementID": "F-002", "Category": "Floor", "Family": "Finished Floor", "Type": "Hardwood", "Level": "1", "FireRating": "0", "AssetID": "A-019", "Material": "Wood"},
        
        # Roof elements
        {"ElementID": "R-001", "Category": "Roof", "Family": "Flat Roof", "Type": "Membrane", "Level": "0", "FireRating": "60", "AssetID": "A-020", "Material": "Asphalt"},
        {"ElementID": "R-002", "Category": "Roof", "Family": "Sloped Roof", "Type": "Metal", "Level": "0", "FireRating": "0", "AssetID": "A-021", "Material": "Metal"},
        
        # Invalid elements for testing
        {"ElementID": "I-001", "Category": "Unknown", "Family": "", "Type": "Invalid", "Level": "99", "FireRating": "abc", "AssetID": "A-022", "Material": "Unknown"},
        {"ElementID": "I-002", "Category": "Wall", "Family": "Basic Wall", "Type": "Exterior", "Level": "0", "FireRating": "999", "AssetID": "A-023", "Material": "Concrete"},
        
        # Empty fields
        {"ElementID": "E-001", "Category": "Wall", "Family": "", "Type": "", "Level": "", "FireRating": "", "AssetID": "A-024", "Material": ""},
        
        # Duplicate ElementID
        {"ElementID": "W-001", "Category": "Wall", "Family": "Basic Wall", "Type": "Interior", "Level": "3", "FireRating": "30", "AssetID": "A-025", "Material": "Glass"},
        
        # Duplicate AssetID
        {"ElementID": "W-006", "Category": "Wall", "Family": "Basic Wall", "Type": "Interior", "Level": "0", "FireRating": "30", "AssetID": "A-001", "Material": "Concrete"},
    ]

    fieldnames = ["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"]

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(elements)

    return str(path)


def create_sample_json(output_path: str | Path) -> str:
    """Create sample JSON file with BIM element data.

    Args:
        output_path: Path to write JSON file.

    Returns:
        Path to created JSON file.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    elements = [
        {
            "ElementID": "W-101",
            "Category": "Wall",
            "Family": "Basic Wall",
            "Type": "Exterior",
            "Level": "0",
            "FireRating": "90",
            "AssetID": "A-101",
            "Material": "Concrete",
        },
        {
            "ElementID": "D-101",
            "Category": "Door",
            "Family": "Single-Door",
            "Type": "Panel",
            "Level": "1",
            "FireRating": "60",
            "AssetID": "A-102",
            "Material": "Wood",
        },
        {
            "ElementID": "WIN-101",
            "Category": "Window",
            "Family": "Fixed Window",
            "Type": "Picture",
            "Level": "2",
            "FireRating": "30",
            "AssetID": "A-103",
            "Material": "Glass",
        },
        {
            "ElementID": "S-101",
            "Category": "Slab",
            "Family": "Floor Slab",
            "Type": "Regular",
            "Level": "0",
            "FireRating": "120",
            "AssetID": "A-104",
            "Material": "Concrete",
        },
        {
            "ElementID": "B-101",
            "Category": "Beam",
            "Family": "W-Beam",
            "Type": "Wide Flange",
            "Level": "0",
            "FireRating": "0",
            "AssetID": "A-105",
            "Material": "Steel",
        },
        {
            "ElementID": "C-101",
            "Category": "Column",
            "Family": "Rectangular Column",
            "Type": "Column",
            "Level": "0",
            "FireRating": "0",
            "AssetID": "A-106",
            "Material": "Concrete",
        },
        {
            "ElementID": "F-101",
            "Category": "Floor",
            "Family": "Finished Floor",
            "Type": "Tile",
            "Level": "0",
            "FireRating": "0",
            "AssetID": "A-107",
            "Material": "Tile",
        },
        {
            "ElementID": "R-101",
            "Category": "Roof",
            "Family": "Flat Roof",
            "Type": "Membrane",
            "Level": "0",
            "FireRating": "60",
            "AssetID": "A-108",
            "Material": "Asphalt",
        },
    ]

    with open(path, "w", encoding="utf-8") as f:
        json.dump(elements, f, indent=2, ensure_ascii=False)

    return str(path)


def create_empty_csv(output_path: str | Path) -> str:
    """Create empty CSV file with headers only.

    Args:
        output_path: Path to write CSV file.

    Returns:
        Path to created CSV file.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = ["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"]

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

    return str(path)


def create_malformed_csv(output_path: str | Path) -> str:
    """Create malformed CSV file with invalid data for error testing.

    Args:
        output_path: Path to write CSV file.

    Returns:
        Path to created CSV file.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    # Invalid: missing headers, inconsistent columns, wrong types
    bad_content = """ElementID,Category,Family,Level,FireRating
W-001,Wall,Basic Wall,0,abc
W-002,Wall,,0
W-003,Cabinet,Basic Cabinet:Wall,1,150
"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(bad_content)

    return str(path)


def create_duplicate_element_id_csv(output_path: str | Path) -> str:
    """Create CSV file with duplicate ElementIDs.

    Args:
        output_path: Path to write CSV file.

    Returns:
        Path to created CSV file.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    elements = [
        {"ElementID": "DUP-001", "Category": "Wall", "Family": "Basic Wall", "Type": "Exterior", "Level": "0", "FireRating": "60", "AssetID": "A-001", "Material": "Concrete"},
        {"ElementID": "DUP-001", "Category": "Wall", "Family": "Basic Wall", "Type": "Interior", "Level": "1", "FireRating": "30", "AssetID": "A-002", "Material": "Gypsum"},
    ]

    fieldnames = ["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"]

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(elements)

    return str(path)


def create_duplicate_asset_id_csv(output_path: str | Path) -> str:
    """Create CSV file with duplicate AssetIDs.

    Args:
        output_path: Path to write CSV file.

    Returns:
        Path to created CSV file.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    elements = [
        {"ElementID": "D-001", "Category": "Wall", "Family": "Basic Wall", "Type": "Exterior", "Level": "0", "FireRating": "60", "AssetID": "DUP-ASSET", "Material": "Concrete"},
        {"ElementID": "D-002", "Category": "Wall", "Family": "Basic Wall", "Type": "Interior", "Level": "1", "FireRating": "30", "AssetID": "DUP-ASSET", "Material": "Gypsum"},
    ]

    fieldnames = ["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"]

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(elements)

    return str(path)


def create_invalid_level_csv(output_path: str | Path) -> str:
    """Create CSV file with invalid level values.

    Args:
        output_path: Path to write CSV file.

    Returns:
        Path to created CSV file.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    elements = [
        {"ElementID": "L-001", "Category": "Wall", "Family": "Basic Wall", "Type": "Exterior", "Level": "999", "FireRating": "60", "AssetID": "A-001", "Material": "Concrete"},
        {"ElementID": "L-002", "Category": "Wall", "Family": "Basic Wall", "Type": "Interior", "Level": "-1", "FireRating": "30", "AssetID": "A-002", "Material": "Gypsum"},
        {"ElementID": "L-003", "Category": "Wall", "Family": "Basic Wall", "Type": "Interior", "Level": "abc", "FireRating": "30", "AssetID": "A-003", "Material": "Wood"},
    ]

    fieldnames = ["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"]

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(elements)

    return str(path)


def create_invalid_fire_rating_csv(output_path: str | Path) -> str:
    """Create CSV file with invalid fire rating values.

    Args:
        output_path: Path to write CSV file.

    Returns:
        Path to created CSV file.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    elements = [
        {"ElementID": "F-001", "Category": "Wall", "Family": "Basic Wall", "Type": "Exterior", "Level": "0", "FireRating": "abc", "AssetID": "A-001", "Material": "Concrete"},
        {"ElementID": "F-002", "Category": "Wall", "Family": "Basic Wall", "Type": "Interior", "Level": "1", "FireRating": "999", "AssetID": "A-002", "Material": "Gypsum"},
        {"ElementID": "F-003", "Category": "Wall", "Family": "Basic Wall", "Type": "Interior", "Level": "0", "FireRating": "not-a-number", "AssetID": "A-003", "Material": "Wood"},
    ]

    fieldnames = ["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"]

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(elements)

    return str(path)


def create_malformed_json(output_path: str | Path) -> str:
    """Create malformed JSON file for error testing.

    Args:
        output_path: Path to write JSON file.

    Returns:
        Path to created JSON file.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    # Invalid JSON: missing closing bracket
    bad_content = """[
  {"ElementID": "W-001", "Category": "Wall", "Family": "Basic Wall"},
  {"ElementID": "W-002", "Category": "Wall"
"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(bad_content)

    return str(path)


def create_whitespace_csv(output_path: str | Path) -> str:
    """Create CSV file with whitespace-only values.

    Args:
        output_path: Path to write CSV file.

    Returns:
        Path to created CSV file.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    elements = [
        {"ElementID": "  W-001  ", "Category": "  Wall  ", "Family": "  Basic Wall  ", "Type": "  Exterior  ", "Level": "  0  ", "FireRating": "  60  ", "AssetID": "  A-001  ", "Material": "  Concrete  "},
        {"ElementID": "W-002", "Category": "Wall", "Family": "   ", "Type": "Interior", "Level": "1", "FireRating": "30", "AssetID": "A-002", "Material": "Gypsum"},
    ]

    fieldnames = ["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"]

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(elements)

    return str(path)


def create_inconsistent_types_csv(output_path: str | Path) -> str:
    """Create CSV file with inconsistent data types.

    Args:
        output_path: Path to write CSV file.

    Returns:
        Path to created CSV file.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    # Mix of numbers, strings, special chars, whitespace for type testing
    elements = [
        {"ElementID": "W-001", "Category": "Wall", "Family": "Basic Wall", "Type": "Exterior", "Level": "0", "FireRating": "60", "AssetID": "A-001", "Material": "Concrete"},
        {"ElementID": "W-002", "Category": "Wall", "Family": "Basic Wall", "Type": "Interior", "Level": "1", "FireRating": "30", "AssetID": "A-002", "Material": "Gypsum"},
        {"ElementID": "W-003", "Category": "Wall", "Family": "Basic Wall", "Type": "Interior", "Level": "abc", "FireRating": "0", "AssetID": "A-003", "Material": "Wood"},
        {"ElementID": "W-004", "Category": "Wall", "Family": "Basic Wall", "Type": "Interior", "Level": "2", "FireRating": "0", "AssetID": "A-004", "Material": "Wood"},
    ]

    fieldnames = ["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"]

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(elements)

    return str(path)


def create_large_csv(output_path: str | Path, num_elements: int = 100) -> str:
    """Create large CSV file with many elements.

    Args:
        output_path: Path to write CSV file.
        num_elements: Number of elements to generate.

    Returns:
        Path to created CSV file.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    random.seed(42)  # For reproducibility

    categories = ["Wall", "Door", "Window", "Slab", "Beam", "Column", "Floor", "Roof"]
    families = ["Basic", "Curtain", "Sliding", "Fixed", "Double-Acting"]
    materials = ["Concrete", "Steel", "Glass", "Wood", "Aluminum"]
    levels = ["0", "1", "2", "3", "4"]
    fire_ratings = ["0", "30", "60", "90", "120"]

    elements = []
    for i in range(num_elements):
        cat = random.choice(categories)
        elem = {
            "ElementID": f"E-{i:04d}",
            "Category": cat,
            "Family": f"{random.choice(families)} {cat}",
            "Type": f"Type-{random.randint(1, 10):02d}",
            "Level": random.choice(levels),
            "FireRating": random.choice(fire_ratings),
            "AssetID": f"A-{i:04d}",
            "Material": random.choice(materials),
        }
        elements.append(elem)

    fieldnames = ["ElementID", "Category", "Family", "Type", "Level", "FireRating", "AssetID", "Material"]

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(elements)

    return str(path)